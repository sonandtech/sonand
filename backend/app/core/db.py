"""Banco de dados e contexto de empresa (tenant).

Isolamento: as tabelas de dados têm `tenant_id` e políticas de Row-Level Security
que comparam com `current_setting('app.tenant_id')`. A sessão guarda a empresa em
`session.info["tenant_id"]` e, no início de CADA transação, aplica
`set_config('app.tenant_id', ..., is_local => true)`. Sem empresa definida, as
políticas não retornam nenhuma linha (negação por padrão).
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, MetaData, event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.core.config import get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

TENANT_KEY = "tenant_id"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {datetime: DateTime(timezone=True)}


class TenantScoped:
    """Mixin das tabelas isoladas por empresa (protegidas por RLS)."""

    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)


def utcnow() -> datetime:
    return datetime.now(UTC)


engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


@event.listens_for(Session, "after_begin")
def _apply_tenant(session: Session, transaction, connection) -> None:
    tenant_id = session.info.get(TENANT_KEY)
    if tenant_id is not None:
        connection.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)}
        )


@event.listens_for(Session, "before_flush")
def _fill_tenant(session: Session, flush_context, instances) -> None:
    """Preenche tenant_id dos objetos novos com a empresa da sessão.

    O RLS (WITH CHECK) ainda recusa qualquer gravação em outra empresa.
    """
    tenant_id = session.info.get(TENANT_KEY)
    for obj in session.new:
        if isinstance(obj, TenantScoped) and obj.tenant_id is None:
            if tenant_id is None:
                raise RuntimeError(f"{type(obj).__name__} sem empresa definida na sessão")
            obj.tenant_id = tenant_id


async def use_tenant(session: AsyncSession, tenant_id: int) -> None:
    """Passa a operar no contexto de uma empresa (vale já na transação atual)."""
    session.info[TENANT_KEY] = tenant_id
    await session.execute(
        text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)}
    )


async def get_db() -> AsyncIterator[AsyncSession]:
    """Sessão SEM empresa: só enxerga tabelas globais (tenants, platform_users)."""
    async with SessionLocal() as session:
        yield session
