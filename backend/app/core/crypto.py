"""Criptografia de segredos guardados no banco (ex.: senha de equipamento Control iD).

Chave: DATA_ENCRYPTION_KEY (Fernet). Se vazia, é derivada de SECRET_KEY — nesse caso,
trocar a SECRET_KEY exige recadastrar as senhas dos equipamentos.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _fernet() -> Fernet:
    s = get_settings()
    if s.data_encryption_key:
        return Fernet(s.data_encryption_key.encode())
    digest = hashlib.sha256(b"sonand-data:" + s.secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Segredo ilegível: a chave de criptografia mudou") from exc
