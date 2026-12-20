from pathlib import Path

from . import database
from .schemas import Entry, Exit, ProductInput


def seed(path: Path) -> None:
    notebook = database.create_product(path, ProductInput(sku="CAD-001", name="Caderno pautado", minimum_stock=10))
    for operation in (
        Entry(type="entry", quantity=20, reason="Saldo inicial da papelaria"),
        Entry(type="entry", quantity=30, reason="Recebimento do fornecedor"),
        Exit(type="exit", quantity=8, reason="Vendas do balcão"),
    ):
        database.record_movement(path, notebook.id, operation)

    pen = database.create_product(path, ProductInput(sku="CAN-001", name="Caneta azul", minimum_stock=10))
    database.record_movement(path, pen.id, Entry(type="entry", quantity=9, reason="Saldo inicial da papelaria"))
