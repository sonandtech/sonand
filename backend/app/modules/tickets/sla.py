"""SLA de chamados: calendário de horário útil e regras de prazo/pausa.

Prazos são contados em minutos úteis (expediente configurável, sem feriados).
O relógio de resolução pausa enquanto o chamado está "Aguardando usuário" ou
"Resolvido" (se for reaberto, o tempo resolvido não conta contra a TI).
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.db import utcnow
from app.modules.tickets.models import Status, Ticket

TZ = ZoneInfo("America/Sao_Paulo")
PAUSED_STATUSES = {Status.waiting_user, Status.resolved}
DONE_STATUSES = {Status.resolved, Status.closed}
ACTIVE_STATUSES = {Status.open, Status.in_progress}
# "Vence em breve": faltam até 25% da meta, limitado a 2h (ex.: meta de 1h → últimos 15 min)
DUE_SOON = timedelta(hours=2)
DUE_SOON_FRACTION = 0.25


def due_soon_window(target_minutes: int | None) -> timedelta:
    if not target_minutes:
        return DUE_SOON
    return min(DUE_SOON, timedelta(minutes=target_minutes * DUE_SOON_FRACTION))


MAX_DAYS = 3660  # trava de segurança para calendários sem dias úteis


@dataclass(frozen=True)
class Calendar:
    start: time = time(8, 0)
    end: time = time(18, 0)
    workdays: frozenset[int] = frozenset({0, 1, 2, 3, 4})  # 0 = segunda
    holidays: frozenset[date] = field(default_factory=frozenset)
    always_on: bool = False  # 24x7

    def _window(self, day: date) -> tuple[datetime, datetime] | None:
        if day.weekday() not in self.workdays or day in self.holidays:
            return None
        return datetime.combine(day, self.start, TZ), datetime.combine(day, self.end, TZ)

    def minutes_between(self, a: datetime, b: datetime) -> int:
        """Minutos úteis entre `a` e `b` (0 se b <= a)."""
        if b <= a:
            return 0
        if self.always_on:
            return int((b - a).total_seconds() // 60)
        a_local, b_local = a.astimezone(TZ), b.astimezone(TZ)
        total = 0.0
        day = a_local.date()
        while day <= b_local.date():
            if win := self._window(day):
                lo, hi = max(win[0], a_local), min(win[1], b_local)
                if hi > lo:
                    total += (hi - lo).total_seconds()
            day += timedelta(days=1)
        return int(total // 60)

    def add_minutes(self, start: datetime, minutes: int) -> datetime:
        """Momento em que se completam `minutes` úteis a partir de `start`."""
        if self.always_on:
            return start + timedelta(minutes=minutes)
        remaining = timedelta(minutes=max(minutes, 0))
        cur = start.astimezone(TZ)
        day = cur.date()
        for _ in range(MAX_DAYS):
            if win := self._window(day):
                lo = max(win[0], cur)
                if win[1] > lo:
                    available = win[1] - lo
                    if remaining <= available:
                        return (lo + remaining).astimezone(UTC)
                    remaining -= available
            day += timedelta(days=1)
        raise ValueError("Calendário de SLA sem dias úteis")


# ---------------------------------------------------------------- regras no chamado


def init_ticket(ticket: Ticket, *, first_response: int, resolution: int, cal: Calendar) -> None:
    """Define metas (snapshot da política vigente) e prazos na abertura."""
    ticket.sla_first_response_target = first_response
    ticket.sla_resolution_target = resolution
    ticket.sla_paused_minutes = 0
    recompute_due(ticket, cal)


def recompute_due(ticket: Ticket, cal: Calendar) -> None:
    if ticket.sla_resolution_target is None or ticket.sla_first_response_target is None:
        return
    ticket.first_response_due_at = cal.add_minutes(
        ticket.created_at, ticket.sla_first_response_target
    )
    ticket.resolution_due_at = cal.add_minutes(
        ticket.created_at, ticket.sla_resolution_target + (ticket.sla_paused_minutes or 0)
    )


def change_targets(ticket: Ticket, *, first_response: int, resolution: int, cal: Calendar) -> None:
    """Mudança de prioridade: aplica as metas da nova prioridade desde a abertura."""
    if ticket.resolution_due_at is None:
        return  # chamado anterior ao SLA
    ticket.sla_first_response_target = first_response
    ticket.sla_resolution_target = resolution
    recompute_due(ticket, cal)


def register_first_response(ticket: Ticket, *, by_id: int, now: datetime, cal: Calendar) -> None:
    if ticket.first_response_at is not None:
        return
    ticket.first_response_at = now
    ticket.first_response_by_id = by_id
    ticket.first_response_minutes = cal.minutes_between(ticket.created_at, now)


def on_status_change(
    ticket: Ticket, old: Status, new: Status, *, actor_id: int, now: datetime, cal: Calendar
) -> None:
    """Atualiza pausa, prazos e indicadores de resolução. Chamar antes de mudar o status."""
    tracked = ticket.resolution_due_at is not None

    # saindo de pausa: acumula o tempo pausado e empurra o prazo
    if old in PAUSED_STATUSES and new not in PAUSED_STATUSES and ticket.sla_paused_at:
        ticket.sla_paused_minutes = (ticket.sla_paused_minutes or 0) + cal.minutes_between(
            ticket.sla_paused_at, now
        )
        ticket.sla_paused_at = None
        if new != Status.closed:
            recompute_due(ticket, cal)

    # reabertura: deixa de contar como resolvido
    if old == Status.resolved and new not in DONE_STATUSES:
        ticket.resolved_by_id = None
        ticket.resolution_minutes = None

    # resolvido/fechado agora
    if new in DONE_STATUSES and old not in DONE_STATUSES:
        ticket.resolved_by_id = actor_id
        if tracked:
            # resolver sem ter respondido conta como primeira resposta
            register_first_response(ticket, by_id=actor_id, now=now, cal=cal)
            ticket.resolution_minutes = max(
                0, cal.minutes_between(ticket.created_at, now) - (ticket.sla_paused_minutes or 0)
            )

    # entrando em pausa
    if new in PAUSED_STATUSES and old not in PAUSED_STATUSES and tracked:
        ticket.sla_paused_at = now


@dataclass
class SlaStatus:
    state: str  # none | ok | due_soon | breached | paused | met
    due_at: datetime | None = None
    target: str | None = None  # first_response | resolution


def status_of(ticket: Ticket, now: datetime | None = None) -> SlaStatus:
    if ticket.resolution_due_at is None:
        return SlaStatus("none")
    now = now or utcnow()
    if ticket.status in DONE_STATUSES and ticket.resolved_at is not None:
        met = ticket.resolved_at <= ticket.resolution_due_at
        return SlaStatus("met" if met else "breached", ticket.resolution_due_at, "resolution")
    if ticket.sla_paused_at is not None:
        return SlaStatus("paused", ticket.resolution_due_at, "resolution")

    candidates = [(ticket.resolution_due_at, "resolution", ticket.sla_resolution_target)]
    if ticket.first_response_at is None and ticket.first_response_due_at is not None:
        candidates.append(
            (ticket.first_response_due_at, "first_response", ticket.sla_first_response_target)
        )
    due, target, _ = min(candidates, key=lambda c: c[0])
    if due < now:
        return SlaStatus("breached", due, target)
    if any(d - now <= due_soon_window(t) for d, _, t in candidates):
        soonest = min(c for c in candidates if c[0] - now <= due_soon_window(c[2]))
        return SlaStatus("due_soon", soonest[0], soonest[1])
    return SlaStatus("ok", due, target)
