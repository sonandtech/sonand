from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.security import AdminUser, CurrentUser, StaffUser, create_dev_token
from app.modules.users import service
from app.modules.users.models import Role
from app.modules.users.schemas import (
    AuthConfigOut,
    DevLoginIn,
    TokenOut,
    UserOut,
    UserUpdate,
)

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
users_router = APIRouter(prefix="/api/users", tags=["users"])

DB = Annotated[AsyncSession, Depends(get_db)]
Cfg = Annotated[Settings, Depends(get_settings)]


@auth_router.get("/config", response_model=AuthConfigOut)
async def auth_config(settings: Cfg) -> AuthConfigOut:
    if settings.auth_mode == "dev":
        return AuthConfigOut(mode="dev")
    return AuthConfigOut(
        mode="oidc",
        tenant_id=settings.oidc_tenant_id,
        client_id=settings.oidc_client_id,
        api_scope=settings.oidc_api_scope,
    )


def _ensure_dev(settings: Settings) -> None:
    if settings.auth_mode != "dev":
        raise HTTPException(status.HTTP_404_NOT_FOUND)


@auth_router.get("/dev-users", response_model=list[UserOut])
async def dev_users(db: DB, settings: Cfg):
    _ensure_dev(settings)
    return await service.list_users(db, active_only=True)


@auth_router.post("/dev-login", response_model=TokenOut)
async def dev_login(data: DevLoginIn, db: DB, settings: Cfg) -> TokenOut:
    _ensure_dev(settings)
    user = await service.get_user(db, data.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    return TokenOut(
        access_token=create_dev_token(user, settings), user=UserOut.model_validate(user)
    )


@auth_router.get("/me", response_model=UserOut)
async def me(user: CurrentUser):
    return user


@users_router.get("", response_model=list[UserOut])
async def list_users(
    db: DB,
    _: StaffUser,
    role: Annotated[list[Role] | None, Query()] = None,
    active_only: bool = False,
):
    return await service.list_users(db, roles=role, active_only=active_only)


@users_router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: int, data: UserUpdate, db: DB, admin: AdminUser):
    user = await service.get_user(db, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    if user.id == admin.id and (data.role not in (None, Role.admin) or data.is_active is False):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Você não pode remover o próprio acesso de admin"
        )
    return await service.update_user(db, user, role=data.role, is_active=data.is_active)
