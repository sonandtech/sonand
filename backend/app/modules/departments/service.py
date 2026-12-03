"""Regras de setores: quem vê e quem atende os chamados de cada setor."""

from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.departments.models import Department, DepartmentAccess, DepartmentMember
from app.modules.departments.schemas import DepartmentAdminOut, DepartmentIn, DepartmentUpdate
from app.modules.tickets.models import Status, Ticket
from app.modules.users.models import Role, User

DEFAULT_NAME = "TI"
_CACHE_KEY = "department_scope"


@dataclass(frozen=True)
class Scope:
    """O que uma pessoa pode fazer com chamados, conforme os setores dela.

    `departments` = setores cujos chamados ela vê como equipe (None = todos, admin).
    Fora deles, ela só vê os chamados que ela mesma abriu, como solicitante.
    """

    user: User
    departments: frozenset[int] | None

    def handles(self, ticket: Ticket) -> bool:
        """Vê notas internas, muda status, atribui, transfere."""
        if not self.user.is_staff:
            return False
        return self.departments is None or ticket.department_id in self.departments

    def sees(self, ticket: Ticket) -> bool:
        return self.handles(ticket) or ticket.requester_id == self.user.id

    def where(self, stmt: Select) -> Select:
        if self.departments is None:
            return stmt
        if not self.departments:
            return stmt.where(Ticket.requester_id == self.user.id)
        return stmt.where(
            or_(Ticket.department_id.in_(self.departments), Ticket.requester_id == self.user.id)
        )


async def scope_for(db: AsyncSession, user: User) -> Scope:
    """Calculado uma vez por requisição (fica guardado na sessão do banco)."""
    cache = db.info.setdefault(_CACHE_KEY, {})
    if user.id in cache:
        return cache[user.id]
    if user.role == Role.admin:
        scope = Scope(user, None)
    elif user.role == Role.ti:
        own = select(DepartmentMember.department_id).where(DepartmentMember.user_id == user.id)
        shared = select(DepartmentAccess.target_id).where(DepartmentAccess.department_id.in_(own))
        ids = set((await db.scalars(own)).all()) | set((await db.scalars(shared)).all())
        scope = Scope(user, frozenset(ids))
    else:
        scope = Scope(user, frozenset())
    cache[user.id] = scope
    return scope


def forget_scopes(db: AsyncSession) -> None:
    db.info.pop(_CACHE_KEY, None)


def handlers_query(department_id: int) -> Select:
    """Equipe que pode atender um setor: admins, membros e setores com acesso a ele."""
    viewers = select(DepartmentAccess.department_id).where(
        DepartmentAccess.target_id == department_id
    )
    members = select(DepartmentMember.user_id).where(
        or_(
            DepartmentMember.department_id == department_id,
            DepartmentMember.department_id.in_(viewers),
        )
    )
    return (
        select(User)
        .where(
            User.is_active.is_(True),
            or_(User.role == Role.admin, (User.role == Role.ti) & User.id.in_(members)),
        )
        .order_by(User.name)
    )


async def handlers(db: AsyncSession, department_id: int) -> list[User]:
    return list((await db.scalars(handlers_query(department_id))).all())


async def notify_targets(db: AsyncSession, department_id: int) -> list[User]:
    """Quem recebe e-mail de chamado novo: membros do setor e admins."""
    members = select(DepartmentMember.user_id).where(
        DepartmentMember.department_id == department_id
    )
    stmt = select(User).where(
        User.is_active.is_(True),
        or_(User.role == Role.admin, (User.role == Role.ti) & User.id.in_(members)),
    )
    return list((await db.scalars(stmt)).all())


async def resolve_for_new_ticket(db: AsyncSession, department_id: int | None) -> Department:
    """Setor escolhido (ativo) ou, se a empresa só tem um, esse."""
    if department_id is not None:
        d = await db.get(Department, department_id)
        if d is None or not d.is_active:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Setor inválido")
        return d
    active = list(
        (await db.scalars(select(Department).where(Department.is_active.is_(True)).limit(2))).all()
    )
    if len(active) != 1:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Escolha o setor do chamado")
    return active[0]


async def ensure_default(db: AsyncSession) -> Department:
    """Empresa nova começa com o setor TI."""
    d = Department(name=DEFAULT_NAME, description="Suporte de tecnologia")
    db.add(d)
    await db.flush()
    return d


async def user_department_ids(db: AsyncSession, user_id: int) -> list[int]:
    stmt = select(DepartmentMember.department_id).where(DepartmentMember.user_id == user_id)
    return sorted((await db.scalars(stmt)).all())


