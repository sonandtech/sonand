from fastapi import APIRouter, status

from app.core.security import AdminUser, CurrentUser
from app.core.tenancy import TenantDB
from app.modules.departments import service
from app.modules.departments.schemas import (
    DepartmentAdminOut,
    DepartmentIn,
    DepartmentOut,
    DepartmentUpdate,
)

router = APIRouter(prefix="/api/departments", tags=["departments"])


@router.get("", response_model=list[DepartmentOut])
async def list_departments(db: TenantDB, _: CurrentUser):
    """Setores ativos, para escolher o destino de um chamado."""
    return await service.list_active(db)


@router.get("/admin", response_model=list[DepartmentAdminOut])
async def list_admin(db: TenantDB, _: AdminUser):
    return await service.list_admin(db)


@router.post("", response_model=DepartmentAdminOut, status_code=status.HTTP_201_CREATED)
async def create_department(data: DepartmentIn, db: TenantDB, _: AdminUser):
    d = await service.create(db, data)
    return next(x for x in await service.list_admin(db) if x.id == d.id)


@router.patch("/{department_id}", response_model=DepartmentAdminOut)
async def update_department(department_id: int, data: DepartmentUpdate, db: TenantDB, _: AdminUser):
    d = await service.update(db, department_id, data)
    return next(x for x in await service.list_admin(db) if x.id == d.id)
