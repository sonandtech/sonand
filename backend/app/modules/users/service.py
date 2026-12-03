from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.passwords import (
    check_password_policy,
    hash_password,
    new_token,
    token_hash,
    verify_password,
)
from app.modules.platform.models import Tenant
from app.modules.users.models import Role, User
from app.modules.users.seats import ensure_seat

INVALID_LOGIN = "E-mail ou senha inválidos"


async def get_user(db: AsyncSession, user_id: int) -> User | None:
    return await db.get(User, user_id)


async def list_users(
    db: AsyncSession, *, roles: list[Role] | None = None, active_only: bool = False
) -> list[User]:
    stmt = select(User).order_by(User.name)
    if roles:
        stmt = stmt.where(User.role.in_(roles))
    if active_only:
        stmt = stmt.where(User.is_active.is_(True))
    return list((await db.scalars(stmt)).all())


async def update_user(
    db: AsyncSession,
    user: User,
    *,
    role: Role | None,
    is_active: bool | None,
    actor: User | None = None,
) -> User:
    if role is not None:
        user.role = role
    if is_active is not None:
        if is_active and not user.is_active:
            await ensure_seat(db, user.role)
        if user.is_active and not is_active:
            user.revoke_sessions()
            # desligamento: tira portas, grupos e licenças (import tardio evita ciclo)
            from app.modules.acessos.service import revoke_all_for_user

            await revoke_all_for_user(db, user, actor)
        user.is_active = is_active
    await db.commit()
    await db.refresh(user)
    return user


# ---------------------------------------------------------------- convites


def _issue_invite(user: User) -> str:
    raw, hashed = new_token()
    user.invite_token_hash = hashed
    user.invite_expires_at = utcnow() + timedelta(hours=get_settings().invite_ttl_hours)
    return raw


async def invite_user(db: AsyncSession, *, email: str, name: str, role: Role) -> tuple[User, str]:
    email = email.lower()
    if await db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um usuário com este e-mail")
    await ensure_seat(db, role)
    user = User(email=email, name=name.strip(), role=role)
    raw = _issue_invite(user)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user, raw


async def reissue_invite(db: AsyncSession, user: User) -> str:
    """Novo link de convite ou de redefinição de senha (invalida o anterior)."""
    raw = _issue_invite(user)
    await db.commit()
    await db.refresh(user)
    return raw


async def find_by_invite(db: AsyncSession, raw: str) -> User:
    user = await db.scalar(select(User).where(User.invite_token_hash == token_hash(raw)))
    if (
        user is None
        or not user.is_active
        or user.invite_expires_at is None
        or user.invite_expires_at < utcnow()
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Convite inválido ou expirado")
    return user


async def accept_invite(db: AsyncSession, raw: str, *, name: str, password: str) -> User:
    user = await find_by_invite(db, raw)
    if problem := check_password_policy(password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, problem)
    user.name = name.strip() or user.name
    user.password_hash = hash_password(password)
    user.invite_token_hash = None
    user.invite_expires_at = None
    user.failed_logins = 0
    user.locked_until = None
    user.revoke_sessions()  # link de redefinição encerra as sessões antigas
    await db.commit()
    await db.refresh(user)
    return user


async def change_password(db: AsyncSession, user: User, *, current: str, new: str) -> User:
    """Troca de senha pelo próprio usuário; encerra as outras sessões."""
    if user.password_hash is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Sua conta entra com Microsoft; a senha é gerenciada pela sua empresa.",
        )
    if not verify_password(current, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta")
    if current == new:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A nova senha deve ser diferente da atual")
    if problem := check_password_policy(new):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, problem)
    user.password_hash = hash_password(new)
    user.revoke_sessions()
    await db.commit()
    await db.refresh(user)
    return user


async def logout_everywhere(db: AsyncSession, user: User) -> None:
    user.revoke_sessions()
    await db.commit()


# ---------------------------------------------------------------- login


async def login_password(db: AsyncSession, *, email: str, password: str) -> User:
    settings = get_settings()
    user = await db.scalar(select(User).where(User.email == email.lower()))
    now = utcnow()
    if user is not None and user.locked_until and user.locked_until > now:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Muitas tentativas. Tente novamente em alguns minutos.",
        )
    ok = verify_password(password, user.password_hash if user else None)
    if user is None or not ok or not user.is_active:
        if user is not None and not ok:
            user.failed_logins += 1
            if user.failed_logins >= settings.max_failed_logins:
                user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
                user.failed_logins = 0
            await db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_LOGIN)
    if user.failed_logins or user.locked_until:
        user.failed_logins = 0
        user.locked_until = None
        await db.commit()
    return user


async def login_microsoft(db: AsyncSession, tenant: Tenant, claims: dict) -> User:
    """Entra ID: o diretório (tid) do token precisa ser o vinculado à empresa."""
    if not tenant.entra_tenant_id or claims["tid"] != tenant.entra_tenant_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Sua conta Microsoft não pertence a esta empresa"
        )
    email = (
        claims.get("preferred_username") or claims.get("email") or claims.get("upn") or ""
    ).lower()
    user = await db.scalar(select(User).where(User.external_id == claims["oid"]))
    if user is None and email:
        # usuário convidado por e-mail é vinculado à conta Microsoft no 1º login
        user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        try:
            await ensure_seat(db, Role.funcionario)
        except HTTPException as exc:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Sua empresa atingiu o limite de usuários. Fale com o administrador.",
            ) from exc
        user = User(
            email=email, name=claims.get("name") or email, role=Role.funcionario, is_active=True
        )
        db.add(user)
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Usuário desativado")
    user.external_id = claims["oid"]
    user.name = claims.get("name") or user.name
    user.invite_token_hash = None
    user.invite_expires_at = None
    # App roles do Entra ("ti", "admin") têm precedência; sem roles, vale o perfil salvo
    roles = set(claims.get("roles", []))
    if Role.admin.value in roles:
        user.role = Role.admin
    elif Role.ti.value in roles:
        user.role = Role.ti
    await db.commit()
    await db.refresh(user)
    return user
