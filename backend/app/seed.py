"""Cria usuários de exemplo para o login simulado (AUTH_MODE=dev).

Uso: python -m app.seed
"""

import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.modules.users.models import Role, User

DEV_USERS = [
    ("Ana Souza", "ana.souza@sonand.local", Role.funcionario),
    ("Bruno Lima", "bruno.lima@sonand.local", Role.funcionario),
    ("Carla TI", "carla.ti@sonand.local", Role.ti),
    ("Diego TI", "diego.ti@sonand.local", Role.ti),
    ("Admin Sonand", "admin@sonand.local", Role.admin),
]


async def main() -> None:
    if get_settings().app_env == "production":
        raise SystemExit("Seed de desenvolvimento não deve rodar em produção.")
    async with SessionLocal() as db:
        for name, email, role in DEV_USERS:
            if not await db.scalar(select(User).where(User.email == email)):
                db.add(User(name=name, email=email, role=role))
        await db.commit()
    print(f"{len(DEV_USERS)} usuários de desenvolvimento garantidos.")


if __name__ == "__main__":
    asyncio.run(main())
