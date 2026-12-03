"""Chamados por e-mail.

A empresa aponta uma caixa do Microsoft 365 (Administração > Chamados por e-mail). Cada
mensagem lida vira:

- **resposta** num chamado existente, se o assunto traz o código (ex.: "[SON-0042]") de um
  chamado aberto que o remetente enxerga — é assim que funcionam as respostas aos e-mails
  que a Sonand envia (Reply-To aponta para a caixa);
- **chamado novo**, se o remetente é uma pessoa ativa da empresa. O setor é o do endereço
  para o qual o e-mail foi enviado (`departments.email`) ou o setor padrão da caixa;
- **ignorado** nos demais casos (remetente desconhecido não vira usuário: licenças são
  contadas por pessoa), sempre com o motivo registrado em `ticket_inbound_emails`.

Cada mensagem é lida uma vez só (id da mensagem único por empresa).
"""

import logging
import re
from datetime import timedelta

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import TENANT_KEY, SessionLocal, use_tenant, utcnow
from app.core.graph import IntegrationError
from app.core.mailbox import GraphMailSource, IncomingMessage
from app.core.storage import Storage
from app.modules.departments import service as departments
from app.modules.departments.models import Department
from app.modules.departments.service import scope_for
from app.modules.notifications.service import TicketNotifier
from app.modules.platform.models import Tenant, TenantStatus
from app.modules.tickets import service
from app.modules.tickets.models import (
    Category,
    InboundEmail,
    InboundOutcome,
    Priority,
    Source,
    Status,
    Ticket,
    TicketMailSettings,
)
from app.modules.users.models import Role, User

log = logging.getLogger(__name__)

MAX_BODY = 20_000
_CODE_RE = re.compile(r"\[([A-Za-z0-9]{2,10})-(\d{1,9})\]")
_PREFIX_RE = re.compile(r"^\s*((re|res|fw|fwd|enc|tr|aw|wg)\s*:\s*)+", re.IGNORECASE)
# Só frases de resposta automática; palavras soltas como "férias" são pedidos de verdade.
_AUTO_REPLY_RE = re.compile(
    r"(resposta autom[aá]tica|automatic reply|auto[- ]?reply|out of (the )?office|"
    r"fora do escrit[oó]rio|undeliverable|n[aã]o foi poss[ií]vel entregar|"
    r"delivery status notification|mail delivery (failed|subsystem))",
    re.IGNORECASE,
)
# Onde começa o histórico citado numa resposta (Outlook, Gmail, Apple Mail, em pt e en)
_QUOTE_START = [
    re.compile(r"^\s*(Em|On)\b.{0,200}\b(escreveu|wrote)\s*:?\s*$", re.IGNORECASE),
    re.compile(r"^\s*-{2,}\s*(Mensagem original|Original Message)\s*-{2,}", re.IGNORECASE),
    re.compile(r"^\s*_{10,}\s*$"),
    re.compile(r"^\s*(De|From)\s*:\s.+", re.IGNORECASE),
]


# ---------------------------------------------------------------- texto


def clean_subject(subject: str | None) -> str:
    s = _PREFIX_RE.sub("", (subject or "").strip())
    s = _CODE_RE.sub("", s)
    s = _PREFIX_RE.sub("", s).strip(" -:")
    return (s or "(sem assunto)")[:200]


def clean_body(text: str) -> str:
    """Só o que a pessoa escreveu: corta o histórico citado e espaços sobrando."""
    lines = (text or "").replace("\r\n", "\n").replace("\xa0", " ").split("\n")
    kept: list[str] = []
    for i, line in enumerate(lines):
        if line.lstrip().startswith(">"):
            continue
        # "De:" só conta como histórico depois de algo escrito (não na 1ª linha)
        if any(p.match(line) for p in _QUOTE_START) and (i > 0 and any(x.strip() for x in kept)):
            break
        kept.append(line.rstrip())
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return body[:MAX_BODY]


def ticket_code(subject: str | None, prefix: str) -> int | None:
    """Número do chamado citado no assunto, se for desta empresa."""
    for p, n in _CODE_RE.findall(subject or ""):
        if p.upper() == prefix.upper():
            return int(n)
    return None


def _attachments(msg: IncomingMessage) -> tuple[list[service.PendingFile], list[str]]:
    """Imagens e PDF até o limite; o resto é ignorado e listado no chamado."""
    limit = get_settings().max_upload_bytes
    ok, skipped = [], []
    for name, _ctype, data in msg.attachments:
        detected = service._detect_type(data) if data else None
        if detected is None or len(data) > limit:
            skipped.append(name)
            continue
        ok.append(service.PendingFile(service._clean_filename(name), detected, data))
    return ok, skipped


# ---------------------------------------------------------------- configuração


