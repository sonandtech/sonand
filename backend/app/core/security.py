"""Sessões (JWT próprio), validação de token Microsoft e dependências de permissão.

Todo token de sessão é emitido para UMA empresa (`tid`) e só vale no subdomínio dela.
Tokens do console Sonand têm audiência própria e não acessam rotas de empresa.
"""

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated, Literal

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.tenancy import CurrentTenant, TenantDB
from app.modules.integrations import service as api_keys
from app.modules.users.models import Role, User

bearer = HTTPBearer(
    auto_error=False,
    description="Token de sessão (login) ou chave de API (`snd_...`) no cabeçalho Authorization.",
)
api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
    description="Alternativa ao Authorization: a chave de API (`snd_...`) neste cabeçalho.",
)
ISSUER = "sonand"
Audience = Literal["tenant", "platform"]
MS_JWKS_URL = "https://login.microsoftonline.com/common/discovery/v2.0/keys"


def create_token(
    *, sub: int, aud: Audience, settings: Settings, tid: int | None = None, sv: int = 0
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(sub),
        "aud": aud,
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=settings.session_ttl_minutes),
    }
    if tid is not None:
        payload["tid"] = tid
        payload["sv"] = sv
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def unauthorized(detail: str = "Não autenticado") -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"}
    )


def decode_token(token: str, *, aud: Audience, settings: Settings) -> dict:
    try:
        return jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            audience=aud,
            issuer=ISSUER,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except jwt.PyJWTError as exc:
        raise unauthorized("Sessão inválida ou expirada") from exc


@lru_cache
def _ms_jwks() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(MS_JWKS_URL, cache_keys=True)


def validate_microsoft_token(token: str, settings: Settings) -> dict:
    """Valida um access token do Entra ID (app multi-tenant da Sonand)."""
    if not settings.ms_enabled:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Login Microsoft não configurado")
    try:
        key = _ms_jwks().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=settings.ms_audience or settings.ms_client_id,
            options={"verify_iss": False, "require": ["exp", "tid", "oid", "iss"]},
        )
    except jwt.PyJWTError as exc:
        raise unauthorized("Token Microsoft inválido") from exc
    # multi-tenant: o emissor precisa corresponder ao diretório (tid) do próprio token
    if claims["iss"] != f"https://login.microsoftonline.com/{claims['tid']}/v2.0":
        raise unauthorized("Emissor do token Microsoft inválido")
    return claims


async def get_current_user(
    request: Request,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    api_key: Annotated[str | None, Depends(api_key_header)],
    tenant: CurrentTenant,
    db: TenantDB,
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    token = api_key or (creds.credentials if creds else None)
    if token is None:
        raise unauthorized()
    if api_keys.is_api_key(token):
        return await api_keys.authenticate(db, token, request)
    if creds is None:
        raise unauthorized()
    claims = decode_token(creds.credentials, aud="tenant", settings=settings)
    if claims.get("tid") != tenant.id:
        raise unauthorized("Sessão de outra empresa")
    user = await db.get(User, int(claims["sub"]))  # RLS: só usuários da empresa
    if user is None:
        raise unauthorized("Usuário não encontrado")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Usuário desativado")
    if claims.get("sv", 0) != user.session_version:
        raise unauthorized("Sessão encerrada. Entre novamente.")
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
