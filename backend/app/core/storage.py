"""Camada de storage abstrata para anexos.

`STORAGE_BACKEND=local` grava em disco; `s3` usa AWS S3 ou Google Cloud Storage.
As chaves começam com `t<tenant_id>/`, separando os arquivos de cada empresa.
"""

import os
import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from functools import lru_cache
from pathlib import Path

import aiofiles
from starlette.concurrency import run_in_threadpool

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


class S3Storage(Storage):
    """AWS S3 ou Google Cloud Storage (API compatível com S3, chaves HMAC).

    GCS: S3_ENDPOINT_URL=https://storage.googleapis.com. Credenciais pelas variáveis
    padrão (AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY) ou pelo papel da instância.
    """

    def __init__(self, bucket: str, *, endpoint_url: str = "", region: str = "") -> None:
        import boto3

        self.bucket = bucket
        self.client = boto3.client(
            "s3", endpoint_url=endpoint_url or None, region_name=region or None
        )

    async def save(self, data: bytes, *, prefix: str) -> str:
        key = f"{prefix}/{uuid.uuid4().hex}"
        await run_in_threadpool(
            self.client.put_object,
            Bucket=self.bucket,
            Key=key,
            Body=data,
        )
        return key

    async def open(self, key: str) -> AsyncIterator[bytes]:
        obj = await run_in_threadpool(self.client.get_object, Bucket=self.bucket, Key=key)
        body = obj["Body"]
        try:
            while chunk := await run_in_threadpool(body.read, CHUNK):
                yield chunk
        finally:
            body.close()

    async def delete(self, key: str) -> None:
        await run_in_threadpool(self.client.delete_object, Bucket=self.bucket, Key=key)


@lru_cache
def _s3(bucket: str, endpoint: str, region: str) -> S3Storage:
    return S3Storage(bucket, endpoint_url=endpoint, region=region)


def get_storage() -> Storage:
    s = get_settings()
    if s.storage_backend == "s3":
        return _s3(s.s3_bucket, s.s3_endpoint_url, s.s3_region)
    return LocalStorage(s.upload_dir)
