"""Regras do Contas a Pagar.

- Contas chegam pela caixa de e-mail (Graph ou simulação), por upload de PDF ou à mão.
- Importadas entram como "A conferir": os dados extraídos (fornecedor, valor, vencimento,
  linha digitável) são sugestões até alguém confirmar. Confirmar exige valor e vencimento.
- Cada e-mail é importado uma vez (id da mensagem). Mesma linha digitável em outra conta
  ativa vira aviso de possível duplicata.
- Fluxo: A conferir → A pagar → Paga (estorno volta para A pagar); qualquer uma pode ser
  cancelada e reaberta. "Vencida" é derivada: pendente (a conferir ou a pagar) com
  vencimento antes de hoje (SP).
"""

import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import TENANT_KEY, SessionLocal, use_tenant, utcnow
from app.core.graph import IntegrationError
from app.core.storage import Storage
from app.modules.contas import boleto
from app.modules.contas.extraction import extract, pdf_text
from app.modules.contas.mailbox import IncomingMessage, mail_source
from app.modules.contas.models import Bill, BillSource, BillStatus, PayablesSettings
from app.modules.contas.schemas import BillIn, BillOut, BillUpdate, SettingsIn
from app.modules.platform.models import Tenant, TenantStatus
from app.modules.users.models import User

log = logging.getLogger("sonand.contas")
SP = ZoneInfo("America/Sao_Paulo")

PENDING = (BillStatus.to_review, BillStatus.open)
TRANSITIONS: dict[BillStatus, set[BillStatus]] = {
    BillStatus.to_review: {BillStatus.open, BillStatus.paid, BillStatus.canceled},
    BillStatus.open: {BillStatus.paid, BillStatus.canceled},
    BillStatus.paid: {BillStatus.open},
    BillStatus.canceled: {BillStatus.open},
}


def today_sp() -> date:
    return datetime.now(SP).date()


def to_out(bill: Bill) -> BillOut:
    out = BillOut.model_validate(bill)
    out.barcode_formatted = boleto.format_line(bill.barcode) if bill.barcode else None
    out.overdue = bool(bill.status in PENDING and bill.due_date and bill.due_date < today_sp())
    return out


async def get_bill(db: AsyncSession, bill_id: int) -> Bill:
    bill = await db.scalar(
        select(Bill).where(Bill.id == bill_id).execution_options(populate_existing=True)
    )
    if bill is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conta não encontrada")
    return bill


async def list_bills(
    db: AsyncSession,
    *,
    status_: list[BillStatus] | None = None,
    overdue: bool = False,
    due_from: date | None = None,
    due_to: date | None = None,
    q: str | None = None,
    limit: int = 500,
) -> list[Bill]:
    stmt = select(Bill).order_by(Bill.due_date.asc().nulls_last(), Bill.id.desc()).limit(limit)
    if status_:
        stmt = stmt.where(Bill.status.in_(status_))
    if overdue:
        stmt = stmt.where(Bill.status.in_(PENDING), Bill.due_date < today_sp())
    if due_from:
        stmt = stmt.where(Bill.due_date >= due_from)
    if due_to:
        stmt = stmt.where(Bill.due_date <= due_to)
    if q:
        like = f"%{q.strip()}%"
        digits = boleto.only_digits(q)
        conds = [
            Bill.supplier_name.ilike(like),
            Bill.description.ilike(like),
            Bill.email_subject.ilike(like),
        ]
        if len(digits) >= 4:
            conds += [Bill.supplier_document.contains(digits), Bill.barcode.contains(digits)]
        stmt = stmt.where(or_(*conds))
    return list((await db.scalars(stmt)).all())


async def _duplicate_warning(
    db: AsyncSession, barcode: str | None, own_id: int | None
) -> str | None:
    if not barcode:
        return None
    other = await db.scalar(
        select(Bill.id).where(
            Bill.barcode == barcode,
            Bill.status != BillStatus.canceled,
            Bill.id != (own_id or 0),
        )
    )
    return f"Possível duplicata da conta #{other} (mesma linha digitável)" if other else None


def _fill_from_barcode(bill: Bill, reference: date) -> list[str]:
    """Linha digitada à mão: completa valor/vencimento vazios e confere o DV."""
    if not bill.barcode:
        return []
    parsed = boleto.parse(bill.barcode, reference)
    if parsed is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Linha digitável deve ter 44, 47 ou 48 dígitos"
        )
    bill.barcode = parsed.line
    if not parsed.valid:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Linha digitável inválida (dígito verificador)"
        )
    if bill.amount is None and parsed.amount:
        bill.amount = parsed.amount
    if bill.due_date is None and parsed.due_date:
        bill.due_date = parsed.due_date
    return []


