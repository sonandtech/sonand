"""Cria um operador do console Sonand.

Uso: python -m app.platform_admin <email> "<nome>"   (a senha é pedida no terminal)
"""

import asyncio
import getpass
import sys

from app.core.db import SessionLocal
from app.core.passwords import check_password_policy
from app.modules.platform import service


async def main(email: str, name: str) -> None:
    password = getpass.getpass("Senha: ")
    if problem := check_password_policy(password):
        raise SystemExit(problem)
    if password != getpass.getpass("Confirme a senha: "):
        raise SystemExit("As senhas não conferem")
    async with SessionLocal() as db:
        await service.create_platform_user(db, email=email, name=name, password=password)
    print(f"Operador {email} criado.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    asyncio.run(main(sys.argv[1], sys.argv[2]))
