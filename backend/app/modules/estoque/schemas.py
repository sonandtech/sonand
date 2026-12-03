from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.estoque.models import ItemCategory, MovementKind
from app.modules.users.schemas import UserRef


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ItemBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: ItemCategory
    unit: str = Field("un", min_length=1, max_length=10)
    min_quantity: int = Field(0, ge=0, le=1_000_000)
    location: str | None = Field(None, max_length=120)
    notes: str | None = Field(None, max_length=5000)


class ItemCreate(ItemBase):
    sku: str = Field(min_length=1, max_length=40)
    initial_quantity: int = Field(0, ge=0, le=1_000_000)


class ItemUpdate(BaseModel):
    sku: str | None = Field(None, min_length=1, max_length=40)
    name: str | None = Field(None, min_length=1, max_length=200)
    category: ItemCategory | None = None
    unit: str | None = Field(None, min_length=1, max_length=10)
    min_quantity: int | None = Field(None, ge=0, le=1_000_000)
    location: str | None = Field(None, max_length=120)
    notes: str | None = Field(None, max_length=5000)
    is_active: bool | None = None


class ItemOut(_Out):
    id: int
    sku: str
    name: str
    category: ItemCategory
    unit: str
    quantity: int
    min_quantity: int
    location: str | None
    notes: str | None
    is_active: bool
    low_stock: bool
    created_at: datetime
    updated_at: datetime


class ItemRef(_Out):
    id: int
    sku: str
    name: str
    unit: str


class TicketRef(BaseModel):
    id: int
    code: str
    title: str


class MovementIn(BaseModel):
    kind: MovementKind
    # entrada/saída: quantidade movimentada (> 0); ajuste: saldo contado (>= 0)
    quantity: int = Field(ge=0, le=1_000_000)
    notes: str | None = Field(None, max_length=2000)
    ticket_id: int | None = None
    recipient_id: int | None = None

    @model_validator(mode="after")
    def _check(self) -> "MovementIn":
        if self.kind != MovementKind.adjustment and self.quantity == 0:
            raise ValueError("Informe uma quantidade maior que zero")
        if self.kind != MovementKind.exit and (self.ticket_id or self.recipient_id):
            raise ValueError("Chamado e destinatário só valem para saídas")
        return self


class MovementOut(_Out):
    id: int
    kind: MovementKind
    delta: int
    balance_after: int
    notes: str | None
    item: ItemRef
    ticket: TicketRef | None = None
    recipient: UserRef | None
    created_by: UserRef
    created_at: datetime


class ItemDetail(ItemOut):
    movements: list[MovementOut]


class InventorySummary(BaseModel):
    items: int
    units: int
    low_stock: int
    exits_30d: int
