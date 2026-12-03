from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.modules.departments.schemas import DepartmentRef
from app.modules.tickets.models import (
    Category,
    EventType,
    InboundOutcome,
    Priority,
    Source,
    Status,
)
from app.modules.users.schemas import UserRef


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


SlaState = Literal["none", "ok", "due_soon", "breached", "paused", "met"]


class SlaInfo(_Out):
    state: SlaState
    due_at: datetime | None = None
    target: Literal["first_response", "resolution"] | None = None


class TicketSummary(_Out):
    id: int
    number: int
    code: str
    title: str
    category: Category
    priority: Priority
    status: Status
    requester: UserRef
    assignee: UserRef | None
    department: DepartmentRef
    source: Source
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None
    sla: SlaInfo


class AttachmentOut(_Out):
    id: int
    message_id: int | None
    filename: str
    content_type: str
    size: int
    internal: bool
    created_at: datetime


class MessageOut(_Out):
    id: int
    author: UserRef
    body: str
    internal: bool
    created_at: datetime
    attachments: list[AttachmentOut] = []


class EventOut(_Out):
    id: int
    actor: UserRef
    type: EventType
    from_value: str | None
    to_value: str | None
    created_at: datetime


class TicketDetail(TicketSummary):
    description: str
    attachments: list[AttachmentOut]  # anexos da abertura (sem mensagem)
    messages: list[MessageOut]
    events: list[EventOut]
    allowed_transitions: list[Status]
    can_reopen: bool
    can_manage: bool  # equipe que atende o setor do chamado (notas internas, status...)
    assignable: list[UserRef]  # quem pode ser responsável (vazio se não pode gerenciar)
    first_response_due_at: datetime | None
    resolution_due_at: datetime | None
    first_response_at: datetime | None
    sla_paused_at: datetime | None


class TicketUpdate(BaseModel):
    """Campos alteráveis pela equipe do setor. `assignee_id: null` remove o responsável.

    `department_id` transfere o chamado para outro setor.
    """

    status: Status | None = None
    department_id: int | None = None
    assignee_id: int | None = None
    priority: Priority | None = None
    category: Category | None = None


class TicketPage(BaseModel):
    items: list[TicketSummary]
    total: int
    page: int
    page_size: int


class DashboardCounts(BaseModel):
    open: int
    in_progress: int
    waiting_user: int
    resolved_today: int
    sla_breached: int
    sla_due_soon: int


class DayCount(BaseModel):
    day: date
    opened: int
    resolved: int


class TicketStats(BaseModel):
    """Números para os gráficos dos dashboards (chamados visíveis para quem pede)."""

    days: int
    opened: int  # abertos no período
    resolved: int  # resolvidos no período
    by_category: dict[str, int]  # abertos no período
    by_priority: dict[str, int]  # abertos no período
    trend: list[DayCount]  # um item por dia, inclusive os zerados


class TicketFilters(BaseModel):
    status: list[Status] = []
    category: list[Category] = []
    priority: list[Priority] = []
    department: list[int] = []
    assignee: str | None = None  # id numérico, "me" ou "none"
    q: str | None = None
    sla: Literal["breached", "due_soon"] | None = None
    order: Literal["updated", "sla"] = "updated"
    created_from: date | None = None  # dia de abertura, inclusive (horário de Brasília)
    created_to: date | None = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


# ---------------------------------------------------------------- SLA (configuração)


class SlaPolicyIn(_Out):
    priority: Priority
    first_response_minutes: int = Field(ge=1, le=60 * 24 * 60)
    resolution_minutes: int = Field(ge=1, le=60 * 24 * 365)

    @model_validator(mode="after")
    def _check(self) -> "SlaPolicyIn":
        if self.first_response_minutes > self.resolution_minutes:
            raise ValueError("A primeira resposta não pode ter prazo maior que a resolução")
        return self


class SlaConfig(_Out):
    policies: list[SlaPolicyIn]
    business_start: time
    business_end: time
    workdays: list[int] = Field(min_length=1)
    holidays: list[date] = []
    always_on: bool = False

    @model_validator(mode="after")
    def _check(self) -> "SlaConfig":
        if {p.priority for p in self.policies} != set(Priority) or len(self.policies) != 3:
            raise ValueError("Informe uma política para cada prioridade")
        if any(d not in range(7) for d in self.workdays):
            raise ValueError("Dias úteis devem estar entre 0 (segunda) e 6 (domingo)")
        if not self.always_on and self.business_start >= self.business_end:
            raise ValueError("O início do expediente deve ser antes do fim")
        return self


# ---------------------------------------------------------------- métricas


class OperatorMetrics(BaseModel):
    user: UserRef | None  # None = linha de totais da equipe
    first_responses: int
    avg_first_response_minutes: float | None
    first_response_sla_pct: float | None
    resolved: int
    avg_resolution_minutes: float | None
    resolution_sla_pct: float | None
    reopened: int
    open_assigned: int
    open_breached: int


class MetricsOut(BaseModel):
    date_from: date
    date_to: date
    team: OperatorMetrics
    operators: list[OperatorMetrics]


# ---------------------------------------------------------------- chamados por e-mail


class MailSettingsIn(BaseModel):
    mailbox: EmailStr | None = None
    enabled: bool = False
    default_department_id: int | None = None


class MailSettingsOut(_Out):
    mailbox: str | None
    enabled: bool
    default_department_id: int | None
    last_sync_at: datetime | None
    last_sync_error: str | None
    integration: str = "simulated"
    microsoft_linked: bool = False


class MailSyncResult(BaseModel):
    created: int
    replied: int
    ignored: int
    error: str | None = None


class TicketRef(_Out):
    id: int
    code: str


class InboundEmailOut(_Out):
    id: int
    received_at: datetime
    from_email: str | None
    subject: str | None
    outcome: InboundOutcome
    detail: str | None
    ticket: TicketRef | None
