from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.acessos.models import GrantStatus, ResourceKind
from app.modules.users.schemas import UserRef


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _clean_url(v: str | None) -> str | None:
    if v is None or not v.strip():
        return None
    v = v.strip().rstrip("/")
    if not v.startswith(("http://", "https://")):
        v = f"http://{v}"
    return v


class ResourceCreate(BaseModel):
    kind: ResourceKind
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    external_id: str | None = Field(None, max_length=100)
    device_url: str | None = Field(None, max_length=200)
    device_login: str | None = Field(None, max_length=100)
    device_password: str | None = Field(None, max_length=200)  # só escrita

    _url = field_validator("device_url")(lambda cls, v: _clean_url(v))

    @model_validator(mode="after")
    def _check(self) -> "ResourceCreate":
        if self.kind != ResourceKind.door and (self.device_url or self.device_login):
            raise ValueError("Endereço e login de equipamento só valem para portas")
        if self.kind == ResourceKind.door and self.external_id and not self.external_id.isdigit():
            raise ValueError("A regra de acesso do Control iD é um número")
        return self


class ResourceUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    external_id: str | None = Field(None, max_length=100)
    device_url: str | None = Field(None, max_length=200)
    device_login: str | None = Field(None, max_length=100)
    device_password: str | None = Field(None, max_length=200)
    is_active: bool | None = None

    _url = field_validator("device_url")(lambda cls, v: _clean_url(v))


class ResourceOut(_Out):
    id: int
    kind: ResourceKind
    name: str
    description: str | None
    external_id: str | None
    device_url: str | None
    device_login: str | None
    has_device_password: bool
    is_active: bool
    active_grants: int = 0


class ResourceRef(_Out):
    id: int
    kind: ResourceKind
    name: str


class TicketRef(BaseModel):
    id: int
    code: str
    title: str


class GrantIn(BaseModel):
    resource_id: int
    user_id: int | None = None  # padrão: solicitante do chamado
    ticket_id: int | None = None
    expires_at: datetime | None = None
    notes: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def _check(self) -> "GrantIn":
        if self.user_id is None and self.ticket_id is None:
            raise ValueError("Informe a pessoa ou o chamado")
        return self


class RevokeIn(BaseModel):
    reason: str | None = Field(None, max_length=200)


class GrantOut(_Out):
    id: int
    status: GrantStatus
    resource: ResourceRef
    user: UserRef
    ticket: TicketRef | None = None
    expires_at: datetime | None
    notes: str | None
    last_error: str | None
    granted_by: UserRef
    granted_at: datetime | None
    revoked_by: UserRef | None
    revoked_at: datetime | None
    revoke_reason: str | None
    created_at: datetime


class AccessSummary(BaseModel):
    active: int
    doors: int
    systems: int
    attention: int  # falhas na integração (concessão ou revogação)
    expiring_7d: int
    integration: str  # simulated | live
    microsoft_linked: bool  # empresa tem diretório Entra ID vinculado
