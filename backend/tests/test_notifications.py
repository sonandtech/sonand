"""E-mails automáticos: convites e avisos de chamado."""

import smtplib

from app.core import mail
from app.core.config import get_settings


def sent(to: str | None = None):
    return [m for m in mail.outbox if to is None or to in m.to]


def subjects(to: str):
    return [m.subject for m in sent(to)]


async def test_ticket_lifecycle_emails(ana, carla, diego, admin):
    t = await ana.new_ticket(title="Impressora")
    code = t["code"]
    assert subjects(ana.user.email) == [f"[{code}] Recebemos seu chamado: Impressora"]
    # equipe inteira (ti + admin) recebe "novo chamado"; o solicitante não
    team = {carla.user.email, diego.user.email, admin.user.email}
    novo = next(m for m in sent() if "Novo chamado" in m.subject)
    assert team <= set(novo.to) and ana.user.email not in novo.to
    assert "Ao apertar o botão" in novo.text  # descrição citada
    assert f"https://acme.sonand.test/tickets/{t['id']}" in novo.text
    mail.outbox.clear()

    # atribuição -> só o novo responsável
    await admin.patch(f"/api/tickets/{t['id']}", json={"assignee_id": carla.user.id})
    assert subjects(carla.user.email) == [f"[{code}] Chamado atribuído a você: Impressora"]
    assert sent(ana.user.email) == []
    mail.outbox.clear()

    # nota interna -> responsável; nunca o solicitante
    await diego.post(
        f"/api/tickets/{t['id']}/messages", data={"body": "segredo", "internal": "true"}
    )
    assert [m.to for m in sent()] == [[carla.user.email]]
    mail.outbox.clear()

    # resposta pública da TI -> solicitante
    await carla.post(f"/api/tickets/{t['id']}/messages", data={"body": "Reinicie, por favor"})
    assert subjects(ana.user.email) == [f"[{code}] Resposta da TI: Impressora"]
    assert "Reinicie" in sent(ana.user.email)[0].text
    mail.outbox.clear()

    # resposta do solicitante -> responsável (não a equipe toda)
    await ana.post(f"/api/tickets/{t['id']}/messages", data={"body": "Reiniciei"})
    assert [m.to for m in sent()] == [[carla.user.email]]
    mail.outbox.clear()

    # resolvido -> solicitante; a própria ação não gera aviso para quem agiu
    await carla.patch(f"/api/tickets/{t['id']}", json={"status": "resolved"})
    assert subjects(ana.user.email) == [f"[{code}] Seu chamado foi resolvido"]
    assert sent(carla.user.email) == []
    mail.outbox.clear()

    await ana.post(f"/api/tickets/{t['id']}/reopen")
    assert subjects(carla.user.email) == [f"[{code}] Chamado reaberto por Ana"]


async def test_invite_emails(admin, operator):
    r = await admin.post("/api/users", json={"email": "novo@acme.example.com", "name": "Novo"})
    assert r.json()["emailed"] is True
    (m,) = sent("novo@acme.example.com")
    assert "convidado" in m.subject and r.json()["invite_url"] in m.text
    assert m.html and r.json()["invite_url"] in m.html

    # link de redefinição para quem já tem senha
    from app.modules.users.models import Role
    from tests.conftest import make_user

    rita = await make_user(admin.tenant, "Rita", Role.ti, password="senha-da-rita-1")
    mail.outbox.clear()
    await admin.post(f"/api/users/{rita.id}/invite")
    assert subjects(rita.email) == ["Acme Ltda: redefina sua senha"]

    mail.outbox.clear()
    r = await operator.post(
        "/api/platform/tenants",
        json={
            "slug": "initech",
            "name": "Initech",
            "admin_email": "bill@initech.com",
            "admin_name": "Bill",
        },
    )
    assert r.json()["emailed"] is True
    assert subjects("bill@initech.com") == ["Você foi convidado para a Central de TI da Initech"]


async def test_disabled_and_smtp_failure_do_not_break(admin, monkeypatch, ana):
    monkeypatch.setattr(get_settings(), "mail_backend", "disabled")
    r = await admin.post("/api/users", json={"email": "a@acme.example.com", "name": "A"})
    assert r.status_code == 201 and r.json()["emailed"] is False
    assert sent() == []

    def boom(*a, **kw):
        raise smtplib.SMTPException("servidor fora do ar")

    monkeypatch.setattr(get_settings(), "mail_backend", "smtp")
    monkeypatch.setattr(mail, "_smtp_send", boom)
    t = await ana.new_ticket()  # ação concluída mesmo com o SMTP falhando
    assert t["code"]


async def test_emails_never_cross_companies(ana, globex):
    from app.modules.users.models import Role
    from tests.conftest import Api, make_user

    g_ti = await make_user(globex, "Gina", Role.ti)
    await ana.new_ticket()
    assert all(g_ti.email not in m.to for m in mail.outbox)
    g = Api(await make_user(globex, "Gus", Role.funcionario), globex)
    mail.outbox.clear()
    await g.new_ticket()
    assert all(a.endswith("globex.example.com") for m in mail.outbox for a in m.to)


def test_smtp_backend_builds_and_sends(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            calls.append(("starttls",))

        def login(self, u, p):
            calls.append(("login", u))

        def send_message(self, m):
            calls.append(("send", m["To"], m["Subject"], m.get_content_type()))

    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    s = get_settings().model_copy(
        update={"smtp_host": "smtp.x", "smtp_port": 587, "smtp_username": "u", "smtp_password": "p"}
    )
    msg = mail.Email(to=["a@b.com"], subject="Olá", text="t", html="<p>t</p>")
    mail._smtp_send(mail._build(msg, s), s)
    assert calls == [
        ("connect", "smtp.x", 587),
        ("starttls",),
        ("login", "u"),
        ("send", "a@b.com", "Olá", "multipart/alternative"),
    ]
