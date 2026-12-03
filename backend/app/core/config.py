from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEV_SECRET = "dev-only-secret-change-me-0123456789abcdef"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    # Conexão da aplicação: papel SEM BYPASSRLS (sujeito ao Row-Level Security)
    database_url: str = "postgresql+asyncpg://sonand_app:sonand_app@localhost:5432/sonand"
    # Conexão das migrations: dono das tabelas (DDL). Se vazio, usa database_url.
    migrations_database_url: str = ""
    app_db_role: str = "sonand_app"

    # Multiempresa: cada empresa acessa <slug>.<base_domain>; console Sonand em admin.<base_domain>
    base_domain: str = "localhost"
    # Permite escolher a empresa pelo header X-Tenant (dev/testes). Desligado em produção.
    allow_tenant_header: bool = False

    # Autenticação
    secret_key: str = DEV_SECRET  # assina os tokens de sessão (JWT HS256)
    session_ttl_minutes: int = 60 * 12
    dev_login: bool = True  # login simulado (lista de usuários); proibido em produção
    invite_ttl_hours: int = 72
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    # Microsoft Entra ID multi-tenant (um app registration da Sonand para todas as empresas)
    ms_client_id: str = ""
    ms_api_scope: str = ""  # ex.: api://<client-id>/access_as_user
    ms_audience: str = ""  # audience do access token; padrão = ms_client_id

    # Segredo de app do Entra ID (client credentials) usado pelo módulo Acessos no Graph
    ms_client_secret: str = ""
    # Integrações do módulo Acessos: simulated (nada sai da Sonand) ou live (Graph/Control iD)
    access_integration: Literal["simulated", "live"] = "simulated"
    # Varredura que revoga acessos vencidos (minutos; 0 desliga)
    access_expiry_sweep_minutes: int = 5
    # Contas a Pagar: simulated (boletos de exemplo) ou live (caixa de e-mail via Graph)
    payables_integration: Literal["simulated", "live"] = "simulated"
    payables_sync_minutes: int = 15  # leitura periódica da caixa (só em live; 0 desliga)
    # Chamados por e-mail: simulated (mensagens de exemplo) ou live (caixa via Graph)
    ticket_mail_integration: Literal["simulated", "live"] = "simulated"
    ticket_mail_sync_minutes: int = 5  # leitura periódica (só em live; 0 desliga)
    # Chave Fernet para segredos guardados no banco; vazio = derivada de SECRET_KEY
    data_encryption_key: str = ""

    # Storage de anexos
    storage_backend: Literal["local", "s3"] = "local"
    upload_dir: str = "/data/uploads"
    s3_bucket: str = ""
    s3_endpoint_url: str = ""  # GCS: https://storage.googleapis.com
    s3_region: str = ""
    max_upload_mb: int = 10

    # E-mail: console (só registra no log), smtp, memory (testes) ou disabled
    mail_backend: Literal["console", "smtp", "memory", "disabled"] = "console"
    mail_from: str = "Sonand <nao-responda@sonand.local>"
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True
    smtp_ssl: bool = False  # SMTPS direto (porta 465)

    # Servir o frontend compilado pela API (imagem única em produção)
    static_dir: str = ""

    cors_origins: Annotated[list[str], NoDecode] = []

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split(cls, v: object) -> object:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        if self.app_env == "production":
            if self.dev_login:
                raise ValueError("DEV_LOGIN não é permitido em produção")
            if self.allow_tenant_header:
                raise ValueError("ALLOW_TENANT_HEADER não é permitido em produção")
            if self.secret_key == DEV_SECRET or len(self.secret_key) < 32:
                raise ValueError("Defina SECRET_KEY com pelo menos 32 caracteres em produção")
        if self.storage_backend == "s3" and not self.s3_bucket:
            raise ValueError("STORAGE_BACKEND=s3 exige S3_BUCKET")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def ms_enabled(self) -> bool:
        return bool(self.ms_client_id)


@lru_cache
def get_settings() -> Settings:
    return Settings()
