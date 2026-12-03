from fastapi import Request

from app.core.config import get_settings


def tenant_url(request: Request, slug: str, path: str) -> str:
    """URL pública da empresa (<slug>.<BASE_DOMAIN>), preservando a porta em dev."""
    settings = get_settings()
    host = request.headers.get("host", "")
    port = f":{host.rsplit(':', 1)[1]}" if ":" in host else ""
    proto = request.headers.get("x-forwarded-proto") or (
        "http" if settings.base_domain == "localhost" else "https"
    )
    return f"{proto}://{slug}.{settings.base_domain}{port}{path}"
