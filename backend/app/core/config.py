from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+asyncpg://sonand:sonand@localhost:5432/sonand"

    # Autenticação
    auth_mode: Literal["dev", "oidc"] = "dev"
    dev_jwt_secret: str = "dev-only-secret-change-me-0123456789abcdef"
    dev_token_ttl_minutes: int = 60 * 12
    oidc_tenant_id: str = ""
    oidc_client_id: str = ""  # client id do app SPA (frontend)
    oidc_audience: str = ""  # audience do token de API (ex.: api://<client-id-da-api>)
    oidc_api_scope: str = ""  # escopo pedido pelo SPA (ex.: api://<client-id>/access_as_user)
    # E-mails que viram admin no login OIDC (bootstrap do primeiro administrador)
    bootstrap_admin_emails: Annotated[list[str], NoDecode] = []

    # Storage de anexos
    upload_dir: str = "/data/uploads"
    max_upload_mb: int = 10

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @field_validator("cors_origins", "bootstrap_admin_emails", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @model_validator(mode="after")
    def _check_auth(self) -> "Settings":
        if self.app_env == "production" and self.auth_mode == "dev":
            raise ValueError("AUTH_MODE=dev não é permitido em produção")
        if self.auth_mode == "oidc" and not (self.oidc_tenant_id and self.oidc_client_id):
            raise ValueError("AUTH_MODE=oidc exige OIDC_TENANT_ID e OIDC_CLIENT_ID")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def oidc_issuer(self) -> str:
        return f"https://login.microsoftonline.com/{self.oidc_tenant_id}/v2.0"

    @property
    def oidc_jwks_url(self) -> str:
        return f"https://login.microsoftonline.com/{self.oidc_tenant_id}/discovery/v2.0/keys"


@lru_cache
def get_settings() -> Settings:
    return Settings()
