"""Resolução da empresa pela URL e sessão de banco no contexto dela."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import TENANT_KEY, SessionLocal, get_db
from app.modules.platform.models import Tenant

# Subdomínios que nunca podem ser empresas
RESERVED_SLUGS = {"admin", "www", "api", "app", "console", "static", "mail", "status", "docs"}
CONSOLE_SLUG = "admin"


def slug_from_host(host: str, base_domain: str) -> str | None:
    host = host.split(":")[0].lower().rstrip(".")
    base = base_domain.lower().strip(".")
    if not host.endswith("." + base):
        return None
    sub = host[: -len(base) - 1]
    return sub if sub and "." not in sub else None


def request_slug(request: Request, settings: Settings) -> str | None:
    if settings.allow_tenant_header and (h := request.headers.get("x-tenant")):
        return h.strip().lower()
    return slug_from_host(request.headers.get("host", ""), settings.base_domain)


async def get_tenant_any_status(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Tenant:
    slug = request_slug(request, settings)
    if not slug or slug in RESERVED_SLUGS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa não encontrada")
    tenant = await db.scalar(select(Tenant).where(Tenant.slug == slug))
    if tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa não encontrada")
    return tenant


async def get_tenant(tenant: Annotated[Tenant, Depends(get_tenant_any_status)]) -> Tenant:
    if not tenant.is_active:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Acesso da empresa suspenso. Fale com a Sonand."
        )
    return tenant


CurrentTenant = Annotated[Tenant, Depends(get_tenant)]


async def get_tenant_db(tenant: CurrentTenant) -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        session.info[TENANT_KEY] = tenant.id
        yield session


TenantDB = Annotated[AsyncSession, Depends(get_tenant_db)]
