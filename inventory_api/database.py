import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .schemas import MAX_STOCK, Movement, MovementResult, Product, ProductInput, StockOperation


class InventoryError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@contextmanager
def open_database(path: Path):
    with closing(sqlite3.connect(path, timeout=5)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        yield connection


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open_database(path) as db:
        db.executescript(f"""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY,
                sku TEXT NOT NULL,
                sku_key TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0 CHECK (stock BETWEEN 0 AND {MAX_STOCK}),
                minimum_stock INTEGER NOT NULL CHECK (minimum_stock BETWEEN 0 AND {MAX_STOCK})
            );
            CREATE TABLE IF NOT EXISTS movements (
                id INTEGER PRIMARY KEY,
                product_id INTEGER NOT NULL REFERENCES products(id),
                type TEXT NOT NULL CHECK (type IN ('entry', 'exit', 'adjustment')),
                delta INTEGER NOT NULL CHECK (delta != 0),
                previous_stock INTEGER NOT NULL CHECK (previous_stock BETWEEN 0 AND {MAX_STOCK}),
                new_stock INTEGER NOT NULL CHECK (new_stock BETWEEN 0 AND {MAX_STOCK}),
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL,
                CHECK (new_stock = previous_stock + delta),
                CHECK (type = 'adjustment' OR (type = 'entry' AND delta > 0) OR (type = 'exit' AND delta < 0))
            );
            CREATE INDEX IF NOT EXISTS movements_product_id ON movements (product_id, id);
        """)


def product_for(db: sqlite3.Connection, product_id: int) -> Product:
    row = db.execute(
        "SELECT id, sku, name, stock, minimum_stock FROM products WHERE id = ?", (product_id,),
    ).fetchone()
    if row is None:
        raise InventoryError("product_not_found", "Produto não encontrado.")
    return Product(**dict(row))


def find_product(path: Path, product_id: int) -> Product:
    with open_database(path) as db:
        return product_for(db, product_id)


def create_product(path: Path, data: ProductInput) -> Product:
    with open_database(path) as db, db:
        inserted = db.execute("""
            INSERT INTO products (sku, sku_key, name, minimum_stock) VALUES (?, ?, ?, ?)
            ON CONFLICT(sku_key) DO NOTHING
        """, (data.sku, data.sku.casefold(), data.name, data.minimum_stock))
        if inserted.rowcount == 0:
            raise InventoryError("duplicate_sku", "Já existe um produto com esse SKU.")
        return product_for(db, inserted.lastrowid)


def set_minimum_stock(path: Path, product_id: int, minimum_stock: int) -> Product:
    with open_database(path) as db, db:
        db.execute("UPDATE products SET minimum_stock = ? WHERE id = ?", (minimum_stock, product_id))
        return product_for(db, product_id)


def list_products(path: Path, *, cursor: int, limit: int, low_only: bool = False) -> list[Product]:
    query = "SELECT id, sku, name, stock, minimum_stock FROM products WHERE id > ?"
    if low_only:
        query += " AND stock < minimum_stock"
    with open_database(path) as db:
        rows = db.execute(query + " ORDER BY id LIMIT ?", (cursor, limit)).fetchall()
        return [Product(**dict(row)) for row in rows]


def list_movements(path: Path, product_id: int, *, cursor: int | None, limit: int) -> list[Movement]:
    with open_database(path) as db:
        product_for(db, product_id)
        query = "SELECT * FROM movements WHERE product_id = ?"
        arguments = (product_id,)
        if cursor is not None:
            query += " AND id < ?"
            arguments += (cursor,)
        rows = db.execute(query + " ORDER BY id DESC LIMIT ?", (*arguments, limit)).fetchall()
        return [Movement(**dict(row)) for row in rows]


def record_movement(path: Path, product_id: int, operation: StockOperation) -> MovementResult:
    with open_database(path) as db, db:
        db.execute("BEGIN IMMEDIATE")
        product = product_for(db, product_id)
        previous = product.stock
        if operation.type == "adjustment":
            current = operation.counted_stock
        elif operation.type == "entry":
            current = previous + operation.quantity
        else:
            current = previous - operation.quantity
        if current < 0:
            raise InventoryError("insufficient_stock", f"Saldo insuficiente. Há {previous} unidades disponíveis.")
        if current > MAX_STOCK:
            raise InventoryError("stock_limit", "A movimentação ultrapassa o limite de saldo.")
        if current == previous:
            return MovementResult(product=product, movement=None, message="O saldo já confere com a contagem.")

        timestamp = datetime.now(UTC)
        delta = current - previous
        db.execute("UPDATE products SET stock = ? WHERE id = ?", (current, product_id))
        inserted = db.execute("""
            INSERT INTO movements (product_id, type, delta, previous_stock, new_stock, reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (product_id, operation.type, delta, previous, current, operation.reason, timestamp.isoformat()))
        movement = Movement(
            id=inserted.lastrowid, product_id=product_id, type=operation.type, delta=delta,
            previous_stock=previous, new_stock=current, reason=operation.reason, created_at=timestamp,
        )
        return MovementResult(
            product=product.model_copy(update={"stock": current}), movement=movement, message="Movimentação registrada.",
        )
