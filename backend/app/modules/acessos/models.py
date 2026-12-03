"""Acessos: recursos (portas Control iD, grupos e licenças Microsoft 365) e concessões."""

import enum
from datetime import datetime

from sqlalchemy import Enum, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TenantScoped
from app.modules.users.models import User


class ResourceKind(enum.StrEnum):
    door = "door"  # acesso físico: regra de acesso num equipamento Control iD
    m365_group = "m365_group"  # grupo do Entra ID / Microsoft 365 (sistemas, pastas, Teams)
    m365_license = "m365_license"  # licença (skuId) do Microsoft 365

    @property
    def physical(self) -> bool:
        return self is ResourceKind.door


class GrantStatus(enum.StrEnum):
    active = "active"
    revoked = "revoked"
    failed = "failed"  # a integração recusou a concessão; pode tentar de novo


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, native_enum=False, length=20, create_constraint=True)


class AccessResource(TenantScoped, Base):
    __tablename__ = "access_resources"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[ResourceKind] = mapped_column(_enum(ResourceKind, "resource_kind"))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    # porta: id da regra de acesso no equipamento; grupo: object id; licença: skuId
    external_id: Mapped[str | None] = mapped_column(String(100))
    # só portas: endereço e login do equipamento (senha criptografada, nunca devolvida)
    device_url: Mapped[str | None] = mapped_column(String(200))
    device_login: Mapped[str | None] = mapped_column(String(100))
    device_secret: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    @property
    def has_device_password(self) -> bool:
        return bool(self.device_secret)


class AccessGrant(TenantScoped, Base):
    __tablename__ = "access_grants"
    __table_args__ = (
        # no máximo uma concessão ativa por pessoa e recurso
        Index(
            "uq_access_grants_active",
            "tenant_id",
            "resource_id",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index("ix_access_grants_user_id", "user_id"),
        Index("ix_access_grants_ticket_id", "ticket_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("access_resources.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[GrantStatus] = mapped_column(_enum(GrantStatus, "grant_status"))
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("tickets.id", ondelete="SET NULL"))
    expires_at: Mapped[datetime | None]  # acesso temporário (visitante, prestador)
    notes: Mapped[str | None] = mapped_column(Text)
    external_ref: Mapped[str | None] = mapped_column(String(100))  # id no sistema externo
    last_error: Mapped[str | None] = mapped_column(Text)
    granted_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[datetime | None]
    revoked_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    revoked_at: Mapped[datetime | None]
    revoke_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    resource: Mapped[AccessResource] = relationship(lazy="joined")
    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")
    granted_by: Mapped[User] = relationship(foreign_keys=[granted_by_id], lazy="joined")
    revoked_by: Mapped[User | None] = relationship(foreign_keys=[revoked_by_id], lazy="joined")
