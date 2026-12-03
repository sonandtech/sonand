# API da Sonand — guia de integração

Tudo o que a interface da Sonand faz passa por uma API HTTP/JSON. Este guia mostra como
outro sistema (monitoramento, RH, ERP, automações, scripts) se conecta a ela, com foco em
**chamados**. A referência completa, com todos os campos, fica na própria plataforma:

| O quê | Onde |
|---|---|
| Documentação interativa (testar no navegador) | `https://<empresa>.sonand.com.br/api/docs` |
| Referência (ReDoc) | `https://<empresa>.sonand.com.br/api/redoc` |
| Especificação OpenAPI 3 (gerar clientes, importar no Postman/Insomnia) | `https://<empresa>.sonand.com.br/api/openapi.json` |

## 1. Endereço

Cada empresa tem o próprio subdomínio, e a API fica sob `/api` nele:

```
https://acme.sonand.com.br/api
```

O subdomínio define a empresa. Uma chave criada na Acme só funciona em `acme.sonand.com.br`
(em outro subdomínio ela recebe `401`).

## 2. Autenticação com chave de API

1. Um **admin** da empresa entra em **Administração › Integrações (API)** e clica em
   **Criar chave**, escolhendo:
   - **Nome:** o sistema que vai usá-la (ex.: "Zabbix").
   - **Permissão:** *Ler e alterar* (`write`) ou *Somente leitura* (`read`, só `GET`).
   - **Validade:** não expira, 30 dias, 90 dias ou 1 ano.
2. A chave (`snd_...`) aparece **uma única vez**. Guarde-a no cofre de senhas ou na
   configuração do sistema. A Sonand guarda só um hash dela.
3. Envie a chave em todas as chamadas, de uma destas formas:

```
Authorization: Bearer snd_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```
```
X-API-Key: snd_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

**O que a chave pode fazer:** ela age **como o admin que a criou**, então vê e altera o
mesmo que ele (chamados de todos os setores, estoque, acessos, contas a pagar etc.),
respeitando a permissão `read`/`write`. Ela **não** pode:

- criar, listar ou revogar chaves (`/api/integrations/...`);
- trocar a senha ou encerrar as sessões do admin.

**Quando a chave para de valer:**

- quando é revogada (na hora);
- quando expira;
- quando quem a criou é desativado ou deixa de ser admin.

Boas práticas:

- Use uma chave por sistema; se uma vazar, revogue só aquela.
- Prefira `read` quando o sistema só consulta.
- Nunca coloque a chave em código de navegador ou de aplicativo público.

## 3. Chamados

### Valores aceitos

| Campo | Valores |
|---|---|
| `category` | `equipment_request` (Pedido de equipamento), `technical_issue` (Problema técnico), `system_access` (Acesso a sistema), `physical_access` (Acesso físico), `other` (Outros) |
| `priority` | `low`, `medium` (padrão), `high` |
| `status` | `open`, `in_progress`, `waiting_user`, `resolved`, `closed` |
| `source` | `web`, `email`, `api` (só leitura: por onde o chamado chegou) |
| `sla.state` | `none`, `ok`, `due_soon`, `breached`, `paused`, `met` |

Datas são ISO 8601 em UTC (ex.: `2026-12-03T14:05:00Z`).

### Abrir um chamado — `POST /api/tickets`

O corpo é `multipart/form-data`, para aceitar anexos.

| Campo | Obrigatório | Descrição |
|---|---|---|
| `title` | sim | Até 200 caracteres |
| `description` | sim | Texto livre |
| `category` | sim | Ver tabela acima |
| `priority` | não | Padrão `medium` |
| `department_id` | se houver mais de um setor | Setor de destino (`GET /api/departments`). Com um só setor ativo, ele é usado automaticamente; com mais de um, omitir dá `400` |
| `requester_email` | não | Abre **em nome** deste usuário ativo da empresa (ele recebe os e-mails e acompanha o chamado). Sem ele, o solicitante é o admin dono da chave. Só vale com chave de API |
| `files` | não | Um ou mais anexos (imagem ou PDF, até 10 MB cada) |

```bash
curl https://acme.sonand.com.br/api/tickets \
  -H "Authorization: Bearer $SONAND_KEY" \
  -F title="Servidor de arquivos com 95% de disco" \
  -F description="Alerta do Zabbix às 03:12. Volume D: com 4 GB livres." \
  -F category=technical_issue \
  -F priority=high \
  -F department_id=1 \
  -F requester_email=infra@acme.com.br \
  -F files=@grafico.png
