from fastapi import APIRouter, status

from app.core.security import AdminUser
from app.core.tenancy import TenantDB
from app.modules.integrations import service
from app.modules.integrations.schemas import ApiKeyCreated, ApiKeyIn, ApiKeyOut

router = APIRouter(prefix="/api/integrations/keys", tags=["integrations"])


@router.get("", response_model=list[ApiKeyOut])
async def list_keys(db: TenantDB, _: AdminUser):
    """Chaves da empresa (ativas primeiro). O valor da chave nunca é devolvido aqui."""
    return await service.list_keys(db)


@router.post("", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_key(data: ApiKeyIn, db: TenantDB, admin: AdminUser):
    """Cria uma chave. O campo `key` só aparece nesta resposta."""
    return await service.create(db, data, admin)


@router.delete("/{key_id}", response_model=ApiKeyOut)
async def revoke_key(key_id: int, db: TenantDB, _: AdminUser):
    """Revoga na hora: chamadas com a chave passam a receber 401."""
    return await service.revoke(db, key_id)
