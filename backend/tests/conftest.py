"""Base dos testes.

A aplicação roda com o papel `sonand_app` (sujeito ao Row-Level Security), exatamente
como em produção; limpeza e ajustes diretos no banco usam o dono das tabelas.
"""

import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault(
    "TEST_DATABASE_URL", "postgresql+asyncpg://sonand_app:sonand_app@localhost:5432/sonand_test"
)
os.environ.setdefault(
    "TEST_MIGRATIONS_DATABASE_URL", "postgresql+asyncpg://sonand:sonand@localhost:5432/sonand_test"
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["MIGRATIONS_DATABASE_URL"] = os.environ["TEST_MIGRATIONS_DATABASE_URL"]
os.environ["APP_ENV"] = "test"
os.environ["DEV_LOGIN"] = "true"
os.environ["BASE_DOMAIN"] = "sonand.test"
os.environ["ALLOW_TENANT_HEADER"] = "false"
os.environ["MAIL_BACKEND"] = "memory"
# Testes não dependem do .env/compose de quem roda (ex.: SMTP_STARTTLS=false no docker-compose)
os.environ.update(
    {
        "MS_CLIENT_ID": "",
        "MS_API_SCOPE": "",
        "MS_AUDIENCE": "",
        "MS_CLIENT_SECRET": "",
        "SMTP_HOST": "localhost",
        "SMTP_PORT": "587",
        "SMTP_USERNAME": "",
        "SMTP_PASSWORD": "",
        "SMTP_STARTTLS": "true",
        "SMTP_SSL": "false",
        "ACCESS_INTEGRATION": "simulated",
        "PAYABLES_INTEGRATION": "simulated",
        "DATA_ENCRYPTION_KEY": "",
        "STORAGE_BACKEND": "local",
    }
)
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="sonand-uploads-")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.db import TENANT_KEY, SessionLocal  # noqa: E402
from app.core.passwords import hash_password  # noqa: E402
from app.core.security import create_token  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.departments.models import Department, DepartmentMember  # noqa: E402
from app.modules.platform import service as platform_service  # noqa: E402
from app.modules.platform.models import PlatformUser, Tenant  # noqa: E402
from app.modules.platform.schemas import TenantCreate  # noqa: E402
from app.modules.users.models import Role, User  # noqa: E402

BACKEND = Path(__file__).resolve().parent.parent

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64
TABLES = (
    "api_keys, ticket_inbound_emails, ticket_mail_settings, "
    "payables_access_users, payables_access_departments, department_access, department_members, "
    "departments, dashboards, bills, payables_settings, "
    "access_grants, access_resources, "
    "inventory_movements, inventory_items, "
    "ticket_attachments, ticket_messages, ticket_events, tickets, ticket_counters, "
    "sla_policies, sla_settings, users, tenants, platform_users"
)

owner_engine = create_async_engine(os.environ["TEST_MIGRATIONS_DATABASE_URL"])


async def owner_sql(sql: str, params: dict | None = None):
    """SQL como dono das tabelas (ignora RLS) — só para preparar cenários."""
    async with owner_engine.begin() as conn:
        return (
            (await conn.execute(text(sql), params or {})).all()
            if sql.lstrip().upper().startswith("SELECT")
            else await conn.execute(text(sql), params or {})
        )


@pytest.fixture(scope="session", autouse=True)
def migrate():
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)


async def _create_tenant(slug: str, name: str, prefix: str) -> Tenant:
    async with SessionLocal() as db:
        tenant, _ = await platform_service.create_tenant(
            db,
            TenantCreate(
                slug=slug,
                name=name,
                ticket_prefix=prefix,
                admin_email=f"owner@{slug}.example.com",
                admin_name=f"Dono {name}",
            ),
        )
        return tenant