```

Resposta `201` com o chamado completo, por exemplo:

```json
{
  "id": 412,
  "code": "ACM-0412",
  "title": "Servidor de arquivos com 95% de disco",
  "status": "open",
  "priority": "high",
  "category": "technical_issue",
  "source": "api",
  "requester": {"id": 37, "name": "Infra", "email": "infra@acme.com.br"},
  "assignee": null,
  "department": {"id": 1, "name": "TI"},
  "sla": {"state": "ok", "due_at": "2026-12-03T15:12:00Z", "target": "first_response"},
  "created_at": "2026-12-03T14:12:00Z",
  "...": "..."
}
```

Guarde o `id`, que é o que as demais rotas usam. O `code` (ex. `ACM-0412`) é o número que as pessoas veem.

### Listar e buscar — `GET /api/tickets`

Parâmetros de consulta (todos opcionais; os de lista podem repetir, ex. `status=open&status=in_progress`):

| Parâmetro | Descrição |
|---|---|
| `status`, `category`, `priority` | Filtros (lista) |
| `department` | Id do setor (lista) |
| `assignee` | Id do responsável, `me` ou `none` (sem responsável) |
| `q` | Busca no título, descrição e código |
| `sla` | `breached` (estourados) ou `due_soon` (vencem em breve) |
| `created_from`, `created_to` | Dia de abertura `AAAA-MM-DD`, inclusive (horário de Brasília) |
| `order` | `updated` (padrão: alterados mais recentemente primeiro) ou `sla` (prazo mais próximo primeiro) |
| `page`, `page_size` | Paginação (padrão 1 e 20; `page_size` até 100) |

```bash
curl -G https://acme.sonand.com.br/api/tickets \
  -H "Authorization: Bearer $SONAND_KEY" \
  --data-urlencode "status=open" --data-urlencode "status=in_progress" \
  --data-urlencode "page_size=100"
```

```json
{"items": [ { "id": 412, "code": "ACM-0412", "...": "..." } ], "total": 37, "page": 1, "page_size": 100}
```

Para varrer tudo, aumente `page` até `page * page_size >= total`.

### Detalhe — `GET /api/tickets/{id}`

Traz, além dos campos da lista:

- `description` e `attachments`;
- `messages`, a conversa, incluindo as notas internas (`internal: true`);
- `events`, o histórico de status, responsável e setor;
- prazos de SLA: `first_response_due_at`, `resolution_due_at`, `first_response_at`;
- `allowed_transitions`, os próximos status válidos;
- `assignable`, quem pode ser responsável.

### Responder — `POST /api/tickets/{id}/messages`

`multipart/form-data` com:

- `body`: o texto da mensagem;
- `internal`: `true` para uma nota que só a equipe vê; o padrão é `false`, mensagem pública que o solicitante recebe por e-mail;
- `files`: anexos, opcional.

```bash
curl https://acme.sonand.com.br/api/tickets/412/messages \
  -H "Authorization: Bearer $SONAND_KEY" \
  -F body="Limpeza automática liberou 120 GB." -F internal=true
```

### Alterar status, responsável, prioridade, categoria ou setor — `PATCH /api/tickets/{id}`

Corpo JSON só com o que muda:

```bash
curl -X PATCH https://acme.sonand.com.br/api/tickets/412 \
  -H "Authorization: Bearer $SONAND_KEY" -H "Content-Type: application/json" \
  -d '{"status": "resolved"}'
