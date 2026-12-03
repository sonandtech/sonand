"""Regras de negócio do módulo Tickets."""

import os
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import DateTime, Interval, and_, case, func, literal, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.storage import Storage
from app.modules.departments import service as departments
from app.modules.departments.models import Department
from app.modules.departments.service import scope_for
from app.modules.tickets import sla
from app.modules.tickets.models import (
    Category,
    EventType,
    Priority,
    SlaPolicy,
    SlaSettings,
    Source,
    Status,
    Ticket,
    TicketAttachment,
    TicketCounter,
    TicketEvent,
    TicketMessage,
)
from app.modules.tickets.schemas import (
    DashboardCounts,
    DayCount,
    SlaConfig,
    TicketFilters,
    TicketStats,
)
from app.modules.users.models import User

LOCAL_TZ = ZoneInfo("America/Sao_Paulo")
STATUS_ORDER = list(Status)

# Fluxo: Aberto → Em andamento → Aguardando usuário → Resolvido → Fechado.
# A TI pode pular etapas para frente; "Resolvido → Aberto" é a reabertura.
TRANSITIONS: dict[Status, set[Status]] = {
    Status.open: {Status.in_progress, Status.waiting_user, Status.resolved, Status.closed},
    Status.in_progress: {Status.waiting_user, Status.resolved, Status.closed},
    Status.waiting_user: {Status.in_progress, Status.resolved, Status.closed},
    Status.resolved: {Status.closed, Status.open},
    Status.closed: set(),
}

# Tipo detectado pelo conteúdo (magic bytes), não pelo que o cliente declara.
_SIGNATURES: list[tuple[bytes, int, str]] = [
    (b"\x89PNG\r\n\x1a\n", 0, "image/png"),
    (b"\xff\xd8\xff", 0, "image/jpeg"),
    (b"GIF87a", 0, "image/gif"),
    (b"GIF89a", 0, "image/gif"),
    (b"WEBP", 8, "image/webp"),
    (b"%PDF-", 0, "application/pdf"),
]


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail)


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Chamado não encontrado")


# ---------------------------------------------------------------- anexos


@dataclass
class PendingFile:
    filename: str
    content_type: str
    data: bytes


def _detect_type(data: bytes) -> str | None:
    for sig, offset, ctype in _SIGNATURES:
        if data[offset : offset + len(sig)] == sig:
            if ctype == "image/webp" and not data.startswith(b"RIFF"):
                continue
            return ctype
    return None


def _clean_filename(name: str | None) -> str:
    name = os.path.basename((name or "").replace("\\", "/")).strip()
    name = re.sub(r"[\x00-\x1f]", "", name)
    return (name or "arquivo")[:255]


async def read_uploads(files: list[UploadFile] | None) -> list[PendingFile]:
    """Valida tamanho e tipo de todos os arquivos antes de gravar qualquer coisa."""
    limit = get_settings().max_upload_bytes
    result: list[PendingFile] = []
    for f in files or []:
        if not f.filename:
            continue
        data = await f.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"'{f.filename}' excede o limite de {get_settings().max_upload_mb} MB",
            )
        if not data:
            raise _bad_request(f"'{f.filename}' está vazio")
        ctype = _detect_type(data)
        if ctype is None:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                f"'{f.filename}': apenas imagens (PNG, JPG, GIF, WEBP) e PDF são aceitos",
            )
        result.append(PendingFile(_clean_filename(f.filename), ctype, data))
    return result


async def _store_files(
    db: AsyncSession,
    storage: Storage,
    files: list[PendingFile],
    *,
    ticket: Ticket,
    user: User,
    message: TicketMessage | None = None,
) -> list[str]:
    keys: list[str] = []
    for pf in files:
        key = await storage.save(pf.data, prefix=f"t{ticket.tenant_id}/tickets/{ticket.id}")
        keys.append(key)
        db.add(
            TicketAttachment(
                ticket_id=ticket.id,
                message_id=message.id if message else None,
                uploaded_by_id=user.id,
                filename=pf.filename,
                content_type=pf.content_type,
                size=len(pf.data),
                storage_key=key,
                internal=bool(message and message.internal),
            )
        )
    return keys


