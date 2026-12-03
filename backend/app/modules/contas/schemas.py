from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.contas.models import BillSource, BillStatus
from app.modules.users.schemas import UserRef

Money = Decimal


def _digits(v: str | None) -> str | None:
    if v is None:
        return None
    d = "".join(c for c in v if c.isdigit())
    return d or None


class BillIn(BaseModel):
    supplier_name: str | None = Field(None, max_length=200)
    supplier_document: str | None = Field(None, max_length=20)
    description: str | None = Field(None, max_length=300)
    amount: Money | None = Field(None, gt=0, max_digits=12, decimal_places=2)
    due_date: date | None = None
    barcode: str | None = Field(None, max_length=80)
    notes: str | None = Field(None, max_length=5000)

    @field_validator("supplier_document", "barcode")
    @classmethod
    def _only_digits(cls, v: str | None) -> str | None:
        return _digits(v)


class BillUpdate(BillIn):
    status: BillStatus | None = None
    paid_at: date | None = None
    paid_amount: Money | None = Field(None, gt=0, max_digits=12, decimal_places=2)


class BillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: BillStatus
    source: BillSource
    supplier_name: str | None
    supplier_document: str | None
    description: str | None
    amount: Money | None
    due_date: date | None
    barcode: str | None
    barcode_formatted: str | None = None
    warnings: list[str] = []
    notes: str | None
    overdue: bool = False
    paid_at: date | None
    paid_amount: Money | None
    paid_by: UserRef | None
    email_from: str | None
    email_subject: str | None
    received_at: datetime | None
    file_name: str | None
    file_size: int | None
    created_by: UserRef | None
    created_at: datetime
    updated_at: datetime

    @field_validator("warnings", mode="before")
    @classmethod
    def _split(cls, v):
        if isinstance(v, str):
            return [line for line in v.splitlines() if line]
        return v or []


class Bucket(BaseModel):
    count: int
    total: Money


class PayablesSummary(BaseModel):
    to_review: int
    open: Bucket
    overdue: Bucket
    due_7d: Bucket
    paid_month: Bucket


class SettingsIn(BaseModel):
    mailbox: EmailStr | None = None
    enabled: bool = False


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mailbox: str | None
    enabled: bool
    last_sync_at: datetime | None
    last_sync_error: str | None
    last_sync_imported: int
    integration: str = "simulated"
    microsoft_linked: bool = False


class SyncResult(BaseModel):
    imported: int
    skipped: int
    error: str | None = None


class PayablesAccess(BaseModel):
    """Pessoas e setores liberados para Contas a Pagar (admin sempre tem acesso)."""

    user_ids: list[int] = Field(default_factory=list, max_length=500)
    department_ids: list[int] = Field(default_factory=list, max_length=200)
