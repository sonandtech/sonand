"""Camada de storage abstrata para anexos.

Hoje grava em disco local; para trocar por S3/Azure Blob basta implementar
`Storage` e ajustar `get_storage()`.
"""

import os
import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from pathlib import Path

import aiofiles

from app.core.config import get_settings

CHUNK = 64 * 1024


class Storage(ABC):
    @abstractmethod
    async def save(self, data: bytes, *, prefix: str) -> str:
        """Grava os bytes e devolve a chave (opaca) do objeto."""

    @abstractmethod
    def open(self, key: str) -> AsyncIterator[bytes]:
        """Lê o objeto em chunks."""

    @abstractmethod
    async def delete(self, key: str) -> None: ...


class LocalStorage(Storage):
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("chave de storage inválida")
        return path

    async def save(self, data: bytes, *, prefix: str) -> str:
        key = f"{prefix}/{uuid.uuid4().hex}"
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(path, "wb") as f:
            await f.write(data)
        return key

    async def open(self, key: str) -> AsyncIterator[bytes]:
        async with aiofiles.open(self._path(key), "rb") as f:
            while chunk := await f.read(CHUNK):
                yield chunk

    async def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            os.remove(path)


def get_storage() -> Storage:
    return LocalStorage(get_settings().upload_dir)
