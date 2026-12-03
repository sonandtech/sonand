"""Chaves de API para integrações (outros sistemas chamando a API da empresa).

A chave age com as permissões de quem a criou (um admin) e pode ser só de leitura.
Só o hash SHA-256 fica no banco; o valor aparece uma única vez, na criação.
"""

import enum
from datetime import datetime

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TenantScoped
from app.modules.users.models import User


class KeyScope(enum.StrEnum):
    read = "read"  # só GET
    write = "write"  # leitura e escrita


class ApiKey(TenantScoped, Base):
    __tablename__ = "api_keys"
    __table_args__ = (UniqueConstraint("key_hash", name="uq_api_keys_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    prefix: Mapped[str] = mapped_column(String(16))  # início da chave, para reconhecer na lista
    key_hash: Mapped[str] = mapped_column(String(64))
    scope: Mapped[KeyScope] = mapped_column(
        Enum(KeyScope, name="api_key_scope", native_enum=False, length=10, create_constraint=True)
    )
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime | None]
    last_used_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]

    created_by: Mapped[User] = relationship(lazy="joined")