```

| Campo | Observação |
|---|---|
| `status` | Precisa estar em `allowed_transitions` (fluxo: Aberto → Em andamento → Aguardando usuário → Resolvido → Fechado) |
| `assignee_id` | Id de alguém em `assignable`; `null` remove o responsável |
| `priority`, `category` | Mudar a prioridade recalcula os prazos de SLA |
| `department_id` | Transfere para outro setor (avisa a equipe dele; tira o responsável se ele não atende o setor novo) |

Reabrir um chamado resolvido: `POST /api/tickets/{id}/reopen`.

### Anexos — `GET /api/tickets/{id}/attachments/{attachment_id}`

Devolve o arquivo (use `-o` no curl). Os ids vêm em `attachments` do detalhe e das mensagens.

### Apoio

| Rota | Para quê |
|---|---|
| `GET /api/departments` | Setores ativos (`id`, `name`) para `department_id` |
| `GET /api/users` | Usuários da empresa (para `requester_email` e `assignee_id`) |
| `GET /api/tickets/dashboard` | Contadores: abertos, em andamento, aguardando, resolvidos hoje, SLA estourado/vencendo |
| `GET /api/tickets/stats?days=30` | Abertos x resolvidos por dia, por categoria e prioridade |
| `GET /api/tickets/metrics` | Métricas por operador (1ª resposta, resolução, reabertos) |

## 4. Outros módulos

Os demais módulos seguem o mesmo padrão. Os campos estão em `/api/docs`.

| Módulo | Prefixo | Exemplos |
|---|---|---|
| Estoque | `/api/inventory` | `GET /items`, `POST /items/{id}/movements` (entrada/saída/ajuste) |
| Acessos | `/api/access` | `GET /grants`, `POST /grants`, `POST /grants/{id}/revoke` |
| Contas a Pagar | `/api/payables` | contas, aprovação e pagamento |

## 5. Erros

Erros devolvem JSON com `detail`:

```json
{"detail": "Chave somente leitura"}
```

| Código | Quando |
|---|---|
| `400` | Dado inválido para a regra (ex.: `requester_email` de quem não é da empresa, setor inexistente) |
| `401` | Sem chave, chave inválida, revogada ou expirada, ou chave de outra empresa |
| `403` | A chave não pode fazer isso (somente leitura, rota bloqueada para chaves) |
| `404` | Não existe nesta empresa |
| `409` | Conflito (ex.: duplicidade, saldo de estoque insuficiente) |
| `422` | Campo faltando ou no formato errado; `detail` é uma lista indicando cada campo |

Erros `5xx` e falhas de rede podem ser repetidos com espera crescente. Já repetir um
`POST /api/tickets` que deu *timeout* pode abrir o chamado duas vezes. Antes de reenviar,
procure-o com `GET /api/tickets?q=...`.

## 6. Acompanhar mudanças

Ainda não há webhooks. Para sincronizar, consulte periodicamente
`GET /api/tickets?order=updated&page_size=100` e pare quando `updated_at` for anterior à
última sincronização. Um intervalo de 1 a 5 minutos é suficiente.

## 7. Exemplo em Python

```python
import os
import requests

BASE = "https://acme.sonand.com.br/api"
s = requests.Session()
s.headers["Authorization"] = f"Bearer {os.environ['SONAND_KEY']}"

r = s.post(
    f"{BASE}/tickets",
    data={
        "title": "Novo colaborador: Maria Lima",
        "description": "Início em 05/01. Precisa de notebook e acesso ao ERP.",
        "category": "equipment_request",
        "department_id": 1,  # ver GET /api/departments
        "requester_email": "rh@acme.com.br",
    },
    timeout=30,
)
r.raise_for_status()
ticket = r.json()
print(ticket["code"], ticket["status"])

abertos = s.get(f"{BASE}/tickets", params={"status": ["open", "in_progress"]}, timeout=30).json()
print(abertos["total"], "chamados em aberto")
```
