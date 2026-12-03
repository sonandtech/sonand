"""Regras do módulo Acessos.

- Conceder chama a integração (Graph / Control iD, ou simulação). Se ela falhar, a concessão
  fica `failed` com o motivo e pode ser tentada de novo — nada é dado como concedido sem a
  confirmação do sistema externo.
- Revogar também passa pela integração; se falhar, a concessão continua ativa com
  `last_error` (aparece em "Precisa de atenção") para ninguém achar que o acesso caiu.
- Desativar um usuário revoga todos os acessos dele (desligamento).
- Acesso temporário (`expires_at`) é revogado pela varredura periódica.
- Concessão pode nascer de um chamado de "Acesso a sistema" / "Acesso físico"; o chamado
  recebe nota interna.
"""

import asyncio
import logging
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import encrypt
from app.core.db import TENANT_KEY, SessionLocal, use_tenant, utcnow
from app.modules.acessos.models import AccessGrant, AccessResource, GrantStatus, ResourceKind
from app.modules.acessos.providers import IntegrationError, Target, provider_for
from app.modules.acessos.schemas import GrantIn, ResourceCreate, ResourceUpdate
from app.modules.platform.models import Tenant, TenantStatus
from app.modules.tickets.models import Category, Ticket, TicketMessage
from app.modules.users.models import User

log = logging.getLogger("sonand.acessos")
KIND_TEXT = {
    ResourceKind.door: "acesso físico",
    ResourceKind.m365_group: "grupo",
    ResourceKind.m365_license: "licença",
}


async def _tenant(db: AsyncSession) -> Tenant:
    return await db.get(Tenant, db.info[TENANT_KEY])


# ------------------------------------------------------------------ recursos


async def list_resources(db: AsyncSession, *, include_inactive: bool = False):
    counts = dict(
        (
            await db.execute(
                select(AccessGrant.resource_id, func.count())
                .where(AccessGrant.status == GrantStatus.active)
                .group_by(AccessGrant.resource_id)
            )
        ).all()
    )
    stmt = select(AccessResource).order_by(AccessResource.kind, AccessResource.name)
    if not include_inactive:
        stmt = stmt.where(AccessResource.is_active.is_(True))
    resources = list((await db.scalars(stmt)).all())
    return resources, counts


async def get_resource(db: AsyncSession, resource_id: int) -> AccessResource:
    res = await db.get(AccessResource, resource_id)
    if res is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Recurso não encontrado")
    return res


def _apply(res: AccessResource, fields: dict) -> None:
    password = fields.pop("device_password", None)
    for k, v in fields.items():
        setattr(res, k, v.strip() if isinstance(v, str) else v)
    if password:
        res.device_secret = encrypt(password)


async def create_resource(db: AsyncSession, data: ResourceCreate) -> AccessResource:
    res = AccessResource()
    _apply(res, data.model_dump())
    db.add(res)
    await db.commit()
    await db.refresh(res)
    return res


async def update_resource(
    db: AsyncSession, res: AccessResource, data: ResourceUpdate
) -> AccessResource:
    fields = data.model_dump(exclude_unset=True)
    if fields.get("is_active") is None:
        fields.pop("is_active", None)
    if not res.kind.physical:
        for k in ("device_url", "device_login", "device_password"):
            fields.pop(k, None)
    _apply(res, fields)
    await db.commit()
    await db.refresh(res)
    return res


# ------------------------------------------------------------------ concessões


async def get_grant(db: AsyncSession, grant_id: int) -> AccessGrant:
    grant = await db.scalar(
        select(AccessGrant)
        .where(AccessGrant.id == grant_id)
        .execution_options(populate_existing=True)
    )
    if grant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Concessão não encontrada")
    return grant


async def list_grants(
    db: AsyncSession,
    *,
    status_: list[GrantStatus] | None = None,
    resource_id: int | None = None,
    user_id: int | None = None,
    ticket_id: int | None = None,
    attention: bool = False,
    q: str | None = None,
    limit: int = 500,
) -> list[AccessGrant]:
    stmt = select(AccessGrant).order_by(AccessGrant.id.desc()).limit(limit)
    if status_:
        stmt = stmt.where(AccessGrant.status.in_(status_))
    if resource_id:
        stmt = stmt.where(AccessGrant.resource_id == resource_id)
    if user_id:
        stmt = stmt.where(AccessGrant.user_id == user_id)
    if ticket_id:
        stmt = stmt.where(AccessGrant.ticket_id == ticket_id)
    if attention:
        stmt = stmt.where(_attention())
    if q:
        like = f"%{q.strip()}%"
        stmt = (
            stmt.join(AccessGrant.user)
            .join(AccessGrant.resource)
            .where(
                or_(User.name.ilike(like), User.email.ilike(like), AccessResource.name.ilike(like))
            )
        )
    return list((await db.scalars(stmt)).unique().all())


