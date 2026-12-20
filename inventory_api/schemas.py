from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


MAX_STOCK = 2_147_483_647
Stock = Annotated[int, Field(strict=True, ge=0, le=MAX_STOCK)]
Quantity = Annotated[int, Field(strict=True, gt=0, le=MAX_STOCK)]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
MovementType = Literal["entry", "exit", "adjustment"]


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: Sku = Field(examples=["CAD-001"])
    name: Name = Field(examples=["Caderno pautado"])
    minimum_stock: Stock = Field(default=0, examples=[10])


class MinimumStockInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minimum_stock: Stock = Field(examples=[10])


class Product(BaseModel):
    id: int
    sku: str
    name: str
    stock: int
    minimum_stock: int


class MovementInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Reason


class Entry(MovementInput):
    type: Literal["entry"]
    quantity: Quantity


class Exit(MovementInput):
    type: Literal["exit"]
    quantity: Quantity


class Adjustment(MovementInput):
    type: Literal["adjustment"]
    counted_stock: Stock


StockOperation = Annotated[Entry | Exit | Adjustment, Field(discriminator="type")]


class Movement(BaseModel):
    id: int
    product_id: int
    type: MovementType
    delta: int
    previous_stock: int
    new_stock: int
    reason: str
    created_at: datetime


class MovementResult(BaseModel):
    product: Product
    movement: Movement | None
    message: str


Item = TypeVar("Item")


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    next_cursor: int | None