async def _cleanup(storage: Storage, keys: list[str]) -> None:
    for key in keys:
        await storage.delete(key)


# ---------------------------------------------------------------- SLA (configuração)


async def get_calendar(db: AsyncSession) -> sla.Calendar:
    st = await db.scalar(select(SlaSettings))  # RLS: a linha da empresa
    if st is None:
        return sla.Calendar()
    return sla.Calendar(
        start=st.business_start,
        end=st.business_end,
        workdays=frozenset(st.workdays),
        holidays=frozenset(date.fromisoformat(d) for d in st.holidays),
        always_on=st.always_on,
    )


async def get_policy(db: AsyncSession, priority: Priority) -> SlaPolicy | None:
    return await db.scalar(select(SlaPolicy).where(SlaPolicy.priority == priority))


async def get_sla_config(db: AsyncSession) -> SlaConfig:
    policies = (await db.scalars(select(SlaPolicy))).all()
    st = await db.scalar(select(SlaSettings))  # RLS: a linha da empresa
    order = list(Priority)
    return SlaConfig.model_validate(
        {
            "policies": sorted(policies, key=lambda p: order.index(p.priority)),
            "business_start": st.business_start if st else time(8),
            "business_end": st.business_end if st else time(18),
            "workdays": st.workdays if st else [0, 1, 2, 3, 4],
            "holidays": st.holidays if st else [],
            "always_on": st.always_on if st else False,
        }
    )


async def update_sla_config(db: AsyncSession, cfg: SlaConfig) -> SlaConfig:
    """Vale para chamados novos e mudanças de prioridade; prazos já calculados não mudam."""
    for pol in cfg.policies:
        row = await get_policy(db, pol.priority)
        if row is None:
            row = SlaPolicy(priority=pol.priority)
            db.add(row)
        row.first_response_minutes = pol.first_response_minutes
        row.resolution_minutes = pol.resolution_minutes
    st = await db.scalar(select(SlaSettings))  # RLS: a linha da empresa
    if st is None:
        st = SlaSettings()
        db.add(st)
    st.business_start = cfg.business_start
    st.business_end = cfg.business_end
    st.workdays = sorted(set(cfg.workdays))
    st.holidays = sorted({d.isoformat() for d in cfg.holidays})
    st.always_on = cfg.always_on
    await db.commit()
    return await get_sla_config(db)


DEFAULT_POLICIES = {
    Priority.high: (60, 480),
    Priority.medium: (240, 1440),
    Priority.low: (480, 2400),
}


async def provision_tenant(db: AsyncSession) -> None:
    """Dados iniciais do módulo para uma empresa nova (sessão já no contexto dela)."""
    db.add(TicketCounter(last_number=0))
    for prio, (fr, res) in DEFAULT_POLICIES.items():
        db.add(SlaPolicy(priority=prio, first_response_minutes=fr, resolution_minutes=res))
    db.add(
        SlaSettings(
            business_start=time(8),
            business_end=time(18),
            workdays=[0, 1, 2, 3, 4],
            holidays=[],
            always_on=False,
        )
    )
    await departments.ensure_default(db)
    await db.flush()


def _sla_due_expr():
    """Próximo prazo pendente (primeira resposta ou resolução), em SQL."""
    return case(
        (
            Ticket.first_response_at.is_(None),
            func.least(Ticket.first_response_due_at, Ticket.resolution_due_at),
        ),
        else_=Ticket.resolution_due_at,
    )


def _sla_running():
    # waiting_user/resolved estão pausados; closed encerrado
    return and_(Ticket.status.in_(sla.ACTIVE_STATUSES), Ticket.resolution_due_at.is_not(None))


def sla_breached_clause(now: datetime):
    return and_(_sla_running(), _sla_due_expr() < now)


