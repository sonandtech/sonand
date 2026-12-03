"""Dados de desenvolvimento: duas empresas com usuários e um operador do console.

Uso: python -m app.seed   (precisa de MIGRATIONS_DATABASE_URL ou de um papel com acesso
às tabelas globais; roda como o papel da aplicação, respeitando o RLS)

Acesse http://sonand.localhost:5173, http://demo.localhost:5173 e o console em
http://admin.localhost:5173. Senha de todos: sonand-dev-123
"""

import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import TENANT_KEY, SessionLocal, use_tenant
from app.core.passwords import hash_password
from app.modules.acessos.models import AccessResource, ResourceKind
from app.modules.departments.models import Department, DepartmentMember
from app.modules.estoque.models import InventoryItem, InventoryMovement, ItemCategory, MovementKind
from app.modules.platform.models import PlatformUser, Tenant, TenantStatus
from app.modules.tickets.service import provision_tenant
from app.modules.users.models import Role, User

PASSWORD = "sonand-dev-123"
TENANTS = {
    ("sonand", "Sonand", "SON"): [
        ("Ana Souza", "ana.souza", Role.funcionario),
        ("Bruno Lima", "bruno.lima", Role.funcionario),
        ("Carla TI", "carla.ti", Role.ti),
        ("Diego TI", "diego.ti", Role.ti),
        ("Admin Sonand", "admin", Role.admin),
    ],
    ("demo", "Empresa Demo", "DEM"): [
        ("Eva Martins", "eva", Role.funcionario),
        ("Fábio TI", "fabio.ti", Role.ti),
        ("Admin Demo", "admin", Role.admin),
    ],
}

ITEMS = [
    ("NB-DELL-5440", "Notebook Dell Latitude 5440", ItemCategory.computer, 4, 2, "Sala de TI"),
    ("MON-24-LG", "Monitor LG 24 pol.", ItemCategory.monitor, 6, 2, "Sala de TI"),
    ("MOUSE-USB", "Mouse USB", ItemCategory.peripheral, 2, 5, "Armário 2"),
    ("TECL-ABNT2", "Teclado ABNT2", ItemCategory.peripheral, 8, 3, "Armário 2"),
    ("HEADSET-USB", "Headset USB", ItemCategory.peripheral, 3, 2, "Armário 2"),
]
RESOURCES = [
    (ResourceKind.door, "Recepção", "1"),
    (ResourceKind.door, "Sala de servidores", "2"),
    (ResourceKind.m365_group, "Financeiro (SharePoint)", None),
    (ResourceKind.m365_group, "VPN", None),
    (ResourceKind.m365_license, "Microsoft 365 Business Standard", None),
]


async def _samples(db) -> None:
    """Itens de estoque e recursos de acesso de exemplo (só em empresa vazia)."""
    admin = await db.scalar(select(User).where(User.role == Role.admin).limit(1))
    if admin and not await db.scalar(select(InventoryItem.id).limit(1)):
        for sku, name, cat, qty, minimum, loc in ITEMS:
            item = InventoryItem(
                sku=sku,
                name=name,
                category=cat,
                unit="un",
                quantity=qty,
                min_quantity=minimum,
                location=loc,
            )
            db.add(item)
            await db.flush()
            db.add(
                InventoryMovement(
                    item_id=item.id,
                    kind=MovementKind.entry,
                    delta=qty,
                    balance_after=qty,
                    notes="Saldo inicial",
                    created_by_id=admin.id,
                )
            )
    if not await db.scalar(select(AccessResource.id).limit(1)):
        for kind, name, ext in RESOURCES:
            db.add(AccessResource(kind=kind, name=name, external_id=ext))


async def main() -> None:
    if get_settings().app_env == "production":
        raise SystemExit("Seed de desenvolvimento não deve rodar em produção.")
    pw = hash_password(PASSWORD)
    async with SessionLocal() as db:
        if not await db.scalar(
            select(PlatformUser).where(PlatformUser.email == "ops@sonand.example.com")
        ):
            db.add(
                PlatformUser(
                    email="ops@sonand.example.com", name="Operador Sonand", password_hash=pw
                )
            )
            await db.commit()

        for (slug, name, prefix), users in TENANTS.items():
            db.info.pop(TENANT_KEY, None)
            tenant = await db.scalar(select(Tenant).where(Tenant.slug == slug))
            new = tenant is None
            if new:
                tenant = Tenant(
                    slug=slug, name=name, ticket_prefix=prefix, status=TenantStatus.active
                )
                db.add(tenant)
                await db.flush()
            await use_tenant(db, tenant.id)
            if new:
                await provision_tenant(db)
            for uname, local, role in users:
                email = f"{local}@{slug}.example.com"
                user = await db.scalar(select(User).where(User.email == email))
                if user is None:
                    user = User(name=uname, email=email, role=role, password_hash=pw)
                    db.add(user)
                    if role == Role.ti:  # equipe nova começa no setor padrão (TI)
                        await db.flush()
                        first = await db.scalar(select(Department.id).order_by(Department.id))
                        if first is not None:
                            db.add(DepartmentMember(department_id=first, user_id=user.id))
                elif not user.password_hash:
                    user.password_hash = pw
            await db.flush()
            await _samples(db)
            await db.commit()
    print(f"Empresas: {', '.join(s for s, _, _ in TENANTS)}. Console: ops@sonand.example.com")
    print(f"Senha de todos os usuários: {PASSWORD}")


if __name__ == "__main__":
    asyncio.run(main())
