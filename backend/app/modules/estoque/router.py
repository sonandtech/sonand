from typing import Annotated

from fastapi import APIRouter, Query

from app.core.security import StaffUser
from app.core.tenancy import TenantDB
from app.modules.estoque import service
from app.modules.estoque.models import InventoryMovement, ItemCategory
from app.modules.estoque.schemas import (
    InventorySummary,
    ItemCreate,
    ItemDetail,
    ItemOut,
    ItemUpdate,
    MovementIn,
    MovementOut,
    TicketRef,
)

# Estoque é da equipe de TI (ti/admin); funcionários não acessam.
router = APIRouter(prefix="/api/inventory", tags=["estoque"])


async def _movements_out(db, movements: list[InventoryMovement]) -> list[MovementOut]:
    tickets = await service.ticket_refs(db, movements)
    out = []
    for m in movements:
        mo = MovementOut.model_validate(m)
        if t := tickets.get(m.ticket_id):
            mo.ticket = TicketRef(id=t.id, code=t.code, title=t.title)
        out.append(mo)
    return out


@router.get("/summary", response_model=InventorySummary)
async def summary(db: TenantDB, _: StaffUser):
    return await service.summary(db)


@router.get("/items", response_model=list[ItemOut])
async def list_items(
    db: TenantDB,
    _: StaffUser,
    q: str | None = None,
    category: ItemCategory | None = None,
    low_stock: bool = False,
    include_inactive: bool = False,
):
    return await service.list_items(
        db, q=q, category=category, low_stock=low_stock, include_inactive=include_inactive
    )


@router.post("/items", response_model=ItemOut, status_code=201)
async def create_item(data: ItemCreate, db: TenantDB, user: StaffUser):
    return await service.create_item(db, data, user)


@router.get("/items/{item_id}", response_model=ItemDetail)
async def get_item(item_id: int, db: TenantDB, _: StaffUser):
    item = await service.get_item(db, item_id)
    movements = await service.list_movements(db, item_id=item.id, limit=200)
    return ItemDetail(
        **ItemOut.model_validate(item).model_dump(), movements=await _movements_out(db, movements)
    )


@router.patch("/items/{item_id}", response_model=ItemOut)
async def update_item(item_id: int, data: ItemUpdate, db: TenantDB, _: StaffUser):
    return await service.update_item(db, await service.get_item(db, item_id), data)


@router.post("/items/{item_id}/movements", response_model=MovementOut, status_code=201)
async def add_movement(item_id: int, data: MovementIn, db: TenantDB, user: StaffUser):
    movement = await service.add_movement(db, item_id, data, user)
    return (await _movements_out(db, [movement]))[0]


@router.get("/movements", response_model=list[MovementOut])
async def list_movements(
    db: TenantDB,
    _: StaffUser,
    item_id: int | None = None,
    ticket_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
):
    movements = await service.list_movements(db, item_id=item_id, ticket_id=ticket_id, limit=limit)
    return await _movements_out(db, movements)
