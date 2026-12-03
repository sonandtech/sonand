"""Regras do estoque.

- Saldo só muda por movimentação (auditoria completa); a linha do item é travada durante
  a movimentação, então duas saídas simultâneas não deixam o saldo negativo.
- Saída nunca deixa o saldo negativo. Ajuste define o saldo contado no inventário.
- Saída pode ser vinculada a um chamado de "Pedido de equipamento"; o chamado recebe uma
  nota interna registrando a entrega.
"""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.modules.estoque.models import InventoryItem, InventoryMovement, ItemCategory, MovementKind
from app.modules.estoque.schemas import ItemCreate, ItemUpdate, MovementIn
from app.modules.tickets.models import Category, Ticket, TicketMessage
from app.modules.users.models import User

SKU_TAKEN = "Já existe um item com este código (SKU)"


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Item não encontrado")


async def list_items(
    db: AsyncSession,
    *,
    q: str | None = None,
    category: ItemCategory | None = None,
    low_stock: bool = False,
    include_inactive: bool = False,
) -> list[InventoryItem]:
    stmt = select(InventoryItem).order_by(InventoryItem.name)
    if not include_inactive:
        stmt = stmt.where(InventoryItem.is_active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                InventoryItem.name.ilike(like),
                InventoryItem.sku.ilike(like),
                InventoryItem.location.ilike(like),
            )
        )
    if category:
        stmt = stmt.where(InventoryItem.category == category)
    if low_stock:
        stmt = stmt.where(InventoryItem.quantity <= InventoryItem.min_quantity)
    return list((await db.scalars(stmt.limit(1000))).all())


async def get_item(db: AsyncSession, item_id: int, *, lock: bool = False) -> InventoryItem:
    stmt = select(InventoryItem).where(InventoryItem.id == item_id)
    if lock:
        stmt = stmt.with_for_update()
    item = await db.scalar(stmt)
    if item is None:
        raise _not_found()
    return item


async def _commit_unique(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, SKU_TAKEN) from exc


async def create_item(db: AsyncSession, data: ItemCreate, actor: User) -> InventoryItem:
    fields = data.model_dump(exclude={"initial_quantity"})
    fields["sku"] = fields["sku"].strip().upper()
    item = InventoryItem(**fields, quantity=data.initial_quantity)
    db.add(item)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, SKU_TAKEN) from exc
    if data.initial_quantity:
        db.add(
            InventoryMovement(
                item_id=item.id,
                kind=MovementKind.entry,
                delta=data.initial_quantity,
                balance_after=data.initial_quantity,
                notes="Saldo inicial",
                created_by_id=actor.id,
            )
        )
    await db.commit()
    await db.refresh(item)
    return item


async def update_item(db: AsyncSession, item: InventoryItem, data: ItemUpdate) -> InventoryItem:
    changes = data.model_dump(exclude_unset=True)
    if "sku" in changes and changes["sku"]:
        changes["sku"] = changes["sku"].strip().upper()
    for field, value in changes.items():
        if value is None and field not in ("location", "notes"):
            continue
        setattr(item, field, value)
    await _commit_unique(db)
    await db.refresh(item)
    return item


async def _equipment_ticket(db: AsyncSession, ticket_id: int) -> Ticket:
    ticket = await db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Chamado não encontrado")
    if ticket.category != Category.equipment_request:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            'Só chamados de "Pedido de equipamento" podem ser vinculados ao estoque',
        )
    return ticket


async def add_movement(
    db: AsyncSession, item_id: int, data: MovementIn, actor: User
) -> InventoryMovement:
    item = await get_item(db, item_id, lock=True)
    if not item.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Item desativado")
    if data.kind == MovementKind.entry:
        delta = data.quantity
    elif data.kind == MovementKind.exit:
        delta = -data.quantity
        if item.quantity + delta < 0:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Saldo insuficiente: há {item.quantity} {item.unit} de {item.name}",
            )
    else:
        delta = data.quantity - item.quantity
        if delta == 0:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "O saldo já é este")

    ticket = await _equipment_ticket(db, data.ticket_id) if data.ticket_id else None
    recipient = None
    if data.recipient_id:
        recipient = await db.get(User, data.recipient_id)  # RLS: só usuários da empresa
        if recipient is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Destinatário não encontrado")
    elif ticket:
        recipient = ticket.requester

    item.quantity += delta
    movement = InventoryMovement(
        item_id=item.id,
        kind=data.kind,
        delta=delta,
        balance_after=item.quantity,
        notes=(data.notes or "").strip() or None,
        ticket_id=ticket.id if ticket else None,
        recipient_id=recipient.id if recipient else None,
        created_by_id=actor.id,
    )
    db.add(movement)
    if ticket:
        to = f" para {recipient.name}" if recipient else ""
        db.add(
            TicketMessage(
                ticket_id=ticket.id,
                author_id=actor.id,
                internal=True,
                body=f"Saída de estoque: {data.quantity} {item.unit} de {item.name} "
                f"({item.sku}){to}.",
            )
        )
    await db.commit()
    return await get_movement(db, movement.id)


async def get_movement(db: AsyncSession, movement_id: int) -> InventoryMovement:
    return await db.scalar(
        select(InventoryMovement)
        .where(InventoryMovement.id == movement_id)
        .execution_options(populate_existing=True)
    )


async def list_movements(
    db: AsyncSession,
    *,
    item_id: int | None = None,
    ticket_id: int | None = None,
    limit: int = 100,
) -> list[InventoryMovement]:
    stmt = select(InventoryMovement).order_by(InventoryMovement.id.desc()).limit(limit)
    if item_id:
        stmt = stmt.where(InventoryMovement.item_id == item_id)
    if ticket_id:
        stmt = stmt.where(InventoryMovement.ticket_id == ticket_id)
    return list((await db.scalars(stmt)).unique().all())


async def ticket_refs(db: AsyncSession, movements: list[InventoryMovement]) -> dict[int, Ticket]:
    ids = {m.ticket_id for m in movements if m.ticket_id}
    if not ids:
        return {}
    rows = await db.scalars(select(Ticket).where(Ticket.id.in_(ids)))
    return {t.id: t for t in rows.unique()}


async def summary(db: AsyncSession) -> dict:
    active = InventoryItem.is_active.is_(True)
    row = (
        await db.execute(
            select(
                func.count(),
                func.coalesce(func.sum(InventoryItem.quantity), 0),
                func.count().filter(InventoryItem.quantity <= InventoryItem.min_quantity),
            ).where(active)
        )
    ).one()
    exits = await db.scalar(
        select(func.coalesce(func.sum(-InventoryMovement.delta), 0)).where(
            InventoryMovement.kind == MovementKind.exit,
            InventoryMovement.created_at >= utcnow() - timedelta(days=30),
        )
    )
    return {"items": row[0], "units": int(row[1]), "low_stock": row[2], "exits_30d": int(exits)}
