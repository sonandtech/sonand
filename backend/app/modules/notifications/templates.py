"""Textos dos e-mails (pt-BR). Cada e-mail tem versão texto e HTML simples."""

from html import escape

from app.core.mail import Email

BRAND = "#0e5f66"


def _html(title: str, paragraphs: list[str], button: tuple[str, str] | None, footer: str) -> str:
    body = "".join(f'<p style="margin:0 0 12px">{p}</p>' for p in paragraphs)
    if button:
        label, url = button
        body += (
            f'<p style="margin:20px 0"><a href="{escape(url)}" style="background:{BRAND};'
            "color:#fff;padding:10px 18px;border-radius:6px;text-decoration:none;"
            f'display:inline-block">{escape(label)}</a></p>'
        )
    return (
        '<div style="font-family:Segoe UI,Arial,sans-serif;color:#24292f;max-width:560px;'
        'margin:0 auto;padding:24px">'
        f'<div style="font-weight:600;color:{BRAND};margin-bottom:16px">'
        "Sonand · Central de TI</div>"
        f'<h1 style="font-size:18px;margin:0 0 16px">{escape(title)}</h1>{body}'
        f'<p style="color:#6b7280;font-size:12px;margin-top:24px">{escape(footer)}</p></div>'
    )


def build(
    to: list[str],
    subject: str,
    title: str,
    lines: list[str],
    *,
    button: tuple[str, str] | None = None,
    company: str,
    quote: str | None = None,
    reply_to: str | None = None,
) -> Email:
    """`reply_to`: caixa de chamados da empresa; responder o e-mail vira mensagem no chamado."""
    footer = (
        f"{company} · Central de atendimento. Responda este e-mail para falar com a equipe:"
        " sua resposta entra no chamado."
        if reply_to
        else f"{company} · mensagem automática da Central de TI, não responda este e-mail."
    )
    text = "\n\n".join([title, *lines])
    html_lines = [escape(line) for line in lines]
    if quote:
        text += "\n\n" + "\n".join(f"> {q}" for q in quote.splitlines())
        html_lines.append(
            '<span style="display:block;border-left:3px solid #d0d7de;padding-left:10px;'
            f'color:#57606a;white-space:pre-wrap">{escape(quote)}</span>'
        )
    if button:
        text += f"\n\n{button[0]}: {button[1]}"
    text += f"\n\n--\n{footer}"
    return Email(
        to=to,
        subject=subject,
        text=text,
        html=_html(title, html_lines, button, footer),
        headers={"Reply-To": reply_to} if reply_to else {},
    )


def invite(to: str, *, name: str, company: str, url: str, reset: bool, hours: int) -> Email:
    if reset:
        return build(
            [to],
            f"{company}: redefina sua senha",
            f"Olá, {name}",
            [
                "Um administrador gerou um link para você definir uma nova senha na Central de TI.",
                f"O link vale por {hours} horas e só pode ser usado uma vez.",
            ],
            button=("Definir nova senha", url),
            company=company,
        )
    return build(
        [to],
        f"Você foi convidado para a Central de TI da {company}",
        f"Olá, {name}",
        [
            f"Você recebeu acesso à Central de TI da {company}, onde abre e acompanha "
            "chamados de TI.",
            f"Defina sua senha pelo botão abaixo. O link vale por {hours} horas.",
        ],
        button=("Definir senha e entrar", url),
        company=company,
    )


def send_invite(background, request, tenant, user, raw: str, *, reset: bool) -> bool:
    """Envia o link de convite/redefinição por e-mail. Devolve se o envio foi agendado."""
    from app.core.config import get_settings
    from app.core.mail import enabled, send_later
    from app.core.urls import tenant_url

    if not enabled():
        return False
    send_later(
        background,
        invite(
            user.email,
            name=user.name,
            company=tenant.name,
            url=tenant_url(request, tenant.slug, f"/convite/{raw}"),
            reset=reset,
            hours=get_settings().invite_ttl_hours,
        ),
    )
    return True
