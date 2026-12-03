"""Avisos por e-mail dos chamados: quem recebe o quê.

- Abertura: solicitante (confirmação) e equipe de TI.
- Resposta pública da TI: solicitante. Resposta do solicitante: responsável (ou equipe).
- Nota interna: responsável, se não foi ele quem escreveu. Nunca vai para o solicitante.
- Atribuição: novo responsável. Aguardando usuário / Resolvido / Fechado: solicitante.
- Reabertura: responsável (ou equipe).
Ninguém recebe aviso da própria ação.
"""

from fastapi import BackgroundTasks, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.mail import send_later
from app.core.urls import tenant_url
from app.modules.departments import service as departments
from app.modules.notifications import templates
from app.modules.platform.models import Tenant
from app.modules.tickets.models import Priority, Status, Ticket, TicketMailSettings, TicketMessage
from app.modules.users.models import User

PRIORITY_LABEL = {Priority.low: "Baixa", Priority.medium: "Média", Priority.high: "Alta"}

STATUS_TEXT = {
    Status.waiting_user: ("aguarda sua resposta", "A equipe de TI precisa de uma informação sua."),
    Status.resolved: (
        "foi resolvido",
        "Se o problema continuar, você pode reabrir o chamado pelo link abaixo.",
    ),
    Status.closed: ("foi fechado", "O atendimento deste chamado foi encerrado."),
}


class TicketNotifier:
    def __init__(
        self,
        db: AsyncSession,
        background: BackgroundTasks,
        request: Request | None,
        tenant: Tenant,
    ):
        self.db, self.bg, self.request, self.tenant = db, background, request, tenant

    async def _fresh(self, t: Ticket) -> Ticket:
        """Recarrega após o commit do service (atributos expirados não carregam em async)."""
        return await self.db.get(Ticket, t.id, populate_existing=True)

    def _url(self, t: Ticket) -> str:
        return tenant_url(self.request, self.tenant.slug, f"/tickets/{t.id}")

    async def _team(self, t: Ticket, exclude: User | None = None) -> list[str]:
        """Equipe do setor do chamado (membros + admins)."""
        users = await departments.notify_targets(self.db, t.department_id)
        return [u.email for u in users if not exclude or u.id != exclude.id]

    async def _owner_or_team(self, t: Ticket, actor: User) -> list[str]:
        if t.assignee and t.assignee.is_active:
            return [] if t.assignee.id == actor.id else [t.assignee.email]
        return await self._team(t, exclude=actor)

    async def _reply_to(self) -> str | None:
        """Caixa de chamados ativa: respostas do solicitante por e-mail entram no chamado."""
        if not hasattr(self, "_reply_cache"):
            row = await self.db.scalar(select(TicketMailSettings))
            self._reply_cache = row.mailbox if row and row.enabled and row.mailbox else None
        return self._reply_cache

    def _mail(self, to: list[str], subject: str, title: str, lines: list[str], t: Ticket, **kw):
        if to:
            send_later(
                self.bg,
                templates.build(
                    to,
                    subject,
                    title,
                    lines,
                    button=("Abrir chamado", self._url(t)),
                    company=self.tenant.name,
                    **kw,
                ),
            )

    async def created(self, t: Ticket) -> None:
        t = await self._fresh(t)
        self._mail(
            [t.requester.email],
            f"[{t.code}] Recebemos seu chamado: {t.title}",
            f"Chamado {t.code} aberto",
            [
                f"Recebemos seu chamado e a equipe de {t.department.name} vai analisar.",
                f"Assunto: {t.title}",
            ],
            t,
            reply_to=await self._reply_to(),
        )
        self._mail(
            await self._team(t, exclude=t.requester),
            f"[{t.code}] Novo chamado: {t.title}",
            f"Novo chamado de {t.requester.name}",
            [f"Assunto: {t.title}", f"Prioridade: {PRIORITY_LABEL[t.priority]}"],
            t,
            quote=t.description[:1500],
        )

    async def message(self, t: Ticket, m: TicketMessage, author: User) -> None:
        t = await self._fresh(t)
        await self.db.refresh(m)
        excerpt = (m.body or "(anexo)")[:1500]
        if m.internal:
            if t.assignee and t.assignee.id != author.id:
                self._mail(
                    [t.assignee.email],
                    f"[{t.code}] Nota interna de {author.name}",
                    "Nova nota interna",
                    [f"{author.name} escreveu uma nota interna em {t.code}: {t.title}"],
                    t,
                    quote=excerpt,
                )
            return
        if author.id == t.requester_id:
            self._mail(
                await self._owner_or_team(t, author),
                f"[{t.code}] Nova resposta de {author.name}",
                "O solicitante respondeu",
                [f"{t.code}: {t.title}"],
                t,
                quote=excerpt,
            )
        else:
            self._mail(
                [t.requester.email],
                f"[{t.code}] Resposta da TI: {t.title}",
                "A TI respondeu seu chamado",
                [f"{author.name} respondeu o chamado {t.code}."],
                t,
                quote=excerpt,
                reply_to=await self._reply_to(),
            )

    async def updated(
        self,
        t: Ticket,
        actor: User,
        *,
        old_status: Status,
        old_assignee_id: int | None,
        old_department_id: int | None = None,
    ) -> None:
        t = await self._fresh(t)
        if old_department_id is not None and t.department_id != old_department_id:
            self._mail(
                await self._team(t, exclude=actor),
                f"[{t.code}] Chamado transferido para {t.department.name}: {t.title}",
                f"Chamado transferido para {t.department.name}",
                [f"{actor.name} transferiu o chamado {t.code} para o setor {t.department.name}."],
                t,
                quote=t.description[:1500],
            )
        if t.assignee_id != old_assignee_id and t.assignee and t.assignee.id != actor.id:
            self._mail(
                [t.assignee.email],
                f"[{t.code}] Chamado atribuído a você: {t.title}",
                "Chamado atribuído a você",
                [f"{actor.name} atribuiu o chamado {t.code} a você.", f"Assunto: {t.title}"],
                t,
            )
        if t.status != old_status and t.status in STATUS_TEXT and t.requester_id != actor.id:
            what, detail = STATUS_TEXT[t.status]
            self._mail(
                [t.requester.email],
                f"[{t.code}] Seu chamado {what}",
                f"Seu chamado {what}",
                [f"{t.code}: {t.title}", detail],
                t,
                reply_to=await self._reply_to(),
            )

    async def reopened(self, t: Ticket, actor: User) -> None:
        t = await self._fresh(t)
        self._mail(
            await self._owner_or_team(t, actor),
            f"[{t.code}] Chamado reaberto por {actor.name}",
            "Chamado reaberto",
            [f"{t.code}: {t.title}"],
            t,
        )
