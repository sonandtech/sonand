"""Quem pode usar Contas a Pagar.

Admin sempre. Qualquer outra pessoa ativa só se o admin liberar ela diretamente
ou um setor do qual ela é membro. Sem liberação, as rotas respondem 403.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser
from app.core.tenancy import TenantDB
from app.modules.contas.models import PayablesAccessDepartment, PayablesAccessUser
from app.modules.contas.schemas import PayablesAccess
from app.modules.departments.models import Department, DepartmentMember
from app.modules.users.models import Role, User


async def can_access(db: AsyncSession, user: User) -> bool:
    if user.role == Role.admin:
        return True
    if not user.is_active:
        return False
    via_department = select(PayablesAccessDepartment.department_id).where(
        PayablesAccessDepartment.department_id.in_(
            select(DepartmentMember.department_id).where(DepartmentMember.user_id == user.id)
        )
    )
    direct = select(PayablesAccessUser.user_id).where(PayablesAccessUser.user_id == user.id)
    found = await db.scalar(select(1).where(or_(direct.exists(), via_department.exists())).limit(1))
    return bool(found)


async def _require(db: TenantDB, user: CurrentUser) -> User:
    if not await can_access(db, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sem acesso a Contas a Pagar")
    return user


PayablesUser = Annotated[User, Depends(_require)]


async def get_access(db: AsyncSession) -> PayablesAccess:
    users = (await db.scalars(select(PayablesAccessUser.user_id))).all()
    deps = (await db.scalars(select(PayablesAccessDepartment.department_id))).all()
    return PayablesAccess(user_ids=sorted(users), department_ids=sorted(deps))


async def set_access(db: AsyncSession, data: PayablesAccess) -> PayablesAccess:
    user_ids, dep_ids = sorted(set(data.user_ids)), sorted(set(data.department_ids))
    if user_ids:
        found = set((await db.scalars(select(User.id).where(User.id.in_(user_ids)))).all())
        if found != set(user_ids):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pessoa inválida na lista de acesso")
    if dep_ids:
        found = set(
            (await db.scalars(select(Department.id).where(Department.id.in_(dep_ids)))).all()
        )
        if found != set(dep_ids):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Setor inválido na lista de acesso")
    await db.execute(delete(PayablesAccessUser))
    await db.execute(delete(PayablesAccessDepartment))
    db.add_all(PayablesAccessUser(user_id=u) for u in user_ids)
    db.add_all(PayablesAccessDepartment(department_id=d) for d in dep_ids)
    await db.commit()
    return PayablesAccess(user_ids=user_ids, department_ids=dep_ids)
