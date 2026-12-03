from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.security import bearer, create_token, decode_token, unauthorized
from app.core.urls import tenant_url
from app.modules.platform import service
from app.modules.platform.models import PlatformUser, Tenant
from app.modules.platform.schemas import (
    AdminInviteIn,
    AdminInviteOut,
    PlatformLoginIn,
    PlatformTokenOut,
    PlatformUserOut,
    TenantCreate,
    TenantCreated,
    TenantOut,
    TenantUpdate,
)
from app.modules.users.seats import usage_by_tenant

router = APIRouter(prefix="/api/platform", tags=["platform"])

DB = Annotated[AsyncSession, Depends(get_db)]  # sem empresa: RLS bloqueia dados das empresas
Cfg = Annotated[Settings, Depends(get_settings)]


async def get_platform_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)], db: DB, settings: Cfg
) -> PlatformUser:
    if creds is None:
        raise unauthorized()
    claims = decode_token(creds.credentials, aud="platform", settings=settings)
    user = await db.get(PlatformUser, int(claims["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso negado")
    return user


Operator = Annotated[PlatformUser, Depends(get_platform_user)]


def _out(request: Request, t: Tenant, usage: dict[int, int]) -> TenantOut:
    out = TenantOut.model_validate(t)
    out.url = tenant_url(request, t.slug, "/")
    out.users_used = usage.get(t.id, 0)
    return out


@router.post("/login", response_model=PlatformTokenOut)
async def login(data: PlatformLoginIn, db: DB, settings: Cfg):
    user = await service.login(db, email=data.email, password=data.password)
    return PlatformTokenOut(
        access_token=create_token(sub=user.id, aud="platform", settings=settings),
        user=PlatformUserOut.model_validate(user),
    )


@router.get("/me", response_model=PlatformUserOut)
async def me(user: Operator):
    return user


@router.get("/tenants", response_model=list[TenantOut])
async def list_tenants(request: Request, db: DB, _: Operator):
    usage = await usage_by_tenant(db)
    return [_out(request, t, usage) for t in await service.list_tenants(db)]


@router.post("/tenants", response_model=TenantCreated, status_code=201)
async def create_tenant(data: TenantCreate, request: Request, db: DB, _: Operator):
    tenant, raw = await service.create_tenant(db, data)
    return TenantCreated(
        tenant=_out(request, tenant, await usage_by_tenant(db)),
        admin_invite_url=tenant_url(request, tenant.slug, f"/convite/{raw}"),
    )


@router.get("/tenants/{tenant_id}", response_model=TenantOut)
async def get_tenant(tenant_id: int, request: Request, db: DB, _: Operator):
    tenant = await service.get_tenant(db, tenant_id)
    return _out(request, tenant, await usage_by_tenant(db))


@router.patch("/tenants/{tenant_id}", response_model=TenantOut)
async def update_tenant(tenant_id: int, data: TenantUpdate, request: Request, db: DB, _: Operator):
    tenant = await service.get_tenant(db, tenant_id)
    tenant = await service.update_tenant(db, tenant, data)
    return _out(request, tenant, await usage_by_tenant(db))


@router.post("/tenants/{tenant_id}/admin-invite", response_model=AdminInviteOut)
async def admin_invite(tenant_id: int, data: AdminInviteIn, request: Request, db: DB, _: Operator):
    tenant = await service.get_tenant(db, tenant_id)
    raw, expires = await service.admin_invite(db, tenant, email=data.email, name=data.name)
    return AdminInviteOut(
        invite_url=tenant_url(request, tenant.slug, f"/convite/{raw}"), expires_at=expires
    )
