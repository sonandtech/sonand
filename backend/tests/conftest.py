import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault(
    "TEST_DATABASE_URL", "postgresql+asyncpg://sonand:sonand@localhost:5432/sonand_test"
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["APP_ENV"] = "test"
os.environ["AUTH_MODE"] = "dev"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="sonand-uploads-")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.core.security import create_dev_token  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.users.models import Role, User  # noqa: E402

BACKEND = Path(__file__).resolve().parent.parent

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64


@pytest.fixture(scope="session", autouse=True)
def migrate():
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)


@pytest.fixture(autouse=True)
async def clean_db():
    async with SessionLocal() as db:
        await db.execute(
            text(
                "TRUNCATE ticket_attachments, ticket_messages, ticket_events, tickets, users "
                "RESTART IDENTITY CASCADE"
            )
        )
        await db.execute(text("ALTER SEQUENCE ticket_number_seq RESTART WITH 1"))
        await db.commit()
    yield


async def _make_user(name: str, role: Role, active: bool = True) -> User:
    async with SessionLocal() as db:
        user = User(
            name=name,
            email=f"{name.lower().replace(' ', '.')}@test.local",
            role=role,
            is_active=active,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user


class Api:
    """Cliente HTTP autenticado como um usuário."""

    def __init__(self, user: User):
        self.user = user
        token = create_dev_token(user, get_settings())
        self.client = AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {token}"},
        )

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
async def anon():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def ana():
    return Api(await _make_user("Ana", Role.funcionario))


@pytest.fixture
async def bruno():
    return Api(await _make_user("Bruno", Role.funcionario))


@pytest.fixture
async def carla():
    return Api(await _make_user("Carla", Role.ti))


@pytest.fixture
async def admin():
    return Api(await _make_user("Admin", Role.admin))
