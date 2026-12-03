from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.modules.platform.router import router as platform_router
from app.modules.tickets.router import router as tickets_router
from app.modules.users.router import auth_router, tenant_router, users_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Sonand — Plataforma de TI", version="0.1.0")
    if settings.cors_origins:  # em produção o frontend é servido pela própria API
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.include_router(tenant_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(tickets_router)
    app.include_router(platform_router)

    @app.get("/api/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    if settings.static_dir:
        _serve_spa(app, Path(settings.static_dir))
    return app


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