async def get_settings_row(db: AsyncSession) -> TicketMailSettings:
    row = await db.scalar(select(TicketMailSettings))
    if row is None:  # duas requisições ao mesmo tempo não criam linha duplicada
        await db.execute(
            pg_insert(TicketMailSettings)
            .values(tenant_id=db.info[TENANT_KEY], enabled=False)
            .on_conflict_do_nothing(constraint="uq_ticket_mail_settings_tenant")
        )
        row = await db.scalar(select(TicketMailSettings))
    return row


async def update_settings(
    db: AsyncSession, *, mailbox: str | None, enabled: bool, default_department_id: int | None
) -> TicketMailSettings:
    row = await get_settings_row(db)
    if default_department_id is not None:
        d = await db.get(Department, default_department_id)
        if d is None or not d.is_active:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Setor padrão inválido")
    row.mailbox = mailbox.lower() if mailbox else None
    row.enabled = enabled and bool(row.mailbox)
    row.default_department_id = default_department_id
    await db.commit()
    return row


async def recent_log(db: AsyncSession, limit: int = 50) -> list[InboundEmail]:
    stmt = select(InboundEmail).order_by(InboundEmail.id.desc()).limit(limit)
    return list((await db.scalars(stmt)).unique().all())


# ---------------------------------------------------------------- processamento


async def _department_for(db: AsyncSession, msg: IncomingMessage, row: TicketMailSettings) -> int:
    if msg.to:
        d = await db.scalar(
            select(Department.id).where(
                Department.is_active.is_(True), func.lower(Department.email).in_(msg.to)
            )
        )
        if d:
            return d
    if row.default_department_id:
        d = await db.get(Department, row.default_department_id)
        if d and d.is_active:
            return d.id
    try:
        return (await departments.resolve_for_new_ticket(db, None)).id
    except HTTPException:
        # vários setores e nenhum padrão: o primeiro ativo (o admin pode transferir depois)
        return await db.scalar(
            select(Department.id).where(Department.is_active.is_(True)).order_by(Department.id)
        )


def _skip(row: TicketMailSettings, msg: IncomingMessage) -> str | None:
    sender = (msg.from_email or "").lower()
    if not sender:
        return "E-mail sem remetente"
    own = {(row.mailbox or "").lower(), _address(get_settings().mail_from)}
    if sender in own:
        return "Enviado pela própria Sonand"
    if _AUTO_REPLY_RE.search(msg.subject or ""):
        return "Resposta automática"
    return None


def _address(header: str) -> str:
    m = re.search(r"<([^>]+)>", header)
    return (m.group(1) if m else header).strip().lower()


async def process(
    db: AsyncSession,
    storage: Storage,
    notify: TicketNotifier,
    tenant: Tenant,
    row: TicketMailSettings,
    msg: IncomingMessage,
) -> InboundOutcome | None:
    """Trata uma mensagem. Devolve o resultado, ou None se ela já tinha sido lida."""
    seen = await db.scalar(select(InboundEmail.id).where(InboundEmail.message_id == msg.id[:500]))
    if seen:
        return None

    entry = InboundEmail(
        message_id=msg.id[:500],
        received_at=msg.received_at,
        from_email=(msg.from_email or "")[:254] or None,
        subject=(msg.subject or "")[:300] or None,
        outcome=InboundOutcome.ignored,
    )

    async def done(outcome: InboundOutcome, detail: str | None, ticket: Ticket | None = None):
        entry.outcome, entry.detail = outcome, (detail or None) and detail[:300]
        entry.ticket_id = ticket.id if ticket else None
        db.add(entry)
        await db.commit()
        return outcome

    if reason := _skip(row, msg):
        return await done(InboundOutcome.ignored, reason)

    user = await db.scalar(
        select(User).where(func.lower(User.email) == msg.from_email.lower(), User.is_active)
    )
    if user is None:
        return await done(InboundOutcome.ignored, "Remetente não é usuário ativo da empresa")

    files, skipped = _attachments(msg)
    body = clean_body(msg.body)
    note = f"\n\n(Anexos ignorados: {', '.join(skipped)})" if skipped else ""

    # resposta a um chamado existente
    if number := ticket_code(msg.subject, tenant.ticket_prefix):
        ticket = await db.scalar(select(Ticket).where(Ticket.number == number))
        scope = await scope_for(db, user)
        if ticket and scope.sees(ticket) and ticket.status != Status.closed:
            if not (body or files):
                return await done(InboundOutcome.ignored, "Resposta vazia", ticket)
            reopen = ticket.status == Status.resolved and ticket.requester_id == user.id
            message = await service.add_message(
                db,
                storage,
                ticket,
                user,
                body=(body or "(anexo)") + note,
                internal=False,
                files=files,
            )
            if reopen:  # o problema voltou: resposta do solicitante reabre
                ticket = await service.reopen_ticket(db, ticket, user)
                await notify.reopened(ticket, user)
            await notify.message(ticket, message, user)
            return await done(InboundOutcome.replied, f"Resposta em {ticket.code}", ticket)

    ticket = await service.create_ticket(
        db,
        storage,
        user,
        title=clean_subject(msg.subject),
        description=(body or "(sem texto)") + note,
        category=Category.other,
        priority=Priority.medium,
        files=files,
        department_id=await _department_for(db, msg, row),
        source=Source.email,
    )
    await notify.created(ticket)
    return await done(InboundOutcome.created, None, ticket)


