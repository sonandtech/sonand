from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.tickets.models import Category, EventType, Priority, Status
from app.modules.users.schemas import UserRef


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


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
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None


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


class TicketUpdate(BaseModel):
    """Campos alteráveis pela TI. `assignee_id: null` remove o responsável."""

    status: Status | None = None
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


class TicketFilters(BaseModel):
    status: list[Status] = []
    category: list[Category] = []
    priority: list[Priority] = []
    assignee: str | None = None  # id numérico, "me" ou "none"
    q: str | None = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
