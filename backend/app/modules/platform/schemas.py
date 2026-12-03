import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.tenancy import RESERVED_SLUGS
from app.modules.platform.models import TenantStatus

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$")
PREFIX_RE = re.compile(r"^[A-Z]{2,6}$")
GUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")


def _prefix(v: str | None) -> str | None:
    if v is None:
        return v
    v = v.strip().upper()
    if not PREFIX_RE.match(v):
        raise ValueError("Prefixo deve ter de 2 a 6 letras (ex.: ACM)")
    return v


def _entra(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    v = v.strip().lower()
    if not GUID_RE.match(v):
        raise ValueError("ID do diretório Microsoft deve ser um GUID")
    return v


class PlatformLoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class PlatformUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str


class PlatformTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: PlatformUserOut


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    name: str
    ticket_prefix: str
    status: TenantStatus
    entra_tenant_id: str | None
    max_users: int | None
    created_at: datetime
    url: str = ""
    users_used: int = 0  # vagas ocupadas (ativos + convites, sem 1 admin)
    tickets_open: int = 0
    tickets_30d: int = 0


class TenantCreate(BaseModel):
    slug: str
    name: str = Field(min_length=2, max_length=120)
    ticket_prefix: str | None = None
    entra_tenant_id: str | None = None
    max_users: int | None = Field(None, ge=0, le=100_000)
    admin_email: EmailStr
    admin_name: str = Field(min_length=1, max_length=255)

    @field_validator("slug")
    @classmethod
    def _slug(cls, v: str) -> str:
        v = v.strip().lower()
        if not SLUG_RE.match(v):
            raise ValueError("Use de 3 a 40 letras minúsculas, números ou hífen")
        if v in RESERVED_SLUGS:
            raise ValueError("Endereço reservado")
        return v

    @field_validator("ticket_prefix")
    @classmethod
    def _check_prefix(cls, v: str | None) -> str | None:
        return _prefix(v)

    @field_validator("entra_tenant_id")
    @classmethod
    def _check_entra(cls, v: str | None) -> str | None:
        return _entra(v)


class TenantUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    ticket_prefix: str | None = None
    entra_tenant_id: str | None = None
    max_users: int | None = Field(None, ge=0, le=100_000)
    status: TenantStatus | None = None

    @field_validator("ticket_prefix")
    @classmethod
    def _check_prefix(cls, v: str | None) -> str | None:
        return _prefix(v)

    @field_validator("entra_tenant_id")
    @classmethod
    def _check_entra(cls, v: str | None) -> str | None:
        return _entra(v)


class AdminInviteIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)


class TenantCreated(BaseModel):
    tenant: TenantOut
    admin_invite_url: str
    emailed: bool = False


class AdminInviteOut(BaseModel):
    invite_url: str
    expires_at: datetime
    emailed: bool = False