@pytest.fixture(autouse=True)
async def clean_db():
    from app.core import mail

    await owner_sql(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
    mail.outbox.clear()
    yield


@pytest.fixture
async def acme() -> Tenant:
    return await _create_tenant("acme", "Acme Ltda", "SON")


@pytest.fixture
async def globex() -> Tenant:
    return await _create_tenant("globex", "Globex SA", "GLX")


class Clock:
    """Relógio controlável usado pelas regras de SLA nos testes."""

    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **kw):
        self.now += timedelta(**kw)


@pytest.fixture
def clock(monkeypatch):
    from app.modules.tickets import metrics, service, sla

    c = Clock(datetime.now(UTC).replace(microsecond=0))
    monkeypatch.setattr(service, "utcnow", c)
    monkeypatch.setattr(metrics, "utcnow", c)
    monkeypatch.setattr(sla, "utcnow", c)
    return c


@pytest.fixture
async def always_on(acme):
    """Calendário 24x7: minutos úteis = minutos corridos (testes previsíveis)."""
    await owner_sql("UPDATE sla_settings SET always_on = true")


async def make_user(
    tenant: Tenant, name: str, role: Role, *, active: bool = True, password: str | None = None
) -> User:
    async with SessionLocal() as db:
        db.info[TENANT_KEY] = tenant.id
        user = User(
            name=name,
            email=f"{name.lower().replace(' ', '.')}@{tenant.slug}.example.com",
            role=role,
            is_active=active,
            password_hash=hash_password(password) if password else None,
        )
        db.add(user)
        await db.flush()
        if role == Role.ti:
            # equipe entra no setor padrão (TI), como na migration de setores
            first = await db.scalar(select(Department.id).order_by(Department.id).limit(1))
            if first is not None:
                db.add(DepartmentMember(department_id=first, user_id=user.id))
        await db.commit()
        await db.refresh(user)
        return user


def host(tenant_or_slug) -> str:
    slug = tenant_or_slug if isinstance(tenant_or_slug, str) else tenant_or_slug.slug
    return f"{slug}.sonand.test"


def client(host_name: str, token: str | None = None) -> AsyncClient:
    headers = {"Host": host_name}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return AsyncClient(
        transport=ASGITransport(app=app), base_url=f"http://{host_name}", headers=headers
    )


class Api:
    """Cliente HTTP autenticado como um usuário, no subdomínio da empresa dele."""

    def __init__(self, user: User, tenant: Tenant):
        self.user = user
        self.tenant = tenant
        token = create_token(sub=user.id, aud="tenant", tid=tenant.id, settings=get_settings())
        self.client = client(host(tenant), token)

    def __getattr__(self, item):
        return getattr(self.client, item)

    async def new_ticket(self, title="Notebook não liga", files=None, **extra):
        data = {
            "title": title,
            "description": "Ao apertar o botão nada acontece.",
            "category": "technical_issue",
            "priority": "medium",
            **extra,
        }
        r = await self.client.post("/api/tickets", data=data, files=files)
        assert r.status_code == 201, r.text
        return r.json()


@pytest.fixture
async def anon(acme):
    async with client(host(acme)) as c:
        yield c


@pytest.fixture
async def ana(acme):
    return Api(await make_user(acme, "Ana", Role.funcionario), acme)


@pytest.fixture
async def bruno(acme):
    return Api(await make_user(acme, "Bruno", Role.funcionario), acme)


@pytest.fixture
async def carla(acme):
    return Api(await make_user(acme, "Carla", Role.ti), acme)


@pytest.fixture
async def diego(acme):
    return Api(await make_user(acme, "Diego", Role.ti), acme)


@pytest.fixture
async def admin(acme):
    return Api(await make_user(acme, "Admin", Role.admin), acme)


@pytest.fixture
async def operator():
    """Operador do console Sonand, com cliente em admin.<domínio>."""
    async with SessionLocal() as db:
        op = PlatformUser(
            email="ops@sonand.example.com",
            name="Ops",
            password_hash=hash_password("senha-forte-123"),
        )
        db.add(op)
        await db.commit()
        await db.refresh(op)
    token = create_token(sub=op.id, aud="platform", settings=get_settings())
    async with client("admin.sonand.test", token) as c:
        yield c