async def create_manual(db: AsyncSession, data: BillIn, actor: User) -> Bill:
    bill = Bill(status=BillStatus.open, source=BillSource.manual, created_by_id=actor.id)
    for k, v in data.model_dump().items():
        setattr(bill, k, v.strip() if isinstance(v, str) and k != "barcode" else v)
    _fill_from_barcode(bill, today_sp())
    if bill.amount is None or bill.due_date is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Informe valor e vencimento (ou a linha digitável)"
        )
    bill.warnings = await _duplicate_warning(db, bill.barcode, None)
    db.add(bill)
    await db.commit()
    return await get_bill(db, bill.id)


async def update_bill(db: AsyncSession, bill: Bill, data: BillUpdate, actor: User) -> Bill:
    changes = data.model_dump(exclude_unset=True)
    new_status = changes.pop("status", None)
    paid_at = changes.pop("paid_at", None)
    paid_amount = changes.pop("paid_amount", None)
    barcode_changed = "barcode" in changes and changes["barcode"] != bill.barcode
    for k, v in changes.items():
        setattr(bill, k, v.strip() if isinstance(v, str) and k != "barcode" else v)
    if barcode_changed:
        _fill_from_barcode(bill, (bill.received_at or utcnow()).date())

    if new_status and new_status != bill.status:
        if new_status not in TRANSITIONS[bill.status]:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mudança de situação não permitida")
        if new_status in (BillStatus.open, BillStatus.paid) and (
            bill.amount is None or bill.due_date is None
        ):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Preencha valor e vencimento antes")
        if new_status == BillStatus.paid:
            bill.paid_at = paid_at or today_sp()
            bill.paid_amount = paid_amount or bill.amount
            bill.paid_by_id = actor.id
        elif bill.status == BillStatus.paid:  # estorno
            bill.paid_at = bill.paid_amount = bill.paid_by_id = None
        if bill.status == BillStatus.to_review:
            # conferida: avisos da extração já foram vistos
            bill.warnings = await _duplicate_warning(db, bill.barcode, bill.id)
        bill.status = new_status
    elif bill.status == BillStatus.paid and (paid_at or paid_amount):
        bill.paid_at = paid_at or bill.paid_at
        bill.paid_amount = paid_amount or bill.paid_amount
    await db.commit()
    return await get_bill(db, bill.id)


# ------------------------------------------------------------------ importação


async def _import(
    db: AsyncSession,
    storage: Storage,
    *,
    source: BillSource,
    text: str,
    reference: date,
    sender_name: str | None = None,
    pdf: tuple[str, bytes] | None = None,
    actor: User | None = None,
    message: IncomingMessage | None = None,
) -> Bill:
    ex = extract(text, reference=reference, sender_name=sender_name)
    warnings = list(ex.warnings)
    if dup := await _duplicate_warning(db, ex.barcode, None):
        warnings.append(dup)
    bill = Bill(
        status=BillStatus.to_review,
        source=source,
        supplier_name=ex.supplier_name,
        supplier_document=ex.supplier_document,
        description=(message.subject[:300] if message and message.subject else None),
        amount=ex.amount,
        due_date=ex.due_date,
        barcode=ex.barcode,
        warnings="\n".join(warnings) or None,
        created_by_id=actor.id if actor else None,
    )
    if message:
        bill.email_message_id = message.id[:300]
        sender = (
            f"{message.from_name} <{message.from_email}>"
            if message.from_name
            else message.from_email
        )
        bill.email_from = (sender or "")[:300] or None
        bill.email_subject = (message.subject or "")[:300] or None
        bill.received_at = message.received_at
    if pdf:
        name, data = pdf
        bill.file_key = await storage.save(data, prefix=f"t{db.info[TENANT_KEY]}/bills")
        bill.file_name, bill.file_size = name[:255], len(data)
    db.add(bill)
    return bill


async def import_upload(
    db: AsyncSession, storage: Storage, *, filename: str, data: bytes, actor: User
) -> Bill:
    if not data.startswith(b"%PDF-"):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Envie o boleto ou a fatura em PDF"
        )
    bill = await _import(
        db,
        storage,
        source=BillSource.upload,
        text=pdf_text(data),
        reference=today_sp(),
        pdf=(filename, data),
        actor=actor,
    )
    await db.commit()
    return await get_bill(db, bill.id)


def _pick_pdf(msg: IncomingMessage) -> tuple[str, bytes, str] | None:
    """Primeiro PDF com boleto; senão, o primeiro PDF."""
    pdfs = [(n, d) for n, _t, d in msg.attachments if d.startswith(b"%PDF-")]
    best = None
    for name, data in pdfs:
        text = pdf_text(data)
        if extract(text, reference=msg.received_at.date()).barcode:
            return name, data, text
        best = best or (name, data, text)
    return best


