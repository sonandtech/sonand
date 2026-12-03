"""Licenças de usuários por empresa.

Regra: a empresa contrata `tenants.max_users` usuários; **um** administrador é incluso e não
conta. Ocupam vaga os usuários ativos, inclusive convites ainda não aceitos. Desativar libera
a vaga. `max_users` vazio = sem limite.
"""

from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import TENANT_KEY
from app.modules.platform.models import Tenant
from app.modules.users.models import Role, User


def billable(active: int, admins: int) -> int:
    return active - (1 if admins else 0)


@dataclass
class Seats:
    limit: int | None
    used: int

    @property
    def available(self) -> int | None:
        return None if self.limit is None else max(0, self.limit - self.used)

    @property
    def exceeded(self) -> bool:
        return self.limit is not None and self.used > self.limit


async def _counts(db: AsyncSession) -> tuple[int, int]:
    """Usuários ativos e admins ativos da empresa da sessão (RLS)."""
    row = (
        await db.execute(
            select(
                func.count(),
                func.count().filter(User.role == Role.admin),
            ).where(User.is_active.is_(True))
        )
    ).one()
    return row[0], row[1]


async def get_seats(db: AsyncSession, tenant: Tenant) -> Seats:
    active, admins = await _counts(db)
    return Seats(limit=tenant.max_users, used=billable(active, admins))


async def ensure_seat(db: AsyncSession, role: Role) -> None:
    """Garante vaga para mais um usuário ativo com este perfil, ou recusa.

    Trava a linha da empresa até o commit: dois convites simultâneos não furam o limite.
    """
    tenant = await db.scalar(
        select(Tenant).where(Tenant.id == db.info[TENANT_KEY]).with_for_update()
    )
    if tenant is None or tenant.max_users is None:
        return
    active, admins = await _counts(db)
    after = billable(active + 1, admins + (role == Role.admin))
    if after > tenant.max_users:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Limite de licenças atingido ({tenant.max_users} usuários além do administrador). "
            "Desative um usuário ou fale com a Sonand para ampliar o plano.",
        )


async def usage_by_tenant(db: AsyncSession) -> dict[int, int]:
    """Vagas usadas por empresa, para o console.

    O console não enxerga a tabela users (RLS); a função `tenant_seat_usage()` (SECURITY
    DEFINER, migration 0005) devolve só as contagens agregadas.
    """
    rows = await db.execute(text("SELECT tenant_id, active_users, admins FROM tenant_seat_usage()"))
    return {r.tenant_id: billable(r.active_users, r.admins) for r in rows}


async def ticket_usage_by_tenant(db: AsyncSession) -> dict[int, tuple[int, int]]:
    """Chamados em aberto e abertos nos últimos 30 dias, por empresa (função 0006)."""
    rows = await db.execute(
        text("SELECT tenant_id, open_tickets, tickets_30d FROM tenant_ticket_usage()")
    )
    return {r.tenant_id: (r.open_tickets, r.tickets_30d) for r in rows}
