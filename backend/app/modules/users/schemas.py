from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.users.models import Role


class UserRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str


class UserOut(UserRef):
    role: Role
    is_active: bool
    created_at: datetime


class UserUpdate(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


class DevLoginIn(BaseModel):
    user_id: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AuthConfigOut(BaseModel):
    mode: str
    tenant_id: str | None = None
    client_id: str | None = None
    api_scope: str | None = None