async def import_message(db: AsyncSession, storage: Storage, msg: IncomingMessage) -> Bill | None:
    """Importa um e-mail se ele tiver PDF ou boleto no corpo. Idempotente."""
    if await db.scalar(select(Bill.id).where(Bill.email_message_id == msg.id[:300])):
        return None
    picked = _pick_pdf(msg)
    text = msg.body or ""
    if picked:
        text = f"{picked[2]}\n{text}"
    elif not extract(text, reference=msg.received_at.date()).barcode:
        return None  # e-mail comum, sem conta
    return await _import(
        db,
        storage,
        source=BillSource.email,
        text=text,
        reference=msg.received_at.astimezone(SP).date(),
        sender_name=msg.from_name,
        pdf=(picked[0], picked[1]) if picked else None,
        message=msg,
    )


async def get_settings_row(db: AsyncSession) -> PayablesSettings:
    row = await db.scalar(select(PayablesSettings))
    if row is None:  # duas requisições ao mesmo tempo não criam linha duplicada
        await db.execute(
            pg_insert(PayablesSettings)
            .values(tenant_id=db.info[TENANT_KEY], enabled=False, last_sync_imported=0)
            .on_conflict_do_nothing(constraint="uq_payables_settings_tenant")
        )
        row = await db.scalar(select(PayablesSettings))
    return row


async def update_settings(db: AsyncSession, data: SettingsIn) -> PayablesSettings:
    row = await get_settings_row(db)
    row.mailbox = str(data.mailbox).lower() if data.mailbox else None
    row.enabled = data.enabled and bool(row.mailbox)
    await db.commit()
    return row


async def sync(db: AsyncSession, storage: Storage) -> dict:
    row = await get_settings_row(db)
    simulated = get_settings().payables_integration == "simulated"
    if not simulated and not (row.enabled and row.mailbox):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Configure e ative a caixa de e-mail primeiro"
        )
    tenant = await db.get(Tenant, db.info[TENANT_KEY])
    since = (
        row.last_sync_at - timedelta(days=1) if row.last_sync_at else utcnow() - timedelta(days=30)
    )
    imported = skipped = 0
    try:
        messages = await mail_source().fetch(tenant, row.mailbox or "simulado", since)
    except IntegrationError as exc:
        row.last_sync_at, row.last_sync_error = utcnow(), str(exc)
        await db.commit()
        return {"imported": 0, "skipped": 0, "error": str(exc)}
    for msg in messages:
        try:
            bill = await import_message(db, storage, msg)
            await db.flush()
        except Exception:
            log.exception("Falha ao importar e-mail %s", msg.id)
            bill = None
        imported, skipped = imported + bool(bill), skipped + (not bill)
    row.last_sync_at, row.last_sync_error, row.last_sync_imported = utcnow(), None, imported
    await db.commit()
    return {"imported": imported, "skipped": skipped, "error": None}


async def sync_all_tenants(storage: Storage) -> int:
    total = 0
    async with SessionLocal() as db:
        ids = (
            await db.scalars(select(Tenant.id).where(Tenant.status == TenantStatus.active))
        ).all()
    for tid in ids:
        async with SessionLocal() as db:
            await use_tenant(db, tid)
            row = await db.scalar(select(PayablesSettings))
            if not (row and row.enabled and row.mailbox):
                continue
            try:
                total += (await sync(db, storage))["imported"]
            except Exception:
                log.exception("Falha ao ler a caixa de contas da empresa %s", tid)
    return total


async def sync_loop(storage: Storage) -> None:
    import asyncio

    minutes = get_settings().payables_sync_minutes
    while True:
        await asyncio.sleep(minutes * 60)
        try:
            if n := await sync_all_tenants(storage):
                log.info("%s conta(s) importada(s) por e-mail", n)
        except Exception:
            log.exception("Falha na leitura periódica das caixas de contas")


async def summary(db: AsyncSession) -> dict:
    today = today_sp()

    async def bucket(*conds) -> dict:
        count, total = (
            await db.execute(
                select(func.count(), func.coalesce(func.sum(Bill.amount), 0)).where(*conds)
            )
        ).one()
        return {"count": count, "total": Decimal(total)}

    month_start = today.replace(day=1)
    is_open = Bill.status == BillStatus.open
    return {
        "to_review": await db.scalar(
            select(func.count()).where(Bill.status == BillStatus.to_review)
        ),
        "open": await bucket(is_open),
        "overdue": await bucket(Bill.status.in_(PENDING), Bill.due_date < today),
        "due_7d": await bucket(
            is_open, Bill.due_date >= today, Bill.due_date <= today + timedelta(days=7)
        ),
        "paid_month": await bucket(Bill.status == BillStatus.paid, Bill.paid_at >= month_start),
    }
