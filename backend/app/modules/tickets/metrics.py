"""Métricas de atendimento por operador (TI/admin).

Atribuição:
- primeira resposta → quem respondeu primeiro (`first_response_by_id`);
- resolução → quem marcou como resolvido/fechou (`resolved_by_id`);
- reaberturas, fila e SLA estourado → responsável atual do chamado.
Tempos em minutos úteis, descontando pausas (aguardando usuário).
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.modules.departments.service import scope_for
from app.modules.tickets import sla
from app.modules.tickets.models import EventType, Status, Ticket, TicketEvent
from app.modules.tickets.schemas import MetricsOut, OperatorMetrics
from app.modules.tickets.service import sla_breached_clause
from app.modules.users.models import Role, User
from app.modules.users.schemas import UserRef

OPEN_STATUSES = (Status.open, Status.in_progress, Status.waiting_user)


@dataclass
class _Acc:
    fr_count: int = 0
    fr_minutes: int = 0
    fr_met: int = 0
    fr_tracked: int = 0
    res_count: int = 0
    res_minutes: int = 0
    res_minutes_n: int = 0
    res_met: int = 0
    res_tracked: int = 0
    reopened: int = 0
    open_assigned: int = 0
    open_breached: int = 0

    def add(self, other: "_Acc") -> None:
        for k in self.__dataclass_fields__:
            setattr(self, k, getattr(self, k) + getattr(other, k))

    def to_out(self, user: User | None) -> OperatorMetrics:
        def avg(total: int, n: int) -> float | None:
            return round(total / n, 1) if n else None

        def pct(met: int, n: int) -> float | None:
            return round(100 * met / n, 1) if n else None

        return OperatorMetrics(
            user=UserRef.model_validate(user) if user else None,
            first_responses=self.fr_count,
            avg_first_response_minutes=avg(self.fr_minutes, self.fr_count),
            first_response_sla_pct=pct(self.fr_met, self.fr_tracked),
            resolved=self.res_count,
            avg_resolution_minutes=avg(self.res_minutes, self.res_minutes_n),
            resolution_sla_pct=pct(self.res_met, self.res_tracked),
            reopened=self.reopened,
            open_assigned=self.open_assigned,
            open_breached=self.open_breached,
        )


def _range(date_from: date, date_to: date) -> tuple[datetime, datetime]:
    start = datetime.combine(date_from, time.min, sla.TZ)
    end = datetime.combine(date_to + timedelta(days=1), time.min, sla.TZ)
    return start, end


async def operator_metrics(
    db: AsyncSession, *, date_from: date | None, date_to: date | None, viewer: User
) -> MetricsOut:
    date_to = date_to or utcnow().astimezone(sla.TZ).date()
    date_from = date_from or date_to - timedelta(days=29)  # padrão: últimos 30 dias
    if date_from > date_to or (date_to - date_from).days > 366:
        raise HTTPException(400, "Período inválido (máximo de 1 ano)")
    start, end = _range(date_from, date_to)
    acc: dict[int | None, _Acc] = defaultdict(_Acc)
    # TI só conta chamados dos setores que atende; admin vê a empresa toda
    scope = await scope_for(db, viewer)
    mine = () if scope.departments is None else (Ticket.department_id.in_(scope.departments),)

    # primeiras respostas no período
    fr = await db.execute(
        select(
            Ticket.first_response_by_id,
            func.count(),
            func.coalesce(func.sum(Ticket.first_response_minutes), 0),
            func.count().filter(Ticket.first_response_at <= Ticket.first_response_due_at),
            func.count(Ticket.first_response_due_at),
        )
        .where(Ticket.first_response_at >= start, Ticket.first_response_at < end, *mine)
        .group_by(Ticket.first_response_by_id)
    )
    for uid, n, minutes, met, tracked in fr.all():
        a = acc[uid]
        a.fr_count, a.fr_minutes, a.fr_met, a.fr_tracked = n, minutes, met, tracked

    # resoluções no período
    res = await db.execute(
        select(
            Ticket.resolved_by_id,
            func.count(),
            func.coalesce(func.sum(Ticket.resolution_minutes), 0),
            func.count(Ticket.resolution_minutes),
            func.count().filter(Ticket.resolved_at <= Ticket.resolution_due_at),
            func.count(Ticket.resolution_due_at),
        )
        .where(Ticket.resolved_at >= start, Ticket.resolved_at < end, *mine)
        .group_by(Ticket.resolved_by_id)
    )
    for uid, n, minutes, minutes_n, met, tracked in res.all():
        a = acc[uid]
        a.res_count, a.res_minutes, a.res_minutes_n = n, minutes, minutes_n
        a.res_met, a.res_tracked = met, tracked

    # reaberturas no período (atribuídas ao responsável atual)
    reopen = await db.execute(
        select(Ticket.assignee_id, func.count())
        .join(TicketEvent, TicketEvent.ticket_id == Ticket.id)
        .where(
            TicketEvent.type == EventType.status_changed,
            TicketEvent.from_value == Status.resolved.value,
            TicketEvent.to_value == Status.open.value,
            TicketEvent.created_at >= start,
            TicketEvent.created_at < end,
            *mine,
        )
        .group_by(Ticket.assignee_id)
    )
    for uid, n in reopen.all():
        acc[uid].reopened = n

    # situação atual da fila (independe do período)
    queue = await db.execute(
        select(Ticket.assignee_id, func.count())
        .where(Ticket.status.in_(OPEN_STATUSES), *mine)
        .group_by(Ticket.assignee_id)
    )
    for uid, n in queue.all():
        acc[uid].open_assigned = n
    breached = await db.execute(
        select(Ticket.assignee_id, func.count())
        .where(sla_breached_clause(utcnow()), *mine)
        .group_by(Ticket.assignee_id)
    )
    for uid, n in breached.all():
        acc[uid].open_breached = n

    team = _Acc()
    for a in acc.values():
        team.add(a)

    # operadores: equipe ativa + quem aparece nos números (ex.: desativados)
    ids = {uid for uid in acc if uid is not None}
    staff = (
        await db.scalars(
            select(User).where(
                (User.role.in_([Role.ti, Role.admin]) & User.is_active.is_(True))
                | User.id.in_(ids or {-1})
            )
        )
    ).all()
    if viewer.role != Role.admin:
        staff = [u for u in staff if u.id == viewer.id]  # TI vê só os próprios números
    operators = sorted(
        (acc.get(u.id, _Acc()).to_out(u) for u in staff),
        key=lambda m: (-m.resolved, m.user.name if m.user else ""),
    )
    return MetricsOut(
        date_from=date_from, date_to=date_to, team=team.to_out(None), operators=operators
    )
