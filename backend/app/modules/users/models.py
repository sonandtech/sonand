import enum
from datetime import datetime

from sqlalchemy import Enum, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class Role(enum.StrEnum):
    funcionario = "funcionario"
    ti = "ti"
    admin = "admin"


class User(TenantScoped, Base):
    __tablename__ = "users"
    # A mesma pessoa pode existir em duas empresas, como contas independentes
    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
        UniqueConstraint("tenant_id", "external_id", name="uq_users_tenant_external_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str | None] = mapped_column(String(64))  # oid do Microsoft Entra
    email: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="user_role", native_enum=False, length=20, create_constraint=True),
        default=Role.funcionario,
    )
    is_active: Mapped[bool] = mapped_column(default=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    # convite/redefinição de senha: só o hash do token fica no banco
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    invite_expires_at: Mapped[datetime | None]
    failed_logins: Mapped[int] = mapped_column(default=0, server_default="0")
    locked_until: Mapped[datetime | None]
    # versão das sessões: o token carrega a versão (sv) e deixa de valer quando ela muda
    # (troca/redefinição de senha, desativação, "sair de todos os dispositivos")
    session_version: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    @property
    def is_staff(self) -> bool:
        return self.role in (Role.ti, Role.admin)

    @property
    def has_password(self) -> bool:
        return self.password_hash is not None

    @property
    def microsoft(self) -> bool:
        return self.external_id is not None

    def revoke_sessions(self) -> None:
        self.session_version = (self.session_version or 0) + 1

    @property
    def status(self) -> str:
        if not self.is_active:
            return "inactive"
        if self.password_hash is None and self.external_id is None:
            return "invited"
        return "active"