def _attention():
    return or_(
        AccessGrant.status == GrantStatus.failed,
        (AccessGrant.status == GrantStatus.active) & AccessGrant.last_error.is_not(None),
    )


async def _access_ticket(db: AsyncSession, ticket_id: int, res: AccessResource) -> Ticket:
    ticket = await db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Chamado não encontrado")
    expected = Category.physical_access if res.kind.physical else Category.system_access
    if ticket.category != expected:
        label = "Acesso físico" if res.kind.physical else "Acesso a sistema"
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f'Este recurso só pode ser vinculado a chamados de "{label}"',
        )
    return ticket


def _note(db: AsyncSession, grant: AccessGrant, actor: User, text: str) -> None:
    if grant.ticket_id:
        db.add(
            TicketMessage(ticket_id=grant.ticket_id, author_id=actor.id, internal=True, body=text)
        )


async def _run_grant(db: AsyncSession, grant: AccessGrant, actor: User) -> None:
    res, user = grant.resource, grant.user
    try:
        grant.external_ref = await provider_for(res.kind).grant(
            Target(await _tenant(db), res, user)
        )
    except IntegrationError as exc:
        grant.status, grant.last_error = GrantStatus.failed, str(exc)
        _note(db, grant, actor, f"Falha ao conceder {res.name} a {user.name}: {exc}")
        return
    grant.status, grant.last_error, grant.granted_at = GrantStatus.active, None, utcnow()
    until = f" até {grant.expires_at:%d/%m/%Y}" if grant.expires_at else ""
    _note(db, grant, actor, f"Acesso concedido: {res.name} para {user.name}{until}.")


async def create_grant(db: AsyncSession, data: GrantIn, actor: User) -> AccessGrant:
    res = await get_resource(db, data.resource_id)
    if not res.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Recurso desativado")
    ticket = await _access_ticket(db, data.ticket_id, res) if data.ticket_id else None
    user = await db.get(User, data.user_id) if data.user_id else ticket.requester
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pessoa não encontrada")
    if not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Usuário desativado")
    if data.expires_at and data.expires_at <= utcnow():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A validade precisa ser no futuro")
    if await db.scalar(
        select(AccessGrant.id).where(
            AccessGrant.resource_id == res.id,
            AccessGrant.user_id == user.id,
            AccessGrant.status == GrantStatus.active,
        )
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, f"{user.name} já tem este acesso")

    grant = AccessGrant(
        resource=res,
        user=user,
        status=GrantStatus.failed,  # vira active quando a integração confirma
        ticket_id=ticket.id if ticket else None,
        expires_at=data.expires_at,
        notes=(data.notes or "").strip() or None,
        granted_by_id=actor.id,
    )
    db.add(grant)
    await _run_grant(db, grant, actor)
    try:
        await db.commit()
    except IntegrityError as exc:  # corrida: outra concessão igual no mesmo instante
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"{user.name} já tem este acesso") from exc
    return await get_grant(db, grant.id)


async def retry_grant(db: AsyncSession, grant: AccessGrant, actor: User) -> AccessGrant:
    if grant.status == GrantStatus.failed:
        await _run_grant(db, grant, actor)
    elif grant.status == GrantStatus.active and grant.last_error:
        await _run_revoke(db, grant, actor, grant.revoke_reason or "Nova tentativa")
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nada a tentar de novo")
    await db.commit()
    return await get_grant(db, grant.id)