async def set_user_departments(db: AsyncSession, user: User, ids: list[int]) -> None:
    """Troca os setores de uma pessoa da equipe (sem commit)."""
    ids = sorted(set(ids))
    if ids and user.role != Role.ti:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Só pessoas da equipe (TI) entram em setores"
        )
    if ids:
        found = set((await db.scalars(select(Department.id).where(Department.id.in_(ids)))).all())
        if found != set(ids):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Setor inválido")
    await db.execute(delete(DepartmentMember).where(DepartmentMember.user_id == user.id))
    db.add_all(DepartmentMember(department_id=d, user_id=user.id) for d in ids)
    forget_scopes(db)


# ---------------------------------------------------------------- administração


async def list_active(db: AsyncSession) -> list[Department]:
    stmt = select(Department).where(Department.is_active.is_(True)).order_by(Department.name)
    return list((await db.scalars(stmt)).all())


async def list_admin(db: AsyncSession) -> list[DepartmentAdminOut]:
    deps = list((await db.scalars(select(Department).order_by(Department.name))).all())
    members: dict[int, list[int]] = {}
    # só quem ainda atende (equipe ativa); quem mudou de perfil some da lista
    member_rows = await db.execute(
        select(DepartmentMember.department_id, DepartmentMember.user_id)
        .join(User, User.id == DepartmentMember.user_id)
        .where(User.role == Role.ti, User.is_active.is_(True))
    )
    for d_id, u_id in member_rows.all():
        members.setdefault(d_id, []).append(u_id)
    access: dict[int, list[int]] = {}
    for d_id, t_id in (
        await db.execute(select(DepartmentAccess.department_id, DepartmentAccess.target_id))
    ).all():
        access.setdefault(d_id, []).append(t_id)
    open_rows = await db.execute(
        select(Ticket.department_id, func.count())
        .where(Ticket.status.not_in([Status.resolved, Status.closed]))
        .group_by(Ticket.department_id)
    )
    open_count = dict(open_rows.all())
    return [
        DepartmentAdminOut(
            id=d.id,
            name=d.name,
            description=d.description,
            email=d.email,
            is_active=d.is_active,
            member_ids=sorted(members.get(d.id, [])),
            can_view_ids=sorted(access.get(d.id, [])),
            open_tickets=open_count.get(d.id, 0),
        )
        for d in deps
    ]


async def _set_members(db: AsyncSession, d: Department, ids: list[int]) -> None:
    ids = sorted(set(ids))
    if ids:
        ok = set(
            (
                await db.scalars(
                    select(User.id).where(
                        User.id.in_(ids), User.role == Role.ti, User.is_active.is_(True)
                    )
                )
            ).all()
        )
        if ok != set(ids):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "Membros devem ser pessoas ativas da equipe (TI)"
            )
    await db.execute(delete(DepartmentMember).where(DepartmentMember.department_id == d.id))
    db.add_all(DepartmentMember(department_id=d.id, user_id=u) for u in ids)


async def _set_access(db: AsyncSession, d: Department, ids: list[int]) -> None:
    ids = sorted(set(ids) - {d.id})
    if ids:
        found = set((await db.scalars(select(Department.id).where(Department.id.in_(ids)))).all())
        if found != set(ids):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Setor inválido na lista de acesso")
    await db.execute(delete(DepartmentAccess).where(DepartmentAccess.department_id == d.id))
    db.add_all(DepartmentAccess(department_id=d.id, target_id=t) for t in ids)


async def _save(db: AsyncSession, *, commit: bool) -> None:
    """Flush/commit traduzindo nome repetido em 409."""
    try:
        await (db.commit() if commit else db.flush())
    except IntegrityError as e:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Já existe um setor com esse nome ou e-mail"
        ) from e


async def _commit(db: AsyncSession) -> None:
    await _save(db, commit=True)
    forget_scopes(db)


async def create(db: AsyncSession, data: DepartmentIn) -> Department:
    d = Department(
        name=data.name,
        description=(data.description or "").strip() or None,
        email=str(data.email).lower() if data.email else None,
    )
    db.add(d)
    await _save(db, commit=False)
    await _set_members(db, d, data.member_ids)
    await _set_access(db, d, data.can_view_ids)
    await _commit(db)
    return d


async def update(db: AsyncSession, department_id: int, data: DepartmentUpdate) -> Department:
    d = await db.get(Department, department_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Setor não encontrado")
    if data.name is not None:
        d.name = data.name
    if "description" in data.model_fields_set:
        d.description = (data.description or "").strip() or None
    if "email" in data.model_fields_set:
        d.email = str(data.email).lower() if data.email else None
    if data.is_active is False and d.is_active:
        others = await db.scalar(
            select(func.count()).where(Department.is_active.is_(True), Department.id != d.id)
        )
        if not others:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "A empresa precisa de pelo menos um setor ativo"
            )
        d.is_active = False
    elif data.is_active:
        d.is_active = True
    if data.member_ids is not None:
        await _set_members(db, d, data.member_ids)
    if data.can_view_ids is not None:
        await _set_access(db, d, data.can_view_ids)
    await _commit(db)
    return d
