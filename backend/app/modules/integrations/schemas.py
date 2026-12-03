from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.integrations.models import KeyScope
from app.modules.users.schemas import UserRef


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=80, description="Para que serve (ex.: Zabbix)")
    scope: KeyScope = Field(KeyScope.read, description="`read` só consulta; `write` também altera")
    expires_in_days: int | None = Field(
        None, ge=1, le=730, description="Validade em dias; vazio = não expira"
    )

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Dê um nome à chave")
        return v


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    prefix: str
    scope: KeyScope
    created_by: UserRef
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str = Field(description="A chave completa. Aparece só agora: guarde em local seguro.")
