"""Integrações do módulo Acessos.

Cada tipo de recurso tem um adaptador com `grant` e `revoke`. Em `ACCESS_INTEGRATION=simulated`
(padrão) nada sai da Sonand: as concessões só são registradas — bom para testar localmente.
Em `live`:

- **Microsoft 365 (Graph):** usa o app registration da Sonand (MS_CLIENT_ID/MS_CLIENT_SECRET)
  com client credentials no diretório da empresa (`tenants.entra_tenant_id`). O admin da
  empresa precisa conceder consentimento às permissões de aplicativo
  GroupMember.ReadWrite.All, User.ReadWrite.All (licenças) e User.Read.All.
- **Control iD:** fala com a API HTTP do equipamento (login.fcgi, create_objects.fcgi…).
  O equipamento fica na rede da empresa: a API precisa alcançá-lo (instalação local,
  VPN ou túnel).
"""

import logging
import uuid
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.core.crypto import decrypt
from app.modules.acessos.models import AccessResource, ResourceKind
from app.modules.platform.models import Tenant
from app.modules.users.models import User

log = logging.getLogger("sonand.acessos")
TIMEOUT = httpx.Timeout(15.0)


class IntegrationError(Exception):
    """Falha legível para o usuário (vai para `last_error`)."""


@dataclass
class Target:
    tenant: Tenant
    resource: AccessResource
    user: User


class Provider(Protocol):
    async def grant(self, t: Target) -> str | None: ...  # devolve o id externo

    async def revoke(self, t: Target, external_ref: str | None) -> None: ...


class SimulatedProvider:
    """Não chama nada externo; guarda as chamadas (útil em testes)."""

    calls: list[tuple[str, str, str]] = []

    async def grant(self, t: Target) -> str | None:
        self.calls.append(("grant", t.resource.name, t.user.email))
        log.info("[simulado] conceder %s a %s", t.resource.name, t.user.email)
        return f"sim-{uuid.uuid4().hex[:12]}"

    async def revoke(self, t: Target, external_ref: str | None) -> None:
        self.calls.append(("revoke", t.resource.name, t.user.email))
        log.info("[simulado] revogar %s de %s", t.resource.name, t.user.email)


# ------------------------------------------------------------------ Microsoft Graph

GRAPH = "https://graph.microsoft.com/v1.0"


