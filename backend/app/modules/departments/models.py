"""Setores: para onde os chamados vão e quem da equipe pode vê-los.

- Membros de um setor (perfil ti) atendem os chamados dele.
- `DepartmentAccess` deixa os membros de um setor verem também os chamados de outro
  (configurado pelo admin). Sem essa ligação, um setor não vê os chamados do outro.
- Admin vê todos os setores.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class Department(TenantScoped, Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_departments_tenant_name"),
        UniqueConstraint("tenant_id", "email", name="uq_departments_tenant_email"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(200))
    # endereço que leva e-mails direto para este setor (ex.: rh@empresa.com.br)
    email: Mapped[str | None] = mapped_column(String(254))
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class DepartmentMember(TenantScoped, Base):
    __tablename__ = "department_members"

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class DepartmentAccess(TenantScoped, Base):
    """Membros de `department_id` podem ver os chamados de `target_id`."""

    __tablename__ = "department_access"
    __table_args__ = (CheckConstraint("department_id <> target_id", name="not_self"),)

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), primary_key=True
    )
    target_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), primary_key=True
    )
