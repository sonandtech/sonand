from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import Role, User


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
    db: AsyncSession, user: User, *, role: Role | None, is_active: bool | None
) -> User:
    if role is not None:
        user.role = role
    if is_active is not None:
        user.is_active = is_active
    await db.commit()
    await db.refresh(user)
    return user


async def upsert_oidc_user(
    db: AsyncSession, *, external_id: str, email: str, name: str, role: Role | None
) -> User:
    user = await db.scalar(select(User).where(User.external_id == external_id))
    if user is None and email:
        # Usuário pré-cadastrado por e-mail (ex.: admin inicial) é vinculado no 1º login.
        user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, name=name, role=role or Role.funcionario)
        db.add(user)
    user.external_id = external_id
    user.name = name or user.name
    if email:
        user.email = email
    if role is not None:
        user.role = role
    await db.commit()
    await db.refresh(user)
    return user
