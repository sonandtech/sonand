"""Dashboards personalizáveis: cada pessoa monta os seus painéis com widgets."""

from datetime import datetime

from sqlalchemy import JSON, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class Dashboard(TenantScoped, Base):
    __tablename__ = "dashboards"
    __table_args__ = (Index("ix_dashboards_user_position", "user_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    # [{"id": "w1", "type": "tickets_trend", "size": "m", "period": 30}, ...] na ordem da tela
    widgets: Mapped[list[dict]] = mapped_column(JSON)
    position: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
