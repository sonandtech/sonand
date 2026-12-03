"""Autenticação (dev e OIDC/Entra ID) e dependências de permissão."""

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.modules.users import service as users_service
from app.modules.users.models import Role, User

bearer = HTTPBearer(auto_error=False)

ROLE_PRIORITY = [Role.admin, Role.ti]


def create_dev_token(user: User, settings: Settings) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.dev_token_ttl_minutes),
        "iss": "sonand-dev",
    }
    return jwt.encode(payload, settings.dev_jwt_secret, algorithm="HS256")


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True)


def _unauthorized(detail: str = "Não autenticado") -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"}
    )


async def _user_from_dev_token(token: str, db: AsyncSession, settings: Settings) -> User:
    try:
        payload = jwt.decode(
            token, settings.dev_jwt_secret, algorithms=["HS256"], issuer="sonand-dev"
        )
    except jwt.PyJWTError as exc:
        raise _unauthorized("Token inválido") from exc
    user = await users_service.get_user(db, int(payload["sub"]))
    if user is None:
        raise _unauthorized("Usuário não encontrado")
    return user


async def _user_from_oidc_token(token: str, db: AsyncSession, settings: Settings) -> User:
    try:
        key = _jwks_client(settings.oidc_jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=settings.oidc_audience or settings.oidc_client_id,
            issuer=settings.oidc_issuer,
        )
    except jwt.PyJWTError as exc:
        raise _unauthorized("Token inválido") from exc

    # App roles do Entra ID ("ti", "admin") têm precedência; sem roles, vale o perfil do banco.
    token_roles = set(claims.get("roles", []))
    role = next((r for r in ROLE_PRIORITY if r.value in token_roles), None)
    email = claims.get("preferred_username") or claims.get("email") or claims.get("upn") or ""
    if role is None and email.lower() in {e.lower() for e in settings.bootstrap_admin_emails}:
        role = Role.admin
    return await users_service.upsert_oidc_user(
        db,
        external_id=claims["oid"],
        email=email.lower(),
        name=claims.get("name") or email,
        role=role,
    )


async def get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if creds is None:
        raise _unauthorized()
    if settings.auth_mode == "dev":
        user = await _user_from_dev_token(creds.credentials, db, settings)
    else:
        user = await _user_from_oidc_token(creds.credentials, db, settings)
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Usuário desativado")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role):
    async def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Sem permissão")
        return user

    return checker


StaffUser = Annotated[User, Depends(require_roles(Role.ti, Role.admin))]
AdminUser = Annotated[User, Depends(require_roles(Role.admin))]