async def _run_revoke(db: AsyncSession, grant: AccessGrant, actor: User | None, reason: str):
    res, user = grant.resource, grant.user
    try:
        await provider_for(res.kind).revoke(
            Target(await _tenant(db), res, user), grant.external_ref
        )
    except IntegrationError as exc:
        grant.last_error = f"Falha ao revogar: {exc}"
        grant.revoke_reason = reason
        return False
    grant.status, grant.last_error = GrantStatus.revoked, None
    grant.revoked_at, grant.revoked_by_id, grant.revoke_reason = (
        utcnow(),
        actor and actor.id,
        reason,
    )
    if actor:
        _note(db, grant, actor, f"Acesso revogado: {res.name} de {user.name} ({reason}).")
    return True


async def revoke_grant(
    db: AsyncSession, grant: AccessGrant, actor: User, reason: str | None
) -> AccessGrant:
    if grant.status == GrantStatus.revoked:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Acesso já revogado")
    if grant.status == GrantStatus.failed:  # nunca chegou a valer: só arquiva
        grant.status, grant.revoked_at, grant.revoked_by_id = (
            GrantStatus.revoked,
            utcnow(),
            actor.id,
        )
        grant.revoke_reason = reason or "Cancelada"
        await db.commit()
        return await get_grant(db, grant.id)
    ok = await _run_revoke(db, grant, actor, (reason or "").strip() or "Revogado pela TI")
    await db.commit()
    if not ok:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, grant.last_error)
    return await get_grant(db, grant.id)


async def revoke_all_for_user(db: AsyncSession, user: User, actor: User | None) -> int:
    """Desligamento: revoga tudo o que a pessoa tem. Não faz commit (é do chamador)."""
    grants = await list_grants(db, user_id=user.id, status_=[GrantStatus.active])
    for g in grants:
        await _run_revoke(db, g, actor, "Usuário desativado")
    return len(grants)


async def expire_due(db: AsyncSession) -> int:
    """Revoga os acessos temporários vencidos da empresa da sessão."""
    grants = list(
        (
            await db.scalars(
                select(AccessGrant).where(
                    AccessGrant.status == GrantStatus.active,
                    AccessGrant.expires_at <= utcnow(),
                    AccessGrant.last_error.is_(None),
                )
            )
        )
        .unique()
        .all()
    )
    for g in grants:
        await _run_revoke(db, g, None, "Validade expirada")
    await db.commit()
    return len(grants)


async def expire_all_tenants() -> int:
    total = 0
    async with SessionLocal() as db:
        tenant_ids = (
            await db.scalars(select(Tenant.id).where(Tenant.status == TenantStatus.active))
        ).all()
    for tid in tenant_ids:
        async with SessionLocal() as db:
            await use_tenant(db, tid)
            try:
                total += await expire_due(db)
            except Exception:  # uma empresa com problema não trava as outras
                log.exception("Falha ao expirar acessos da empresa %s", tid)
    return total


async def expiry_loop() -> None:
    minutes = get_settings().access_expiry_sweep_minutes
    while True:
        await asyncio.sleep(minutes * 60)
        try:
            if n := await expire_all_tenants():
                log.info("%s acesso(s) temporário(s) revogado(s)", n)
        except Exception:
            log.exception("Falha na varredura de acessos vencidos")


async def ticket_refs(db: AsyncSession, grants: list[AccessGrant]) -> dict[int, Ticket]:
    ids = {g.ticket_id for g in grants if g.ticket_id}
    if not ids:
        return {}
    return {t.id: t for t in (await db.scalars(select(Ticket).where(Ticket.id.in_(ids)))).all()}


async def summary(db: AsyncSession) -> dict:
    active = AccessGrant.status == GrantStatus.active
    rows = dict(
        (
            await db.execute(
                select(AccessResource.kind, func.count())
                .select_from(AccessGrant)
                .join(AccessGrant.resource)
                .where(active)
                .group_by(AccessResource.kind)
            )
        ).all()
    )
    soon = utcnow() + timedelta(days=7)
    tenant = await _tenant(db)
    return {
        "active": sum(rows.values()),
        "doors": rows.get(ResourceKind.door, 0),
        "systems": sum(v for k, v in rows.items() if k != ResourceKind.door),
        "attention": await db.scalar(
            select(func.count()).select_from(AccessGrant).where(_attention())
        ),
        "expiring_7d": await db.scalar(
            select(func.count())
            .select_from(AccessGrant)
            .where(active, AccessGrant.expires_at.is_not(None), AccessGrant.expires_at <= soon)
        ),
        "integration": get_settings().access_integration,
        "microsoft_linked": bool(tenant.entra_tenant_id),
    }
