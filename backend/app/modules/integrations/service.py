"""Criação, validação e revogação das chaves de API."""

import hashlib
import secrets
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.modules.integrations.models import ApiKey, KeyScope
from app.modules.integrations.schemas import ApiKeyCreated, ApiKeyIn
from app.modules.users.models import Role, User

PREFIX = "snd_"
_LAST_USED_EVERY = timedelta(minutes=1)
# Uma chave não administra chaves nem a própria conta (troca de senha, sessões).
_BLOCKED = ("/api/integrations", "/api/auth/password", "/api/auth/logout-all")


def is_api_key(token: str) -> bool:
    return token.startswith(PREFIX)


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


async def create(db: AsyncSession, data: ApiKeyIn, admin: User) -> ApiKeyCreated:
    raw = PREFIX + secrets.token_urlsafe(32)
    k = ApiKey(
        name=data.name,
        prefix=raw[:12],
        key_hash=_hash(raw),
        scope=data.scope,
        created_by_id=admin.id,
        expires_at=utcnow() + timedelta(days=data.expires_in_days)
        if data.expires_in_days
        else None,
    )
    db.add(k)
    await db.commit()
    await db.refresh(k)
    return ApiKeyCreated.model_validate(_with_key(k, raw))


def _with_key(k: ApiKey, raw: str) -> dict:
    return {
        "id": k.id,
        "name": k.name,
        "prefix": k.prefix,
        "scope": k.scope,
        "created_by": k.created_by,
        "created_at": k.created_at,
        "expires_at": k.expires_at,
        "last_used_at": k.last_used_at,
        "revoked_at": k.revoked_at,
        "key": raw,
    }


async def list_keys(db: AsyncSession) -> list[ApiKey]:
    stmt = select(ApiKey).order_by(ApiKey.revoked_at.is_not(None), ApiKey.id.desc())
    return list((await db.scalars(stmt)).unique().all())


async def revoke(db: AsyncSession, key_id: int) -> ApiKey:
    k = await db.get(ApiKey, key_id)
    if k is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chave não encontrada")
    if k.revoked_at is None:
        k.revoked_at = utcnow()
        await db.commit()
    return k


def _denied(detail: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"}
    )


async def authenticate(db: AsyncSession, raw: str, request: Request) -> User:
    """Usuário em nome de quem a chave age (RLS: só chaves da empresa do subdomínio)."""
    k = await db.scalar(select(ApiKey).where(ApiKey.key_hash == _hash(raw)))
    now = utcnow()
    if k is None or k.revoked_at is not None:
        raise _denied("Chave de API inválida ou revogada")
    if k.expires_at is not None and k.expires_at <= now:
        raise _denied("Chave de API expirada")
    owner = k.created_by
    if not owner.is_active or owner.role != Role.admin:
        raise _denied("Quem criou a chave não é mais administrador ativo")
    path = request.url.path
    if path.startswith(_BLOCKED):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Rota indisponível para chaves de API")
    if k.scope == KeyScope.read and request.method not in ("GET", "HEAD", "OPTIONS"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chave somente leitura")
    if k.last_used_at is None or now - k.last_used_at > _LAST_USED_EVERY:
        k.last_used_at = now
        await db.commit()
    request.state.api_key_id = k.id
    return owner


def via_api_key(request: Request) -> bool:
    return getattr(request.state, "api_key_id", None) is not None
