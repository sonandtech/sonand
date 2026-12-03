from typing import Annotated

from fastapi import APIRouter, Query

from app.core.security import AdminUser, CurrentUser, StaffUser
from app.core.tenancy import TenantDB
from app.modules.acessos import service
from app.modules.acessos.models import AccessGrant, GrantStatus
from app.modules.acessos.schemas import (
    AccessSummary,
    GrantIn,
    GrantOut,
    ResourceCreate,
    ResourceOut,
    ResourceUpdate,
    RevokeIn,
    TicketRef,
)

# Gestão é da TI (ti/admin); cadastro de recursos e credenciais de equipamento só admin.
# Qualquer usuário vê os próprios acessos em /me.
router = APIRouter(prefix="/api/access", tags=["acessos"])


async def _grants_out(db, grants: list[AccessGrant]) -> list[GrantOut]:
    tickets = await service.ticket_refs(db, grants)
    out = []
    for g in grants:
        go = GrantOut.model_validate(g)
        if t := tickets.get(g.ticket_id):
            go.ticket = TicketRef(id=t.id, code=t.code, title=t.title)
        out.append(go)
    return out


async def _one(db, grant: AccessGrant) -> GrantOut:
    return (await _grants_out(db, [grant]))[0]


@router.get("/summary", response_model=AccessSummary)
async def summary(db: TenantDB, _: StaffUser):
    return await service.summary(db)


@router.get("/resources", response_model=list[ResourceOut])
async def list_resources(db: TenantDB, _: StaffUser, include_inactive: bool = False):
    resources, counts = await service.list_resources(db, include_inactive=include_inactive)
    out = []
    for r in resources:
        ro = ResourceOut.model_validate(r)
        ro.active_grants = counts.get(r.id, 0)
        out.append(ro)
    return out


@router.post("/resources", response_model=ResourceOut, status_code=201)
async def create_resource(data: ResourceCreate, db: TenantDB, _: AdminUser):
    return await service.create_resource(db, data)


@router.patch("/resources/{resource_id}", response_model=ResourceOut)
async def update_resource(resource_id: int, data: ResourceUpdate, db: TenantDB, _: AdminUser):
    res = await service.get_resource(db, resource_id)
    return await service.update_resource(db, res, data)


@router.get("/grants", response_model=list[GrantOut])
async def list_grants(
    db: TenantDB,
    _: StaffUser,
    status: Annotated[list[GrantStatus] | None, Query()] = None,
    resource_id: int | None = None,
    user_id: int | None = None,
    ticket_id: int | None = None,
    attention: bool = False,
    q: str | None = None,
):
    grants = await service.list_grants(
        db,
        status_=status,
        resource_id=resource_id,
        user_id=user_id,
        ticket_id=ticket_id,
        attention=attention,
        q=q,
    )
    return await _grants_out(db, grants)


@router.post("/grants", response_model=GrantOut, status_code=201)
async def create_grant(data: GrantIn, db: TenantDB, user: StaffUser):
    return await _one(db, await service.create_grant(db, data, user))


@router.post("/grants/{grant_id}/revoke", response_model=GrantOut)
async def revoke_grant(grant_id: int, data: RevokeIn, db: TenantDB, user: StaffUser):
    grant = await service.get_grant(db, grant_id)
    return await _one(db, await service.revoke_grant(db, grant, user, data.reason))


@router.post("/grants/{grant_id}/retry", response_model=GrantOut)
async def retry_grant(grant_id: int, db: TenantDB, user: StaffUser):
    grant = await service.get_grant(db, grant_id)
    return await _one(db, await service.retry_grant(db, grant, user))


@router.get("/me", response_model=list[GrantOut])
async def my_access(db: TenantDB, user: CurrentUser):
    grants = await service.list_grants(db, user_id=user.id, status_=[GrantStatus.active])
    out = await _grants_out(db, grants)
    for g in out:  # funcionário não precisa de erros técnicos nem de quem concedeu
        g.last_error = None
    return out
