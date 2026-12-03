"""Microsoft Graph com client credentials no diretório de cada empresa.

Um único app registration da Sonand (MS_CLIENT_ID / MS_CLIENT_SECRET), multi-tenant; o
admin de cada empresa concede consentimento às permissões de aplicativo que os módulos
usam. O diretório da empresa vem de `tenants.entra_tenant_id`.
"""

import httpx

from app.core.config import get_settings

GRAPH = "https://graph.microsoft.com/v1.0"


class IntegrationError(Exception):
    """Falha de integração externa, com mensagem legível para o usuário."""


async def graph_token(http: httpx.AsyncClient, entra_tenant_id: str | None) -> str:
    s = get_settings()
    if not (s.ms_client_id and s.ms_client_secret):
        raise IntegrationError("Integração Microsoft não configurada na Sonand")
    if not entra_tenant_id:
        raise IntegrationError("Empresa sem diretório Microsoft (Entra ID) vinculado")
    r = await http.post(
        f"https://login.microsoftonline.com/{entra_tenant_id}/oauth2/v2.0/token",
        data={
            "client_id": s.ms_client_id,
            "client_secret": s.ms_client_secret,
            "grant_type": "client_credentials",
            "scope": "https://graph.microsoft.com/.default",
        },
    )
    if r.status_code != 200:
        raise IntegrationError(
            "Microsoft recusou a autenticação. O admin da empresa concedeu consentimento "
            "ao aplicativo Sonand?"
        )
    return r.json()["access_token"]