def _soon_window(target_col):
    """Janela SQL de "vence em breve": menor entre 2h e 25% da meta."""
    cap = int(sla.DUE_SOON.total_seconds() // 60)
    minutes = func.least(cap, func.coalesce(target_col, cap) * sla.DUE_SOON_FRACTION)
    return minutes * literal(timedelta(minutes=1), Interval())


def sla_due_soon_clause(now: datetime):
    now_ = literal(now, DateTime(timezone=True))
    fr_soon = and_(
        Ticket.first_response_at.is_(None),
        Ticket.first_response_due_at <= now_ + _soon_window(Ticket.sla_first_response_target),
    )
    res_soon = Ticket.resolution_due_at <= now_ + _soon_window(Ticket.sla_resolution_target)
    return and_(_sla_running(), _sla_due_expr() >= now, or_(fr_soon, res_soon))


# ---------------------------------------------------------------- consultas


async def get_ticket_for_user(db: AsyncSession, ticket_id: int, user: User) -> Ticket:
    """Chamado que a pessoa pode ver: dos setores dela (equipe) ou aberto por ela."""
    ticket = await db.get(Ticket, ticket_id)
    if ticket is None or not (await scope_for(db, user)).sees(ticket):
        raise _not_found()
    return ticket


_NUMBER_RE = re.compile(r"^(?:son-?)?0*(\d{1,9})$", re.IGNORECASE)


def _day_start(d: date) -> datetime:
    """Meia-noite do dia no horário de Brasília (filtros por data de abertura)."""
    return datetime.combine(d, time.min, LOCAL_TZ)


async def list_tickets(db: AsyncSession, user: User, f: TicketFilters) -> tuple[list[Ticket], int]:
    stmt = (await scope_for(db, user)).where(select(Ticket))
    if f.department:
        stmt = stmt.where(Ticket.department_id.in_(f.department))
    if f.status:
        stmt = stmt.where(Ticket.status.in_(f.status))
    if f.category:
        stmt = stmt.where(Ticket.category.in_(f.category))
    if f.priority:
        stmt = stmt.where(Ticket.priority.in_(f.priority))
    if f.assignee == "none":
        stmt = stmt.where(Ticket.assignee_id.is_(None))
    elif f.assignee == "me":
        stmt = stmt.where(Ticket.assignee_id == user.id)
    elif f.assignee:
        if not f.assignee.isdigit():
            raise _bad_request("Filtro de responsável inválido")
        stmt = stmt.where(Ticket.assignee_id == int(f.assignee))
    if f.q and (q := f.q.strip()):
        pattern = f"%{q.replace('\\', '\\\\').replace('%', r'\%').replace('_', r'\_')}%"
        conds = [Ticket.title.ilike(pattern), Ticket.description.ilike(pattern)]
        if m := _NUMBER_RE.match(q):
            conds.append(Ticket.number == int(m.group(1)))
        stmt = stmt.where(or_(*conds))
    if f.created_from:
        stmt = stmt.where(Ticket.created_at >= _day_start(f.created_from))
    if f.created_to:
        stmt = stmt.where(Ticket.created_at < _day_start(f.created_to + timedelta(days=1)))
    now = utcnow()
    if f.sla == "breached":
        stmt = stmt.where(sla_breached_clause(now))
    elif f.sla == "due_soon":
        stmt = stmt.where(sla_due_soon_clause(now))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    if f.order == "sla":
        # chamados com SLA correndo primeiro, pelo prazo mais próximo
        running = case((_sla_running(), 0), else_=1)
        order = (running, _sla_due_expr().asc().nulls_last(), Ticket.id)
    else:
        order = (Ticket.updated_at.desc(), Ticket.id.desc())
    stmt = stmt.order_by(*order).offset((f.page - 1) * f.page_size).limit(f.page_size)
    items = list((await db.scalars(stmt)).unique().all())
    return items, total


async def stats(db: AsyncSession, user: User, days: int) -> TicketStats:
    today = datetime.now(LOCAL_TZ).date()
    first = today - timedelta(days=days - 1)
    since = _day_start(first)

    def local_day(col):
        return func.date(func.timezone(LOCAL_TZ.key, col))

    scope = await scope_for(db, user)

    async def grouped(col, *where) -> dict:
        stmt = scope.where(select(col, func.count())).where(*where).group_by(col)
        return {k: n for k, n in (await db.execute(stmt)).all()}

    opened_by_day = await grouped(local_day(Ticket.created_at), Ticket.created_at >= since)
    resolved_by_day = await grouped(local_day(Ticket.resolved_at), Ticket.resolved_at >= since)
    by_category = await grouped(Ticket.category, Ticket.created_at >= since)
    by_priority = await grouped(Ticket.priority, Ticket.created_at >= since)
    trend = [
        DayCount(day=d, opened=opened_by_day.get(d, 0), resolved=resolved_by_day.get(d, 0))
        for d in (first + timedelta(days=i) for i in range(days))
    ]
    return TicketStats(
        days=days,
        opened=sum(opened_by_day.values()),
        resolved=sum(resolved_by_day.values()),
        by_category={c.value: by_category.get(c, 0) for c in Category},
        by_priority={p.value: by_priority.get(p, 0) for p in Priority},
        trend=trend,
    )


async def dashboard(db: AsyncSession, user: User) -> DashboardCounts:
    """Contadores dos chamados que a pessoa enxerga (setores dela)."""
    scope = await scope_for(db, user)

    async def count(*where) -> int:
        return await db.scalar(scope.where(select(func.count(Ticket.id))).where(*where)) or 0

    rows = await db.execute(
        scope.where(select(Ticket.status, func.count())).group_by(Ticket.status)
    )
    counts = {s: n for s, n in rows.all()}
    today_start = datetime.combine(datetime.now(LOCAL_TZ).date(), time.min, LOCAL_TZ)
    now = utcnow()
    return DashboardCounts(
        open=counts.get(Status.open, 0),
        in_progress=counts.get(Status.in_progress, 0),
        waiting_user=counts.get(Status.waiting_user, 0),
        resolved_today=await count(Ticket.resolved_at >= today_start),
        sla_breached=await count(sla_breached_clause(now)),
        sla_due_soon=await count(sla_due_soon_clause(now)),
    )


async def load_detail(db: AsyncSession, ticket: Ticket, user: User) -> dict:
    manage = (await scope_for(db, user)).handles(ticket)
    msg_stmt = (
        select(TicketMessage)
        .where(TicketMessage.ticket_id == ticket.id)
        .order_by(TicketMessage.created_at, TicketMessage.id)
    )
    att_stmt = (
        select(TicketAttachment)
        .where(TicketAttachment.ticket_id == ticket.id)
        .order_by(TicketAttachment.id)
    )
    if not manage:
        msg_stmt = msg_stmt.where(TicketMessage.internal.is_(False))
        att_stmt = att_stmt.where(TicketAttachment.internal.is_(False))
    messages = (await db.scalars(msg_stmt)).unique().all()
    attachments = (await db.scalars(att_stmt)).all()
    events = (
        (
            await db.scalars(
                select(TicketEvent)
                .where(TicketEvent.ticket_id == ticket.id)
                .order_by(TicketEvent.created_at, TicketEvent.id)
            )
        )
        .unique()
        .all()
    )

    by_message: dict[int, list[TicketAttachment]] = {}
    for a in attachments:
        if a.message_id is not None:
            by_message.setdefault(a.message_id, []).append(a)

    return {
        **{
            c: getattr(ticket, c)
            for c in (
                "id",
                "number",
                "code",
                "title",
                "description",
                "category",
                "priority",
                "status",
                "requester",
                "assignee",
                "department",
                "source",
                "created_at",
                "updated_at",
                "resolved_at",
                "closed_at",
                "sla",
                "first_response_due_at",
                "resolution_due_at",
                "first_response_at",
                "sla_paused_at",
            )
        },
        "attachments": [a for a in attachments if a.message_id is None],
        "messages": [
            {
                "id": m.id,
                "author": m.author,
                "body": m.body,
                "internal": m.internal,
                "created_at": m.created_at,
                "attachments": by_message.get(m.id, []),
            }
            for m in messages
        ],
        "events": events,
        "allowed_transitions": (
            [s for s in STATUS_ORDER if s in TRANSITIONS[ticket.status]] if manage else []
        ),
        "can_reopen": can_reopen(ticket, user, manage),
        "can_manage": manage,
        "assignable": await departments.handlers(db, ticket.department_id) if manage else [],
    }


async def get_attachment(
    db: AsyncSession, ticket: Ticket, attachment_id: int, user: User
) -> TicketAttachment:
    att = await db.get(TicketAttachment, attachment_id)
    internal_denied = (
        att is not None and att.internal and not (await scope_for(db, user)).handles(ticket)
    )
    if att is None or att.ticket_id != ticket.id or internal_denied:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Anexo não encontrado")
    return att


# ---------------------------------------------------------------- comandos


def _event(ticket: Ticket, actor: User, type_: EventType, old: object, new: object) -> TicketEvent:
    return TicketEvent(
        ticket_id=ticket.id,
        actor_id=actor.id,
        type=type_,
        from_value=None if old is None else str(old),
        to_value=None if new is None else str(new),
    )


def _apply_status(
    db: AsyncSession, ticket: Ticket, new: Status, actor: User, cal: sla.Calendar
) -> None:
    old = ticket.status
    if new == old:
        return
    if new not in TRANSITIONS[old]:
        raise _bad_request(f"Transição de status inválida: {old} → {new}")
    now = utcnow()
    sla.on_status_change(ticket, old, new, actor_id=actor.id, now=now, cal=cal)
    ticket.status = new
    if new == Status.resolved:
        ticket.resolved_at = now
    elif new == Status.closed:
        ticket.closed_at = now
        ticket.resolved_at = ticket.resolved_at or now
    elif old == Status.resolved:  # reabertura
        ticket.resolved_at = None
    db.add(_event(ticket, actor, EventType.status_changed, old, new))


async def _next_number(db: AsyncSession) -> int:
    """Próximo número da empresa (UPDATE atômico: seguro com chamados simultâneos)."""
    number = await db.scalar(
        update(TicketCounter)
        .values(last_number=TicketCounter.last_number + 1)
        .returning(TicketCounter.last_number)
    )
    if number is None:  # empresa sem contador (não deveria acontecer: criado com a empresa)
        db.add(TicketCounter(last_number=1))
        await db.flush()
        number = 1
    return number


async def requester_by_email(db: AsyncSession, email: str) -> User:
    """Usuário ativo da empresa com esse e-mail (integrações abrindo em nome de alguém)."""
    user = await db.scalar(
        select(User).where(func.lower(User.email) == email.strip().lower(), User.is_active)
    )
    if user is None:
        raise _bad_request("requester_email não é de um usuário ativo da empresa")
    return user


async def create_ticket(
    db: AsyncSession,
    storage: Storage,
    user: User,
    *,
    title: str,
    description: str,
    category: Category,
    priority: Priority,
    files: list[PendingFile],
    department_id: int | None = None,
    source: Source = Source.web,
) -> Ticket:
    title, description = title.strip(), description.strip()
    if not title or not description:
        raise _bad_request("Título e descrição são obrigatórios")
    department = await departments.resolve_for_new_ticket(db, department_id)
    now = utcnow()
    ticket = Ticket(
        number=await _next_number(db),
        title=title[:200],
        description=description,
        category=category,
        priority=priority,
        status=Status.open,
        requester_id=user.id,
        department_id=department.id,
        source=source,
        created_at=now,
        updated_at=now,
    )
    if policy := await get_policy(db, priority):
        sla.init_ticket(
            ticket,
            first_response=policy.first_response_minutes,
            resolution=policy.resolution_minutes,
            cal=await get_calendar(db),
        )
    db.add(ticket)
    await db.flush()
    db.add(_event(ticket, user, EventType.created, None, Status.open))
    keys: list[str] = []
    try:
        keys = await _store_files(db, storage, files, ticket=ticket, user=user)
        await db.commit()
    except Exception:
        await db.rollback()
        await _cleanup(storage, keys)
        raise
    await db.refresh(ticket)
    return ticket


def _set_assignee(db: AsyncSession, ticket: Ticket, actor: User, new: User | None) -> None:
    old_name = ticket.assignee.name if ticket.assignee else None
    ticket.assignee_id = new.id if new else None
    ticket.assignee = new
    db.add(_event(ticket, actor, EventType.assignee_changed, old_name, new.name if new else None))


async def _transfer(db: AsyncSession, ticket: Ticket, actor: User, department_id: int) -> None:
    """Manda o chamado para outro setor; sai o responsável que não atende o setor novo."""
    target = await db.get(Department, department_id)
    if target is None or not target.is_active:
        raise _bad_request("Setor inválido")
    db.add(_event(ticket, actor, EventType.department_changed, ticket.department.name, target.name))
    ticket.department_id = target.id
    ticket.department = target
    if ticket.assignee_id is not None:
        allowed = {u.id for u in await departments.handlers(db, target.id)}
        if ticket.assignee_id not in allowed:
            _set_assignee(db, ticket, actor, None)


async def update_ticket(db: AsyncSession, ticket: Ticket, actor: User, changes: dict) -> Ticket:
    """Aplica alterações da equipe do setor. `changes` contém só os campos enviados."""
    if not (await scope_for(db, actor)).handles(ticket):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chamado de outro setor")
    cal = await get_calendar(db)
    if (d := changes.get("department_id")) and d != ticket.department_id:
        await _transfer(db, ticket, actor, d)
    if "assignee_id" in changes and changes["assignee_id"] != ticket.assignee_id:
        new_id = changes["assignee_id"]
        new_assignee = None
        if new_id is not None:
            allowed = {u.id: u for u in await departments.handlers(db, ticket.department_id)}
            new_assignee = allowed.get(new_id)
            if new_assignee is None:
                raise _bad_request("Responsável deve ser alguém da equipe que atende este setor")
        _set_assignee(db, ticket, actor, new_assignee)
    if (p := changes.get("priority")) and p != ticket.priority:
        db.add(_event(ticket, actor, EventType.priority_changed, ticket.priority, p))
        ticket.priority = p
        if policy := await get_policy(db, p):
            sla.change_targets(
                ticket,
                first_response=policy.first_response_minutes,
                resolution=policy.resolution_minutes,
                cal=cal,
            )
    if (c := changes.get("category")) and c != ticket.category:
        db.add(_event(ticket, actor, EventType.category_changed, ticket.category, c))
        ticket.category = c
    if s := changes.get("status"):
        _apply_status(db, ticket, s, actor, cal)

    ticket.updated_at = utcnow()
    await db.commit()
    await db.refresh(ticket)
    return ticket


def can_reopen(ticket: Ticket, user: User, manage: bool) -> bool:
    return ticket.status == Status.resolved and (manage or ticket.requester_id == user.id)


async def reopen_ticket(db: AsyncSession, ticket: Ticket, actor: User) -> Ticket:
    manage = (await scope_for(db, actor)).handles(ticket)
    if not can_reopen(ticket, actor, manage):
        raise _bad_request("Só é possível reabrir chamados resolvidos")
    _apply_status(db, ticket, Status.open, actor, await get_calendar(db))
    ticket.updated_at = utcnow()
    await db.commit()
    await db.refresh(ticket)
    return ticket


async def add_message(
    db: AsyncSession,
    storage: Storage,
    ticket: Ticket,
    author: User,
    *,
    body: str,
    internal: bool,
    files: list[PendingFile],
) -> TicketMessage:
    body = body.strip()
    if not body and not files:
        raise _bad_request("A mensagem não pode estar vazia")
    manage = (await scope_for(db, author)).handles(ticket)
    if internal and not manage:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sem permissão para nota interna")
    if ticket.status == Status.closed:
        raise _bad_request("Chamado fechado não aceita novas mensagens")

    message = TicketMessage(ticket_id=ticket.id, author_id=author.id, body=body, internal=internal)
    db.add(message)
    await db.flush()

    cal = await get_calendar(db)
    now = utcnow()
    # Resposta do solicitante a um chamado "Aguardando usuário" o devolve para a TI.
    if not internal and author.id == ticket.requester_id and ticket.status == Status.waiting_user:
        _apply_status(db, ticket, Status.in_progress, author, cal)
    # Primeira resposta pública da TI ao solicitante (nota interna não conta)
    if (
        not internal
        and manage
        and author.id != ticket.requester_id
        and ticket.resolution_due_at is not None
    ):
        sla.register_first_response(ticket, by_id=author.id, now=now, cal=cal)

    ticket.updated_at = now
    keys: list[str] = []
    try:
        keys = await _store_files(db, storage, files, ticket=ticket, user=author, message=message)
        await db.commit()
    except Exception:
        await db.rollback()
        await _cleanup(storage, keys)
        raise
    await db.refresh(message)
    return message
