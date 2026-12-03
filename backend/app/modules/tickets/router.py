from datetime import date
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.core.security import AdminUser, CurrentUser, StaffUser
from app.core.storage import Storage, get_storage
from app.core.tenancy import CurrentTenant, TenantDB
from app.modules.integrations import service as api_keys
from app.modules.notifications.service import TicketNotifier
from app.modules.tickets import inbound, metrics, service
from app.modules.tickets.models import Category, Priority, Source, Status
from app.modules.tickets.schemas import (
    DashboardCounts,
    InboundEmailOut,
    MailSettingsIn,
    MailSettingsOut,
    MailSyncResult,
    MessageOut,
    MetricsOut,
    SlaConfig,
    TicketDetail,
    TicketFilters,
    TicketPage,
    TicketStats,
    TicketSummary,
    TicketUpdate,
)

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

DB = TenantDB  # sessão já restrita à empresa do subdomínio (RLS)
Store = Annotated[Storage, Depends(get_storage)]


@router.get("", response_model=TicketPage)
async def list_tickets(
    db: DB,
    user: CurrentUser,
    status: Annotated[list[Status] | None, Query()] = None,
    category: Annotated[list[Category] | None, Query()] = None,
    priority: Annotated[list[Priority] | None, Query()] = None,
    department: Annotated[list[int] | None, Query()] = None,
    assignee: str | None = None,
    q: str | None = None,
    sla: Literal["breached", "due_soon"] | None = None,
    order: Literal["updated", "sla"] = "updated",
    created_from: date | None = None,
    created_to: date | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    filters = TicketFilters(
        status=status or [],
        category=category or [],
        priority=priority or [],
        department=department or [],
        assignee=assignee,
        q=q,
        sla=sla,
        order=order,
        created_from=created_from,
        created_to=created_to,
        page=page,
        page_size=page_size,
    )
    items, total = await service.list_tickets(db, user, filters)
    return TicketPage(
        items=[TicketSummary.model_validate(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/dashboard", response_model=DashboardCounts)
async def dashboard(db: DB, user: StaffUser):
    return await service.dashboard(db, user)


@router.get("/stats", response_model=TicketStats)
async def ticket_stats(db: DB, user: CurrentUser, days: int = 30):
    """Abertos x resolvidos por dia e distribuição; funcionário vê só os próprios."""
    if days not in (7, 30, 90):
        raise HTTPException(422, "Período deve ser 7, 30 ou 90 dias")
    return await service.stats(db, user, days)


@router.get("/sla/config", response_model=SlaConfig)
async def get_sla_config(db: DB, _: StaffUser):
    return await service.get_sla_config(db)


@router.put("/sla/config", response_model=SlaConfig)
async def update_sla_config(data: SlaConfig, db: DB, _: AdminUser):
    return await service.update_sla_config(db, data)


@router.get("/metrics", response_model=MetricsOut)
async def get_metrics(
    db: DB,
    user: StaffUser,
    date_from: date | None = None,
    date_to: date | None = None,
):
    """Métricas por operador. Admin vê toda a equipe; TI vê os próprios números e o total."""
    return await metrics.operator_metrics(db, date_from=date_from, date_to=date_to, viewer=user)


# ---------------------------------------------------------------- chamados por e-mail


def _mail_out(row, tenant) -> MailSettingsOut:
    out = MailSettingsOut.model_validate(row)
    out.integration = get_settings().ticket_mail_integration
    out.microsoft_linked = bool(tenant.entra_tenant_id)
    return out


@router.get("/email/settings", response_model=MailSettingsOut)
async def get_mail_settings(db: DB, tenant: CurrentTenant, _: AdminUser):
    row = await inbound.get_settings_row(db)
    await db.commit()
    return _mail_out(row, tenant)


@router.put("/email/settings", response_model=MailSettingsOut)
async def put_mail_settings(data: MailSettingsIn, db: DB, tenant: CurrentTenant, _: AdminUser):
    row = await inbound.update_settings(
        db,
        mailbox=str(data.mailbox) if data.mailbox else None,
        enabled=data.enabled,
        default_department_id=data.default_department_id,
    )
    return _mail_out(row, tenant)


@router.post("/email/sync", response_model=MailSyncResult)
async def sync_mail(db: DB, storage: Store, background: BackgroundTasks, _: AdminUser):
    """Lê a caixa agora (em produção ela também é lida a cada TICKET_MAIL_SYNC_MINUTES)."""
    return await inbound.sync(db, storage, background)


@router.get("/email/log", response_model=list[InboundEmailOut])
async def mail_log(db: DB, _: AdminUser):
    return await inbound.recent_log(db)


def _notifier(
    request: Request, background: BackgroundTasks, tenant: CurrentTenant, db: DB
) -> TicketNotifier:
    return TicketNotifier(db, background, request, tenant)


Notify = Annotated[TicketNotifier, Depends(_notifier)]


@router.post("", response_model=TicketDetail, status_code=201)
async def create_ticket(
    request: Request,
    db: DB,
    notify: Notify,
    storage: Store,
    user: CurrentUser,
    title: Annotated[str, Form(min_length=1, max_length=200)],
    description: Annotated[str, Form(min_length=1)],
    category: Annotated[Category, Form()],
    priority: Annotated[Priority, Form()] = Priority.medium,
    department_id: Annotated[int | None, Form()] = None,
    requester_email: Annotated[
        str | None,
        Form(
            max_length=254,
            description="Só com chave de API: abre o chamado em nome deste usuário ativo.",
        ),
    ] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
):
    """Abre um chamado (multipart/form-data, para aceitar anexos)."""
    pending = await service.read_uploads(files)
    from_api = api_keys.via_api_key(request)
    if requester_email and not from_api:
        raise HTTPException(400, "requester_email só vale para chamadas com chave de API")
    requester = await service.requester_by_email(db, requester_email) if requester_email else user
    ticket = await service.create_ticket(
        db,
        storage,
        requester,
        title=title,
        description=description,
        category=category,
        priority=priority,
        files=pending,
        department_id=department_id,
        source=Source.api if from_api else Source.web,
    )
    await notify.created(ticket)
    return await service.load_detail(db, ticket, user)


@router.get("/{ticket_id}", response_model=TicketDetail)
async def get_ticket(ticket_id: int, db: DB, user: CurrentUser):
    ticket = await service.get_ticket_for_user(db, ticket_id, user)
    return await service.load_detail(db, ticket, user)


@router.patch("/{ticket_id}", response_model=TicketDetail)
async def update_ticket(
    ticket_id: int, data: TicketUpdate, db: DB, user: StaffUser, notify: Notify
):
    ticket = await service.get_ticket_for_user(db, ticket_id, user)
    old_status, old_assignee, old_dep = ticket.status, ticket.assignee_id, ticket.department_id
    ticket = await service.update_ticket(db, ticket, user, data.model_dump(exclude_unset=True))
    await notify.updated(
        ticket,
        user,
        old_status=old_status,
        old_assignee_id=old_assignee,
        old_department_id=old_dep,
    )
    return await service.load_detail(db, ticket, user)


@router.post("/{ticket_id}/reopen", response_model=TicketDetail)
async def reopen_ticket(ticket_id: int, db: DB, user: CurrentUser, notify: Notify):
    ticket = await service.get_ticket_for_user(db, ticket_id, user)
    ticket = await service.reopen_ticket(db, ticket, user)
    await notify.reopened(ticket, user)
    return await service.load_detail(db, ticket, user)


@router.post("/{ticket_id}/messages", response_model=MessageOut, status_code=201)
async def add_message(
    ticket_id: int,
    db: DB,
    storage: Store,
    user: CurrentUser,
    notify: Notify,
    body: Annotated[str, Form()] = "",
    internal: Annotated[bool, Form()] = False,
    files: Annotated[list[UploadFile] | None, File()] = None,
):
    ticket = await service.get_ticket_for_user(db, ticket_id, user)
    pending = await service.read_uploads(files)
    message = await service.add_message(
        db, storage, ticket, user, body=body, internal=internal, files=pending
    )
    await notify.message(ticket, message, user)
    detail = await service.load_detail(db, ticket, user)
    return next(m for m in detail["messages"] if m["id"] == message.id)


@router.get("/{ticket_id}/attachments/{attachment_id}")
async def download_attachment(
    ticket_id: int, attachment_id: int, db: DB, storage: Store, user: CurrentUser
):
    ticket = await service.get_ticket_for_user(db, ticket_id, user)
    att = await service.get_attachment(db, ticket, attachment_id, user)
    disposition = (
        "inline"
        if att.content_type.startswith("image/") or att.content_type == ("application/pdf")
        else "attachment"
    )
    return StreamingResponse(
        storage.open(att.storage_key),
        media_type=att.content_type,
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(att.filename)}",
            "Content-Length": str(att.size),
            "X-Content-Type-Options": "nosniff",
        },
    )
