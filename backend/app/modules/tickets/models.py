import enum
from datetime import datetime, time

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Enum,
    ForeignKey,
    Index,
    Sequence,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.modules.users.models import User


class Category(enum.StrEnum):
    equipment_request = "equipment_request"
    technical_issue = "technical_issue"
    system_access = "system_access"
    physical_access = "physical_access"
    other = "other"


class Priority(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Status(enum.StrEnum):
    open = "open"
    in_progress = "in_progress"
    waiting_user = "waiting_user"
    resolved = "resolved"
    closed = "closed"


class EventType(enum.StrEnum):
    created = "created"
    status_changed = "status_changed"
    assignee_changed = "assignee_changed"
    priority_changed = "priority_changed"
    category_changed = "category_changed"


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, native_enum=False, length=30, create_constraint=True)


ticket_number_seq = Sequence("ticket_number_seq", start=1)


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_status", "status"),
        Index("ix_tickets_requester_id", "requester_id"),
        Index("ix_tickets_assignee_id", "assignee_id"),
        Index("ix_tickets_created_at", "created_at"),
        Index("ix_tickets_resolved_at", "resolved_at"),
        Index("ix_tickets_first_response_at", "first_response_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(
        BigInteger,
        ticket_number_seq,
        server_default=ticket_number_seq.next_value(),
        unique=True,
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[Category] = mapped_column(_enum(Category, "ticket_category"))
    priority: Mapped[Priority] = mapped_column(_enum(Priority, "ticket_priority"))
    status: Mapped[Status] = mapped_column(_enum(Status, "ticket_status"), default=Status.open)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
    resolved_at: Mapped[datetime | None]
    closed_at: Mapped[datetime | None]
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    # SLA — metas em minutos úteis (snapshot da política na abertura/mudança de prioridade)
    sla_first_response_target: Mapped[int | None]
    sla_resolution_target: Mapped[int | None]
    first_response_due_at: Mapped[datetime | None]
    resolution_due_at: Mapped[datetime | None]
    sla_paused_at: Mapped[datetime | None]
    sla_paused_minutes: Mapped[int] = mapped_column(default=0, server_default="0")
    first_response_at: Mapped[datetime | None]
    first_response_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    # indicadores gravados no momento do evento (minutos úteis, descontando pausas)
    first_response_minutes: Mapped[int | None]
    resolution_minutes: Mapped[int | None]

    requester: Mapped[User] = relationship(foreign_keys=[requester_id], lazy="joined")
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id], lazy="joined")

    @property
    def code(self) -> str:
        return f"SON-{self.number:04d}"

    @property
    def sla(self):
        from app.modules.tickets.sla import status_of

        return status_of(self)


class SlaPolicy(Base):
    """Metas de SLA por prioridade, em minutos úteis."""

    __tablename__ = "sla_policies"

    priority: Mapped[Priority] = mapped_column(_enum(Priority, "sla_priority"), primary_key=True)
    first_response_minutes: Mapped[int]
    resolution_minutes: Mapped[int]


class SlaSettings(Base):
    """Expediente usado na contagem do SLA (linha única, id=1)."""

    __tablename__ = "sla_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_start: Mapped[time] = mapped_column(Time)
    business_end: Mapped[time] = mapped_column(Time)
    workdays: Mapped[list[int]] = mapped_column(JSON)  # 0 = segunda
    holidays: Mapped[list[str]] = mapped_column(JSON)  # datas ISO (AAAA-MM-DD)
    always_on: Mapped[bool] = mapped_column(Boolean, default=False)


class TicketMessage(Base):
    __tablename__ = "ticket_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    internal: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    author: Mapped[User] = relationship(lazy="joined")


class TicketAttachment(Base):
    __tablename__ = "ticket_attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("ticket_messages.id", ondelete="CASCADE")
    )
    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(255))
    internal: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class TicketEvent(Base):
    """Auditoria: toda mudança de status/responsável/prioridade/categoria."""

    __tablename__ = "ticket_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    type: Mapped[EventType] = mapped_column(_enum(EventType, "ticket_event_type"))
    from_value: Mapped[str | None] = mapped_column(String(100))
    to_value: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    actor: Mapped[User] = relationship(lazy="joined")