class GraphProvider:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client

    async def _token(self, http: httpx.AsyncClient, tenant: Tenant) -> str:
        s = get_settings()
        if not (s.ms_client_id and s.ms_client_secret):
            raise IntegrationError("Integração Microsoft não configurada na Sonand")
        if not tenant.entra_tenant_id:
            raise IntegrationError("Empresa sem diretório Microsoft (Entra ID) vinculado")
        r = await http.post(
            f"https://login.microsoftonline.com/{tenant.entra_tenant_id}/oauth2/v2.0/token",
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

    async def _call(self, t: Target, fn) -> str | None:
        async with self._client or httpx.AsyncClient(timeout=TIMEOUT) as http:
            token = await self._token(http, t.tenant)
            http.headers["Authorization"] = f"Bearer {token}"
            r = await http.get(f"{GRAPH}/users/{t.user.email}", params={"$select": "id"})
            if r.status_code == 404:
                raise IntegrationError(f"{t.user.email} não existe no Microsoft 365 da empresa")
            _check(r)
            return await fn(http, r.json()["id"])

    async def grant(self, t: Target) -> str | None:
        res = t.resource

        async def run(http: httpx.AsyncClient, uid: str) -> str:
            if res.kind == ResourceKind.m365_group:
                r = await http.post(
                    f"{GRAPH}/groups/{res.external_id}/members/$ref",
                    json={"@odata.id": f"{GRAPH}/directoryObjects/{uid}"},
                )
                if r.status_code == 400 and "already exist" in r.text:
                    return uid  # já era membro
                _check(r)
            else:
                r = await http.post(
                    f"{GRAPH}/users/{uid}/assignLicense",
                    json={"addLicenses": [{"skuId": res.external_id}], "removeLicenses": []},
                )
                _check(r)
            return uid

        return await self._call(t, run)

    async def revoke(self, t: Target, external_ref: str | None) -> None:
        res = t.resource

        async def run(http: httpx.AsyncClient, uid: str) -> None:
            if res.kind == ResourceKind.m365_group:
                r = await http.delete(f"{GRAPH}/groups/{res.external_id}/members/{uid}/$ref")
                if r.status_code == 404:
                    return  # já não era membro
            else:
                r = await http.post(
                    f"{GRAPH}/users/{uid}/assignLicense",
                    json={"addLicenses": [], "removeLicenses": [res.external_id]},
                )
            _check(r)

        await self._call(t, run)


def _check(r: httpx.Response) -> None:
    if r.status_code >= 400:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except ValueError:
            msg = ""
        raise IntegrationError(f"Microsoft 365 respondeu {r.status_code}: {msg}".strip(": "))


# ------------------------------------------------------------------ Control iD


class ControlIdProvider:
    """API de acesso dos equipamentos Control iD (iDAccess, iDFlex, iDFace…).

    Cria o usuário no equipamento (id = id do usuário na Sonand, matrícula = e-mail) e
    o vincula à regra de acesso do recurso; revogar remove o vínculo.
    """

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client

    async def _session(self, http: httpx.AsyncClient, res: AccessResource) -> str:
        if not (res.device_url and res.device_login and res.device_secret):
            raise IntegrationError("Equipamento sem endereço ou credenciais cadastrados")
        try:
            r = await http.post(
                f"{res.device_url.rstrip('/')}/login.fcgi",
                json={"login": res.device_login, "password": decrypt(res.device_secret)},
            )
        except httpx.HTTPError as exc:
            raise IntegrationError(f"Equipamento inacessível em {res.device_url}") from exc
        if r.status_code != 200 or "session" not in r.json():
            raise IntegrationError("Equipamento recusou o login")
        return r.json()["session"]

    async def _post(self, http, res, session, path, body) -> dict:
        try:
            r = await http.post(
                f"{res.device_url.rstrip('/')}/{path}", params={"session": session}, json=body
            )
        except httpx.HTTPError as exc:
            raise IntegrationError("Falha de comunicação com o equipamento") from exc
        if r.status_code >= 400:
            raise IntegrationError(f"Equipamento respondeu {r.status_code} em {path}")
        return r.json() if r.content else {}

    async def grant(self, t: Target) -> str | None:
        res, user = t.resource, t.user
        if not res.external_id:
            raise IntegrationError("Informe o id da regra de acesso do equipamento")
        async with self._client or httpx.AsyncClient(timeout=TIMEOUT) as http:
            s = await self._session(http, res)
            found = await self._post(
                http,
                res,
                s,
                "load_objects.fcgi",
                {"object": "users", "where": {"users": {"id": user.id}}},
            )
            if not found.get("users"):
                await self._post(
                    http,
                    res,
                    s,
                    "create_objects.fcgi",
                    {
                        "object": "users",
                        "values": [{"id": user.id, "name": user.name, "registration": user.email}],
                    },
                )
            await self._post(
                http,
                res,
                s,
                "create_objects.fcgi",
                {
                    "object": "user_access_rules",
                    "values": [{"user_id": user.id, "access_rule_id": int(res.external_id)}],
                },
            )
        return str(user.id)

    async def revoke(self, t: Target, external_ref: str | None) -> None:
        res = t.resource
        async with self._client or httpx.AsyncClient(timeout=TIMEOUT) as http:
            s = await self._session(http, res)
            await self._post(
                http,
                res,
                s,
                "destroy_objects.fcgi",
                {
                    "object": "user_access_rules",
                    "where": {
                        "user_access_rules": {
                            "user_id": int(external_ref or t.user.id),
                            "access_rule_id": int(res.external_id or 0),
                        }
                    },
                },
            )


_simulated = SimulatedProvider()


def provider_for(kind: ResourceKind) -> Provider:
    if get_settings().access_integration == "simulated":
        return _simulated
    return ControlIdProvider() if kind.physical else GraphProvider()
