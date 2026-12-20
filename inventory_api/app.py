import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, Path as PathParameter, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import database, demo
from .schemas import MinimumStockInput, Movement, MovementResult, Page, Product, ProductInput, StockOperation


DEFAULT_DATABASE = Path(__file__).resolve().parents[1] / "data" / "inventory.sqlite3"
MAX_ID = 2**63 - 1
ProductId = Annotated[int, PathParameter(gt=0, le=MAX_ID)]
Cursor = Annotated[int, Query(ge=0, le=MAX_ID, description="Cursor devolvido na página anterior.")]
HistoryCursor = Annotated[int, Query(gt=0, le=MAX_ID, description="Cursor devolvido na página anterior.")]
Limit = Annotated[int, Query(ge=1, le=100)]

NOT_FOUND = {404: {"description": "Produto não encontrado"}}
MOVEMENT_EXAMPLES = {
    "entrada": {"summary": "Recebimento de mercadoria",
                "value": {"type": "entry", "quantity": 30, "reason": "Recebimento do fornecedor"}},
    "saida": {"summary": "Venda de itens",
              "value": {"type": "exit", "quantity": 8, "reason": "Vendas do balcão"}},
    "ajuste": {"summary": "Conferência por contagem física",
               "value": {"type": "adjustment", "counted_stock": 40, "reason": "Contagem física de fim de dia"}},
}


def page(items, limit):
    return {"items": items[:limit], "next_cursor": items[limit - 1].id if len(items) > limit else None}


def create_app(database_path: Path | None = None, *, seed_demo: bool = False) -> FastAPI:
    path = database_path if database_path is not None else Path(os.environ.get("INVENTORY_DB", DEFAULT_DATABASE))

    @asynccontextmanager
    async def lifespan(_app):
        database.initialize(path)
        if seed_demo:
            demo.seed(path)
        yield

    app = FastAPI(
        title="API de Estoque",
        description=(
            "Controle o estoque de uma papelaria. Cadastre produtos e registre entradas, saídas e ajustes. "
            "Consulte o saldo, o histórico e a lista de produtos abaixo do mínimo."
        ),
        version="1.0.0",
        lifespan=lifespan,
        redoc_url=None,
        swagger_ui_parameters={"docExpansion": "list", "defaultModelsExpandDepth": -1, "validatorUrl": None},
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.exception_handler(database.InventoryError)
    def inventory_error(_request: Request, error: database.InventoryError):
        status = 404 if error.code == "product_not_found" else 409
        return JSONResponse({"detail": {"code": error.code, "message": str(error)}}, status_code=status)

    @app.exception_handler(sqlite3.Error)
    def database_error(_request: Request, _error: sqlite3.Error):
        return JSONResponse(
            {"detail": {"code": "database_unavailable", "message": "Não foi possível concluir a operação no banco."}},
            status_code=503,
        )

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/docs")

    @app.get("/health", tags=["Serviço"], summary="Verificar se a API está em execução")
    def health():
        return {"status": "ok", "demo": seed_demo}

    @app.post("/products", tags=["Produtos"], summary="Cadastrar produto", status_code=201,
              response_model=Product, responses={409: {"description": "SKU já cadastrado"}})
    def add_product(data: ProductInput):
        return database.create_product(path, data)

    @app.get("/products", tags=["Produtos"], summary="Listar produtos", response_model=Page[Product])
    def products(cursor: Cursor = 0, limit: Limit = 50):
        return page(database.list_products(path, cursor=cursor, limit=limit + 1), limit)

    @app.get("/products/low-stock", tags=["Produtos"], summary="Listar produtos abaixo do estoque mínimo",
             response_model=Page[Product])
    def low_stock(cursor: Cursor = 0, limit: Limit = 50):
        return page(database.list_products(path, cursor=cursor, limit=limit + 1, low_only=True), limit)

    @app.get("/products/{product_id}", tags=["Produtos"], summary="Consultar produto e saldo",
             response_model=Product, responses=NOT_FOUND)
    def product(product_id: ProductId):
        return database.find_product(path, product_id)

    @app.put("/products/{product_id}/minimum-stock", tags=["Produtos"], summary="Definir estoque mínimo",
             response_model=Product, responses=NOT_FOUND)
    def minimum_stock(product_id: ProductId, data: MinimumStockInput):
        return database.set_minimum_stock(path, product_id, data.minimum_stock)

    @app.get("/products/{product_id}/movements", tags=["Movimentações"], summary="Consultar histórico do produto",
             response_model=Page[Movement], responses=NOT_FOUND)
    def movements(product_id: ProductId, cursor: HistoryCursor | None = None, limit: Limit = 50):
        return page(database.list_movements(path, product_id, cursor=cursor, limit=limit + 1), limit)

    @app.post("/products/{product_id}/movements", tags=["Movimentações"],
              summary="Registrar entrada, saída ou ajuste", status_code=201, response_model=MovementResult,
              responses={
                  **NOT_FOUND, 409: {"description": "Saldo insuficiente ou limite de estoque excedido"},
                  200: {"model": MovementResult, "description": "O saldo já corresponde à contagem informada"},
              })
    def move_stock(
        product_id: ProductId,
        operation: Annotated[StockOperation, Body(openapi_examples=MOVEMENT_EXAMPLES)],
        response: Response,
    ):
        result = database.record_movement(path, product_id, operation)
        if result.movement is None:
            response.status_code = 200
        return result

    return app


app = create_app()
