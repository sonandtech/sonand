from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.contas.access import can_access as can_access_payables
from app.modules.dashboards.models import Dashboard
from app.modules.dashboards.schemas import (
    MAX_DASHBOARDS,
    STAFF_ONLY,
    DashboardIn,
    DashboardUpdate,
    Widget,
)
from app.modules.users.models import User


async def _check_widgets(db: AsyncSession, widgets: list[Widget], user: User) -> list[dict]:
    if not user.is_staff and (blocked := {w.type for w in widgets} & STAFF_ONLY):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Widgets disponíveis só para a TI: {', '.join(sorted(blocked))}",
        )
    if any(w.type == "payables" for w in widgets) and not await can_access_payables(db, user):
        # acesso retirado depois de montar o painel: o widget sai sem travar a edição
        widgets = [w for w in widgets if w.type != "payables"]
    return [w.model_dump(exclude_none=True) for w in widgets]


async def list_for(db: AsyncSession, user: User) -> list[Dashboard]:
    stmt = (
        select(Dashboard)
        .where(Dashboard.user_id == user.id)
        .order_by(Dashboard.position, Dashboard.id)
    )
    return list((await db.scalars(stmt)).all())


async def get_owned(db: AsyncSession, dashboard_id: int, user: User) -> Dashboard:
    d = await db.get(Dashboard, dashboard_id)
    if d is None or d.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Painel não encontrado")
    return d


async def create(db: AsyncSession, data: DashboardIn, user: User) -> Dashboard:
    count = await db.scalar(select(func.count()).where(Dashboard.user_id == user.id)) or 0
    if count >= MAX_DASHBOARDS:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Limite de {MAX_DASHBOARDS} painéis por pessoa"
        )
    d = Dashboard(
        user_id=user.id,
        name=data.name,
        widgets=await _check_widgets(db, data.widgets, user),
        position=count,
    )
    db.add(d)
    await db.commit()
    await db.refresh(d)
    return d


async def update(
    db: AsyncSession, dashboard_id: int, data: DashboardUpdate, user: User
) -> Dashboard:
    d = await get_owned(db, dashboard_id, user)
    if data.name is not None:
        d.name = data.name
    if data.widgets is not None:
        d.widgets = await _check_widgets(db, data.widgets, user)
    if data.position is not None:
        d.position = data.position
    await db.commit()
    await db.refresh(d)
    return d


async def delete(db: AsyncSession, dashboard_id: int, user: User) -> None:
    d = await get_owned(db, dashboard_id, user)
    await db.delete(d)
    await db.commit()
