from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.core.security import AdminUser
from app.core.storage import Storage, get_storage
from app.core.tenancy import CurrentTenant, TenantDB
from app.modules.contas import access, service
from app.modules.contas.access import PayablesUser
from app.modules.contas.models import BillStatus
from app.modules.contas.schemas import (
    BillIn,
    BillOut,
    BillUpdate,
    PayablesAccess,
    PayablesSummary,
    SettingsIn,
    SettingsOut,
    SyncResult,
)
from app.modules.tickets.service import read_uploads

# Contas a Pagar: só admin e quem o admin liberou (pessoa ou setor); a caixa e o acesso,
# só o admin configura.
router = APIRouter(prefix="/api/payables", tags=["contas"])
Store = Annotated[Storage, Depends(get_storage)]


@router.get("/summary", response_model=PayablesSummary)
async def summary(db: TenantDB, _: PayablesUser):
    return await service.summary(db)


@router.get("/bills", response_model=list[BillOut])
async def list_bills(
    db: TenantDB,
    _: PayablesUser,
    status: Annotated[list[BillStatus] | None, Query()] = None,
    overdue: bool = False,
    due_from: date | None = None,
    due_to: date | None = None,
    q: str | None = None,
):
    bills = await service.list_bills(
        db, status_=status, overdue=overdue, due_from=due_from, due_to=due_to, q=q
    )
    return [service.to_out(b) for b in bills]


@router.post("/bills", response_model=BillOut, status_code=201)
async def create_bill(data: BillIn, db: TenantDB, user: PayablesUser):
    return service.to_out(await service.create_manual(db, data, user))


@router.post("/bills/import", response_model=BillOut, status_code=201)
async def import_bill(
    db: TenantDB, storage: Store, user: PayablesUser, file: Annotated[UploadFile, File()]
):
    files = await read_uploads([file])
    if not files:
        raise HTTPException(400, "Envie um arquivo")
    f = files[0]
    bill = await service.import_upload(db, storage, filename=f.filename, data=f.data, actor=user)
    return service.to_out(bill)


@router.get("/bills/{bill_id}", response_model=BillOut)
async def get_bill(bill_id: int, db: TenantDB, _: PayablesUser):
    return service.to_out(await service.get_bill(db, bill_id))


@router.patch("/bills/{bill_id}", response_model=BillOut)
async def update_bill(bill_id: int, data: BillUpdate, db: TenantDB, user: PayablesUser):
    bill = await service.get_bill(db, bill_id)
    return service.to_out(await service.update_bill(db, bill, data, user))


@router.get("/bills/{bill_id}/file")
async def download_file(bill_id: int, db: TenantDB, storage: Store, _: PayablesUser):
    bill = await service.get_bill(db, bill_id)
    if not bill.file_key:
        raise HTTPException(404, "Conta sem arquivo")
    name = quote(bill.file_name or "conta.pdf")
    return StreamingResponse(
        storage.open(bill.file_key),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{name}",
            "Content-Length": str(bill.file_size or 0),
            "X-Content-Type-Options": "nosniff",
        },
    )


def _settings_out(row, tenant) -> SettingsOut:
    out = SettingsOut.model_validate(row)
    out.integration = get_settings().payables_integration
    out.microsoft_linked = bool(tenant.entra_tenant_id)
    return out


@router.get("/settings", response_model=SettingsOut)
async def get_settings_(db: TenantDB, tenant: CurrentTenant, _: PayablesUser):
    row = await service.get_settings_row(db)
    await db.commit()
    return _settings_out(row, tenant)


@router.put("/settings", response_model=SettingsOut)
async def put_settings(data: SettingsIn, db: TenantDB, tenant: CurrentTenant, _: AdminUser):
    return _settings_out(await service.update_settings(db, data), tenant)


@router.post("/sync", response_model=SyncResult)
async def sync(db: TenantDB, storage: Store, _: PayablesUser):
    return await service.sync(db, storage)


@router.get("/access", response_model=PayablesAccess)
async def get_access(db: TenantDB, _: AdminUser):
    return await access.get_access(db)


@router.put("/access", response_model=PayablesAccess)
async def put_access(data: PayablesAccess, db: TenantDB, _: AdminUser):
    return await access.set_access(db, data)
