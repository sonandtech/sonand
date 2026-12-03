"""Contas a Pagar: contas (boletos/faturas) e a caixa de e-mail de onde elas chegam."""

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TenantScoped
from app.modules.users.models import User


class BillStatus(enum.StrEnum):
    to_review = "to_review"  # importada do e-mail; alguém confere os dados
    open = "open"  # a pagar
    paid = "paid"
    canceled = "canceled"


class BillSource(enum.StrEnum):
    email = "email"
    upload = "upload"
    manual = "manual"


class Bill(TenantScoped, Base):
    __tablename__ = "bills"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email_message_id", name="uq_bills_tenant_message"),
        Index("ix_bills_status_due", "tenant_id", "status", "due_date"),
        Index("ix_bills_barcode", "tenant_id", "barcode"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[BillStatus] = mapped_column(
        Enum(BillStatus, name="bill_status", native_enum=False, length=20, create_constraint=True)
    )
    source: Mapped[BillSource] = mapped_column(
        Enum(BillSource, name="bill_source", native_enum=False, length=20, create_constraint=True)
    )
    supplier_name: Mapped[str | None] = mapped_column(String(200))
    supplier_document: Mapped[str | None] = mapped_column(String(14))  # CNPJ/CPF só dígitos
    description: Mapped[str | None] = mapped_column(String(300))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    due_date: Mapped[date | None]
    barcode: Mapped[str | None] = mapped_column(String(48))  # linha digitável só dígitos
    warnings: Mapped[str | None] = mapped_column(Text)  # avisos da extração, um por linha
    notes: Mapped[str | None] = mapped_column(Text)
    # pagamento
    paid_at: Mapped[date | None]
    paid_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    paid_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    # origem
    email_message_id: Mapped[str | None] = mapped_column(String(300))
    email_from: Mapped[str | None] = mapped_column(String(300))
    email_subject: Mapped[str | None] = mapped_column(String(300))
    received_at: Mapped[datetime | None]
    file_key: Mapped[str | None] = mapped_column(String(300))
    file_name: Mapped[str | None] = mapped_column(String(255))
    file_size: Mapped[int | None]
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    paid_by: Mapped[User | None] = relationship(foreign_keys=[paid_by_id], lazy="joined")
    created_by: Mapped[User | None] = relationship(foreign_keys=[created_by_id], lazy="joined")


class PayablesSettings(TenantScoped, Base):
    """Uma linha por empresa: caixa de e-mail lida e situação da última leitura."""

    __tablename__ = "payables_settings"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_payables_settings_tenant"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    mailbox: Mapped[str | None] = mapped_column(String(254))  # ex.: financeiro@empresa.com.br
    enabled: Mapped[bool] = mapped_column(default=False)
    last_sync_at: Mapped[datetime | None]
    last_sync_error: Mapped[str | None] = mapped_column(Text)
    last_sync_imported: Mapped[int] = mapped_column(default=0)


# ---------------------------------------------------------------- quem acessa
# Contas a Pagar é restrito: admin sempre; demais só se o admin liberar a pessoa
# ou um setor dela (regra em `contas/access.py`).


class PayablesAccessUser(TenantScoped, Base):
    __tablename__ = "payables_access_users"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )


class PayablesAccessDepartment(TenantScoped, Base):
    __tablename__ = "payables_access_departments"

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), primary_key=True
    )
