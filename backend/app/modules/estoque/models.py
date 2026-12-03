"""Estoque de TI: itens e movimentações (entrada, saída, ajuste)."""

import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TenantScoped
from app.modules.users.models import User


class ItemCategory(enum.StrEnum):
    computer = "computer"
    monitor = "monitor"
    peripheral = "peripheral"
    phone = "phone"
    network = "network"
    component = "component"
    consumable = "consumable"
    other = "other"


class MovementKind(enum.StrEnum):
    entry = "entry"  # compra, devolução
    exit = "exit"  # entrega a um usuário, descarte
    adjustment = "adjustment"  # inventário: corrige o saldo para o valor contado


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, native_enum=False, length=30, create_constraint=True)


class InventoryItem(TenantScoped, Base):
    __tablename__ = "inventory_items"
    __table_args__ = (
        UniqueConstraint("tenant_id", "sku", name="uq_inventory_items_tenant_sku"),
        CheckConstraint("quantity >= 0", name="quantity_non_negative"),
        CheckConstraint("min_quantity >= 0", name="min_quantity_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[ItemCategory] = mapped_column(_enum(ItemCategory, "item_category"))
    unit: Mapped[str] = mapped_column(String(10), default="un")
    quantity: Mapped[int] = mapped_column(default=0)  # saldo, mantido pelas movimentações
    min_quantity: Mapped[int] = mapped_column(default=0)  # alerta de estoque baixo
    location: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    @property
    def low_stock(self) -> bool:
        return self.is_active and self.quantity <= self.min_quantity


class InventoryMovement(TenantScoped, Base):
    __tablename__ = "inventory_movements"
    __table_args__ = (
        Index("ix_inventory_movements_item_id", "item_id"),
        Index("ix_inventory_movements_ticket_id", "ticket_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id", ondelete="CASCADE"))
    kind: Mapped[MovementKind] = mapped_column(_enum(MovementKind, "movement_kind"))
    delta: Mapped[int]  # variação do saldo (+ entrada, - saída, ± ajuste)
    balance_after: Mapped[int]
    notes: Mapped[str | None] = mapped_column(Text)
    # vínculo com chamado de "Pedido de equipamento" e com quem recebeu
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("tickets.id", ondelete="SET NULL"))
    recipient_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    item: Mapped[InventoryItem] = relationship(lazy="joined")
    recipient: Mapped[User | None] = relationship(foreign_keys=[recipient_id], lazy="joined")
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id], lazy="joined")
