from fastapi import APIRouter, status

from app.core.security import CurrentUser
from app.core.tenancy import TenantDB
from app.modules.dashboards import service
from app.modules.dashboards.schemas import DashboardIn, DashboardOut, DashboardUpdate

router = APIRouter(prefix="/api/dashboards", tags=["dashboards"])


@router.get("", response_model=list[DashboardOut])
async def list_dashboards(db: TenantDB, user: CurrentUser):
    return await service.list_for(db, user)


@router.post("", response_model=DashboardOut, status_code=status.HTTP_201_CREATED)
async def create_dashboard(data: DashboardIn, db: TenantDB, user: CurrentUser):
    return await service.create(db, data, user)


@router.patch("/{dashboard_id}", response_model=DashboardOut)
async def update_dashboard(
    dashboard_id: int, data: DashboardUpdate, db: TenantDB, user: CurrentUser
):
    return await service.update(db, dashboard_id, data, user)


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard(dashboard_id: int, db: TenantDB, user: CurrentUser):
    await service.delete(db, dashboard_id, user)
