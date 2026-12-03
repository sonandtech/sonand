"""Console Sonand: gestão de empresas. Nunca lê chamados ou dados das empresas."""

import re
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import TENANT_KEY, use_tenant, utcnow
from app.core.passwords import hash_password, verify_password
from app.modules.platform.models import PlatformUser, Tenant, TenantStatus
from app.modules.platform.schemas import TenantCreate, TenantUpdate
from app.modules.tickets.service import provision_tenant
from app.modules.users import service as users_service
from app.modules.users.models import Role, User
from app.modules.users.seats import ensure_seat


async def login(db: AsyncSession, *, email: str, password: str) -> PlatformUser:
    settings = get_settings()
    user = await db.scalar(select(PlatformUser).where(PlatformUser.email == email.lower()))
    now = utcnow()
    if user is not None and user.locked_until and user.locked_until > now:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitas tentativas. Aguarde.")
    ok = verify_password(password, user.password_hash if user else None)
    if user is None or not ok or not user.is_active:
        if user is not None and not ok:
            user.failed_logins += 1
            if user.failed_logins >= settings.max_failed_logins:
                user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
                user.failed_logins = 0
            await db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha inválidos")
    user.failed_logins, user.locked_until = 0, None
    await db.commit()
    return user


async def create_platform_user(db: AsyncSession, *, email: str, name: str, password: str):
    db.add(PlatformUser(email=email.lower(), name=name, password_hash=hash_password(password)))
    await db.commit()


def _default_prefix(slug: str) -> str:
    letters = re.sub(r"[^a-z]", "", slug).upper()
    return (letters[:3] or "TKT").ljust(2, "X")


async def list_tenants(db: AsyncSession) -> list[Tenant]:
    return list((await db.scalars(select(Tenant).order_by(Tenant.name))).all())


async def get_tenant(db: AsyncSession, tenant_id: int) -> Tenant:
    tenant = await db.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa não encontrada")
    return tenant


async def create_tenant(db: AsyncSession, data: TenantCreate) -> tuple[Tenant, str]:
    tenant = Tenant(
        slug=data.slug,
        name=data.name.strip(),
        ticket_prefix=data.ticket_prefix or _default_prefix(data.slug),
        entra_tenant_id=data.entra_tenant_id,
        max_users=data.max_users,
        status=TenantStatus.active,
    )
    db.add(tenant)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Endereço ou diretório Microsoft já usado por outra empresa"
        ) from exc
    # A partir daqui a sessão opera DENTRO da nova empresa (RLS) para criar os dados iniciais
    await use_tenant(db, tenant.id)
    await provision_tenant(db)
    admin = User(email=data.admin_email.lower(), name=data.admin_name.strip(), role=Role.admin)
    raw = users_service._issue_invite(admin)
    db.add(admin)
    await db.commit()
    db.info.pop(TENANT_KEY, None)
    await db.refresh(tenant)
    return tenant, raw


async def update_tenant(db: AsyncSession, tenant: Tenant, data: TenantUpdate) -> Tenant:
    changes = data.model_dump(exclude_unset=True)
    for field in ("name", "ticket_prefix", "status"):
        if changes.get(field) is not None:
            setattr(tenant, field, changes[field])
    if "entra_tenant_id" in changes:
        tenant.entra_tenant_id = changes["entra_tenant_id"]
    if "max_users" in changes:  # null = sem limite; reduzir abaixo do uso só bloqueia novos
        tenant.max_users = changes["max_users"]
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Diretório Microsoft já vinculado a outra empresa"
        ) from exc
    await db.refresh(tenant)
    return tenant


async def admin_invite(db: AsyncSession, tenant: Tenant, *, email: str, name: str):
    """Convite (ou novo link) para um administrador da empresa — p.ex. se perderam o acesso."""
    await use_tenant(db, tenant.id)
    try:
        user = await db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            await ensure_seat(db, Role.admin)
            user = User(email=email.lower(), name=name.strip(), role=Role.admin)
            db.add(user)
        elif not user.is_active:
            await ensure_seat(db, Role.admin)  # reativar ocupa vaga de novo
        reset = user.password_hash is not None
        user.role = Role.admin
        user.is_active = True
        raw = users_service._issue_invite(user)
        await db.commit()
        return raw, user.invite_expires_at, reset
    finally:
        db.info.pop(TENANT_KEY, None)
