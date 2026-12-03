from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import (
    AdminUser,
    CurrentUser,
    StaffUser,
    create_token,
    validate_microsoft_token,
)
from app.core.tenancy import CurrentTenant, TenantDB, get_tenant_any_status
from app.core.urls import tenant_url
from app.modules.contas.access import can_access as can_access_payables
from app.modules.notifications.templates import send_invite
from app.modules.platform.models import Tenant
from app.modules.users import service
from app.modules.users.models import Role, User
from app.modules.users.schemas import (
    AcceptInviteIn,
    ChangePasswordIn,
    DevLoginIn,
    InviteInfo,
    InviteOut,
    MeOut,
    MicrosoftLoginIn,
    PasswordLoginIn,
    SeatsOut,
    TenantInfo,
    TokenOut,
    UserInvite,
    UserOut,
    UserUpdate,
)
from app.modules.users.seats import get_seats

tenant_router = APIRouter(prefix="/api/tenant", tags=["tenant"])
auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
users_router = APIRouter(prefix="/api/users", tags=["users"])

Cfg = Annotated[Settings, Depends(get_settings)]


async def _me(db: AsyncSession, user: User) -> MeOut:
    """Usuário + permissões que montam o menu (iguais no login e em /me)."""
    out = MeOut.model_validate(user)
    out.can_payables = await can_access_payables(db, user)
    return out


async def _token(db: AsyncSession, user: User, tenant: Tenant, settings: Settings) -> TokenOut:
    return TokenOut(
        access_token=create_token(
            sub=user.id, aud="tenant", tid=tenant.id, sv=user.session_version, settings=settings
        ),
        user=await _me(db, user),
    )


@tenant_router.get("", response_model=TenantInfo)
async def tenant_info(
    tenant: Annotated[Tenant, Depends(get_tenant_any_status)], settings: Cfg
) -> TenantInfo:
    microsoft = settings.ms_enabled and bool(tenant.entra_tenant_id)
    return TenantInfo(
        slug=tenant.slug,
        name=tenant.name,
        status=tenant.status,
        dev_login=settings.dev_login,
        microsoft=microsoft,
        ms_client_id=settings.ms_client_id if microsoft else None,
        ms_api_scope=settings.ms_api_scope if microsoft else None,
    )


@auth_router.post("/login", response_model=TokenOut)
async def login(data: PasswordLoginIn, tenant: CurrentTenant, db: TenantDB, settings: Cfg):
    user = await service.login_password(db, email=data.email, password=data.password)
    return await _token(db, user, tenant, settings)


@auth_router.post("/microsoft", response_model=TokenOut)
async def login_microsoft(
    data: MicrosoftLoginIn, tenant: CurrentTenant, db: TenantDB, settings: Cfg
):
    claims = validate_microsoft_token(data.access_token, settings)
    user = await service.login_microsoft(db, tenant, claims)
    return await _token(db, user, tenant, settings)


def _ensure_dev(settings: Settings) -> None:
    if not settings.dev_login:
        raise HTTPException(status.HTTP_404_NOT_FOUND)


@auth_router.get("/dev-users", response_model=list[UserOut])
async def dev_users(db: TenantDB, settings: Cfg):
    _ensure_dev(settings)
    return await service.list_users(db, active_only=True)


@auth_router.post("/dev-login", response_model=TokenOut)
async def dev_login(data: DevLoginIn, tenant: CurrentTenant, db: TenantDB, settings: Cfg):
    _ensure_dev(settings)
    user = await service.get_user(db, data.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    return await _token(db, user, tenant, settings)


@auth_router.get("/invite/{token}", response_model=InviteInfo)
async def invite_info(token: str, db: TenantDB):
    user = await service.find_by_invite(db, token)
    return InviteInfo(email=user.email, name=user.name)


@auth_router.post("/invite/{token}", response_model=TokenOut)
async def accept_invite(
    token: str, data: AcceptInviteIn, tenant: CurrentTenant, db: TenantDB, settings: Cfg
):
    user = await service.accept_invite(db, token, name=data.name, password=data.password)
    return await _token(db, user, tenant, settings)


@auth_router.get("/me", response_model=MeOut)
async def me(user: CurrentUser, db: TenantDB):
    return await _me(db, user)


@auth_router.post("/password", response_model=TokenOut)
async def change_password(
    data: ChangePasswordIn, user: CurrentUser, tenant: CurrentTenant, db: TenantDB, settings: Cfg
):
    """Troca a própria senha. Devolve uma sessão nova; as demais são encerradas."""
    user = await service.change_password(
        db, user, current=data.current_password, new=data.new_password
    )
    return await _token(db, user, tenant, settings)


@auth_router.post("/logout-all", status_code=204)
async def logout_all(user: CurrentUser, db: TenantDB):
    """Encerra todas as sessões deste usuário, inclusive a atual."""
    await service.logout_everywhere(db, user)


@users_router.get("", response_model=list[UserOut])
async def list_users(
    db: TenantDB,
    _: StaffUser,
    role: Annotated[list[Role] | None, Query()] = None,
    active_only: bool = False,
):
    return await service.list_users(db, roles=role, active_only=active_only)


@users_router.get("/seats", response_model=SeatsOut)
async def seats(tenant: CurrentTenant, db: TenantDB, _: AdminUser):
    s = await get_seats(db, tenant)
    return SeatsOut(limit=s.limit, used=s.used, available=s.available, exceeded=s.exceeded)


@users_router.post("", response_model=InviteOut, status_code=201)
async def invite_user(
    data: UserInvite,
    request: Request,
    background: BackgroundTasks,
    tenant: CurrentTenant,
    db: TenantDB,
    _: AdminUser,
):
    user, raw = await service.invite_user(db, email=data.email, name=data.name, role=data.role)
    return InviteOut(
        user=UserOut.model_validate(user),
        invite_url=tenant_url(request, tenant.slug, f"/convite/{raw}"),
        expires_at=user.invite_expires_at,
        emailed=send_invite(background, request, tenant, user, raw, reset=False),
    )


@users_router.post("/{user_id}/invite", response_model=InviteOut)
async def reissue_invite(
    user_id: int,
    request: Request,
    background: BackgroundTasks,
    tenant: CurrentTenant,
    db: TenantDB,
    _: AdminUser,
):
    """Gera novo link de convite (pendente) ou de redefinição de senha."""
    user = await service.get_user(db, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    reset = user.status != "invited"
    raw = await service.reissue_invite(db, user)
    return InviteOut(
        user=UserOut.model_validate(user),
        invite_url=tenant_url(request, tenant.slug, f"/convite/{raw}"),
        expires_at=user.invite_expires_at,
        emailed=send_invite(background, request, tenant, user, raw, reset=reset),
    )


@users_router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: int, data: UserUpdate, db: TenantDB, admin: AdminUser):
    user = await service.get_user(db, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    if user.id == admin.id and (data.role not in (None, Role.admin) or data.is_active is False):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Você não pode remover o próprio acesso de admin"
        )
    return await service.update_user(
        db, user, role=data.role, is_active=data.is_active, actor=admin
    )
