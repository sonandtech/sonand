from fastapi import Request

from app.core.config import get_settings


def tenant_url(request: Request | None, slug: str, path: str) -> str:
    """URL pública da empresa (<slug>.<BASE_DOMAIN>), preservando a porta em dev.

    Sem requisição (tarefas em segundo plano, como a leitura de e-mails), usa só o domínio.
    """
    settings = get_settings()
    if request is None:
        proto = "http" if settings.base_domain == "localhost" else "https"
        return f"{proto}://{slug}.{settings.base_domain}{path}"
    host = request.headers.get("host", "")
    port = f":{host.rsplit(':', 1)[1]}" if ":" in host else ""
    proto = request.headers.get("x-forwarded-proto") or (
        "http" if settings.base_domain == "localhost" else "https"
    )
    return f"{proto}://{slug}.{settings.base_domain}{port}{path}"