# ---------------------------------------------------------------- leitura da caixa


def demo_messages(tenant: Tenant, users: list[User]) -> list[IncomingMessage]:
    """Modo simulado: um pedido de quem já é usuário e um de fora (ignorado)."""
    now = utcnow()
    first = users[0] if users else None
    msgs = [
        IncomingMessage(
            id="<demo-chamado-desconhecido@sonand>",
            from_name="Fornecedor",
            from_email="contato@fornecedor-exemplo.com.br",
            subject="Proposta comercial",
            received_at=now,
            body="Olá, segue nossa proposta.",
        )
    ]
    if first:
        msgs.insert(
            0,
            IncomingMessage(
                id=f"<demo-chamado-{first.id}@sonand>",
                from_name=first.name,
                from_email=first.email,
                subject="Impressora do 2º andar sem toner",
                received_at=now,
                body=(
                    "Bom dia!\n\nA impressora do 2º andar está avisando que o toner acabou.\n\n"
                    f"Obrigado,\n{first.name}\n\nEm seg., 1 de dez., alguém escreveu:\n> antigo"
                ),
            ),
        )
    return msgs


async def sync(db: AsyncSession, storage: Storage, background: BackgroundTasks) -> dict:
    row = await get_settings_row(db)
    simulated = get_settings().ticket_mail_integration == "simulated"
    if not simulated and not (row.enabled and row.mailbox):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Configure e ative a caixa de e-mail primeiro"
        )
    tenant = await db.get(Tenant, db.info[TENANT_KEY])
    since = (
        row.last_sync_at - timedelta(hours=6) if row.last_sync_at else utcnow() - timedelta(days=2)
    )
    try:
        if simulated:
            users = (
                await db.scalars(
                    select(User)
                    .where(User.is_active, User.role == Role.funcionario)
                    .order_by(User.id)
                )
            ).all()
            messages = demo_messages(tenant, list(users))
        else:
            messages = await GraphMailSource().fetch(tenant, row.mailbox, since)
    except IntegrationError as exc:
        row.last_sync_at, row.last_sync_error = utcnow(), str(exc)[:500]
        await db.commit()
        return {"created": 0, "replied": 0, "ignored": 0, "error": str(exc)}

    notify = TicketNotifier(db, background, None, tenant)
    counts = {o: 0 for o in InboundOutcome}
    # mais antigas primeiro: um chamado nasce antes das respostas a ele
    for msg in sorted(messages, key=lambda m: m.received_at):
        try:
            outcome = await process(db, storage, notify, tenant, row, msg)
        except Exception:
            log.exception("Falha ao processar e-mail %s", msg.id)
            await db.rollback()
            row = await get_settings_row(db)
            continue
        if outcome:
            counts[outcome] += 1
    row.last_sync_at, row.last_sync_error = utcnow(), None
    await db.commit()
    return {
        "created": counts[InboundOutcome.created],
        "replied": counts[InboundOutcome.replied],
        "ignored": counts[InboundOutcome.ignored],
        "error": None,
    }


async def sync_all_tenants(storage: Storage) -> int:
    total = 0
    async with SessionLocal() as db:
        ids = (
            await db.scalars(select(Tenant.id).where(Tenant.status == TenantStatus.active))
        ).all()
    for tid in ids:
        async with SessionLocal() as db:
            await use_tenant(db, tid)
            row = await db.scalar(select(TicketMailSettings))
            if not (row and row.enabled and row.mailbox):
                continue
            bg = BackgroundTasks()
            try:
                r = await sync(db, storage, bg)
                total += r["created"] + r["replied"]
            except Exception:
                log.exception("Falha ao ler a caixa de chamados da empresa %s", tid)
            await bg()  # e-mails de confirmação, depois de gravar
    return total


async def sync_loop(storage: Storage) -> None:
    import asyncio

    minutes = get_settings().ticket_mail_sync_minutes
    while True:
        await asyncio.sleep(minutes * 60)
        try:
            if n := await sync_all_tenants(storage):
                log.info("%s e-mail(s) viraram chamado ou resposta", n)
        except Exception:
            log.exception("Falha na leitura periódica das caixas de chamados")
