from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.users.models import Role


class UserRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str


class UserOut(UserRef):
    role: Role
    is_active: bool
    has_password: bool = False
    microsoft: bool = False
    status: Literal["active", "invited", "inactive"]
    created_at: datetime


class MeOut(UserOut):
    """Usuário logado + o que ele pode abrir (para montar o menu)."""

    can_payables: bool = False


class UserUpdate(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


class UserInvite(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)
    role: Role = Role.funcionario


class InviteOut(BaseModel):
    user: UserOut
    invite_url: str
    expires_at: datetime
    emailed: bool = False  # convite também enviado por e-mail


class DevLoginIn(BaseModel):
    user_id: int


class PasswordLoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class MicrosoftLoginIn(BaseModel):
    access_token: str


class InviteInfo(BaseModel):
    email: str
    name: str


class AcceptInviteIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: MeOut


class TenantInfo(BaseModel):
    """Dados públicos da empresa, para a tela de login."""

    slug: str
    name: str
    status: str
    dev_login: bool
    microsoft: bool
    ms_client_id: str | None = None
    ms_api_scope: str | None = None


class SeatsOut(BaseModel):
    """Licenças da empresa: `limit` vazio = sem limite; 1 administrador não conta."""

    limit: int | None
    used: int
    available: int | None
    exceeded: bool
