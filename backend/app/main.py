import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.core.storage import get_storage
from app.modules.acessos import service as acessos_service
from app.modules.acessos.router import router as acessos_router
from app.modules.contas import service as contas_service
from app.modules.contas.router import router as contas_router
from app.modules.dashboards.router import router as dashboards_router
from app.modules.departments.router import router as departments_router
from app.modules.estoque.router import router as estoque_router
from app.modules.integrations.router import router as integrations_router
from app.modules.platform.router import router as platform_router
from app.modules.tickets import inbound as ticket_inbound
from app.modules.tickets.router import router as tickets_router
from app.modules.users.router import auth_router, tenant_router, users_router


@asynccontextmanager
async def _lifespan(app: FastAPI):
    """Tarefas periódicas: acessos vencidos e leitura das caixas (contas e chamados)."""
    settings = get_settings()
    tasks = []
    if settings.access_expiry_sweep_minutes > 0 and settings.app_env != "test":
        tasks.append(asyncio.create_task(acessos_service.expiry_loop()))
    if (
        settings.payables_integration == "live"
        and settings.payables_sync_minutes > 0
        and settings.app_env != "test"
    ):
        tasks.append(asyncio.create_task(contas_service.sync_loop(get_storage())))
    if (
        settings.ticket_mail_integration == "live"
        and settings.ticket_mail_sync_minutes > 0
        and settings.app_env != "test"
    ):
        tasks.append(asyncio.create_task(ticket_inbound.sync_loop(get_storage())))
    yield
    for t in tasks:
        t.cancel()


API_DESCRIPTION = """
API da plataforma Sonand. Tudo o que a interface faz passa por aqui.

**Endereço:** cada empresa usa o próprio subdomínio, ex. `https://suaempresa.sonand.com.br/api/...`.

**Autenticação para integrações:** crie uma chave em *Administração › Integrações (API)* e envie
`Authorization: Bearer snd_...` (ou `X-API-Key: snd_...`). A chave age como o admin que a criou;
chaves `read` só fazem GET.

Guia com exemplos: `docs/API.md` no repositório.
"""


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Sonand — API",
        version="1.0.0",
        description=API_DESCRIPTION,
        lifespan=_lifespan,
        # Sob /api: não colide com as rotas do frontend e fica fora da CSP do app
        # (a página de documentação carrega o Swagger UI / ReDoc de CDN).
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    if settings.cors_origins:  # em produção o frontend é servido pela própria API
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    _security_headers(app, hsts=settings.app_env == "production")
    app.include_router(tenant_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(tickets_router)
    app.include_router(estoque_router)
    app.include_router(acessos_router)
    app.include_router(contas_router)
    app.include_router(dashboards_router)
    app.include_router(departments_router)
    app.include_router(integrations_router)
    app.include_router(platform_router)

    @app.get("/api/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    if settings.static_dir:
        _serve_spa(app, Path(settings.static_dir))
    return app


# MSAL (login Microsoft) precisa falar com login.microsoftonline.com; o resto é da própria origem.
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self' data:",
        "connect-src 'self' https://login.microsoftonline.com",
        "frame-src https://login.microsoftonline.com",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "object-src 'self' blob:",  # visualizar PDF anexado (blob) no navegador
    ]
)


def _security_headers(app: FastAPI, *, hsts: bool) -> None:
    @app.middleware("http")
    async def add_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        h = response.headers
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.url.path.startswith("/api/"):
            h.setdefault("Cache-Control", "no-store")  # respostas da API nunca vão para cache
        elif response.headers.get("content-type", "").startswith("text/html"):
            h.setdefault("Content-Security-Policy", CSP)
        if hsts:
            h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


def _serve_spa(app: FastAPI, root: Path) -> None:
    """Serve o frontend compilado (imagem única em produção).

    Arquivos existentes são entregues; qualquer outra rota fora de /api cai no index.html
    para o React Router resolver.
    """
    root = root.resolve()
    index = root / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        file = (root / path).resolve()
        if path and file.is_file() and file.is_relative_to(root):
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else None
            return FileResponse(file, headers={"Cache-Control": cache} if cache else None)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
