"""Tabelas globais da plataforma Sonand (sem RLS: não contêm dados das empresas)."""

import enum
from datetime import datetime

from sqlalchemy import CheckConstraint, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TenantStatus(enum.StrEnum):
    active = "active"
    suspended = "suspended"


class Tenant(Base):
    """Empresa cliente. Acessa em <slug>.<BASE_DOMAIN>."""

    __tablename__ = "tenants"
    __table_args__ = (CheckConstraint("max_users >= 0", name="max_users_non_negative"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    ticket_prefix: Mapped[str] = mapped_column(String(6))
    status: Mapped[TenantStatus] = mapped_column(
        Enum(
            TenantStatus, name="tenant_status", native_enum=False, length=20, create_constraint=True
        ),
        default=TenantStatus.active,
    )
    # Diretório Microsoft Entra da empresa (habilita "Entrar com Microsoft")
    entra_tenant_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    # Licenças: usuários contratados além de 1 administrador incluso. Vazio = sem limite.
    max_users: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    @property
    def is_active(self) -> bool:
        return self.status == TenantStatus.active


class PlatformUser(Base):
    """Equipe Sonand que administra a plataforma (console). Não acessa dados das empresas."""

    __tablename__ = "platform_users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(default=True)
    failed_logins: Mapped[int] = mapped_column(default=0, server_default="0")
    locked_until: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
