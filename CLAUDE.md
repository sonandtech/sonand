# Sonand — Plataforma central de TI

Plataforma **multiempresa (SaaS)** com quatro módulos: **Tickets**, **Estoque**, **Acessos** e **Contas a Pagar** — todos implementados — e **Dashboards** personalizáveis por pessoa.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2
- **Banco:** PostgreSQL 16
- **Frontend:** React + Vite + TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, React Router
- **Auth:** e-mail/senha (convite por link) e Microsoft Entra ID multi-tenant; JWT próprio por empresa. Em desenvolvimento, `DEV_LOGIN=true` permite login simulado.
- **Infra local:** Docker Compose (api, web, db, mailpit). **Produção:** imagem única (`Dockerfile` na raiz) em GCP ou AWS, ver `docs/DEPLOY.md`.
- **Testes:** pytest + httpx (backend), Vitest (frontend)

## Estrutura

```
sonand/
  backend/
    app/
      core/          # config, segurança, db, rls, crypto, graph, mail, storage
      modules/
        platform/    # empresas (tenants) e console Sonand
        users/       # usuários, login, convites
        tickets/     # models.py, schemas.py, service.py, router.py
        estoque/     # itens e movimentações
        acessos/     # recursos, concessões, adaptadores Control iD / Graph (providers.py)
        contas/      # contas a pagar, leitura da caixa (mailbox.py), boleto.py, extraction.py
        dashboards/  # painéis por pessoa (widgets em JSON)
        departments/ # setores: quem vê e atende os chamados de cada setor
        notifications/  # e-mails automáticos (templates + TicketNotifier)
        integrations/   # chaves de API para outros sistemas
      main.py
    alembic/
    tests/
  frontend/
    src/
      components/    # ui (shadcn) + layout (sidebar, header)
      modules/       # uma pasta por módulo, espelhando o backend
      lib/           # api client, auth
  docker-compose.yml
  .env.example
```

Cada módulo é isolado: models, schemas, regras de negócio (service) e rotas (router) ficam na sua pasta. Router não acessa o banco direto — passa pelo service.

## Multiempresa (regra de ouro: uma empresa nunca vê dados de outra)

- Banco único com **Row-Level Security**. Toda tabela com dados de empresa herda `TenantScoped` (`tenant_id`) e **precisa** de política RLS na migration que a cria (copie o padrão de `20261203_0003_multiempresa.py`: `ENABLE ROW LEVEL SECURITY` + política `tenant_isolation`; o dono das tabelas ignora o RLS, por isso a API nunca usa o dono).
- A API conecta com o papel `sonand_app` (sem BYPASSRLS); as migrations usam o dono (`MIGRATIONS_DATABASE_URL`).
- Empresa resolvida pelo subdomínio (`core/tenancy.py`). Rotas de empresa usam `TenantDB`, uma sessão que define `app.tenant_id` em cada transação. `get_db` (sem empresa) só serve para tabelas globais (`tenants`, `platform_users`).
- Token de sessão com `aud=tenant` + `tid`, ou `aud=platform` para o console. Um nunca vale no lugar do outro.
- Chaves de storage prefixadas com `t<tenant_id>/`. Numeração de chamados por empresa (`ticket_counters`), com prefixo da empresa (`tenants.ticket_prefix`).
- Console Sonand (`admin.<domínio>`, `/api/platform`): cria, edita e suspende empresas, define licenças e gera o convite do admin. Não lê dados das empresas (só contagens agregadas via função `tenant_seat_usage()`).
- **Licenças** (`users/seats.py`): `tenants.max_users` = usuários contratados **além de 1 admin incluso** (vazio = sem limite). Ocupam vaga: ativos + convites pendentes; desativar libera. Todo caminho que cria ou reativa usuário chama `ensure_seat()` (convite, reativação, 1º login Microsoft, convite de admin pelo console).
- Todo recurso novo ganha teste de isolamento em `tests/test_isolation.py`.
- Sessão de empresa carrega `sv` (versão da sessão do usuário); qualquer evento que deva derrubar sessões chama `user.revoke_sessions()`.
- Produção: cabeçalhos de segurança e CSP em `main.py`; se o frontend passar a usar outro domínio externo, inclua-o na CSP.

## Perfis e permissões

- **funcionario:** abre chamados, vê e responde apenas os próprios.
- **ti** ("Equipe" na interface): vê e atende os chamados **dos setores dela** (e dos setores que o admin liberou): muda status, atribui, transfere, notas internas. Fora disso, só os que ela mesma abriu, como solicitante.
- **admin:** tudo do perfil ti + gerencia usuários (convites) e configurações **da sua empresa**.
- **operador Sonand** (`platform_users`): só o console, sem acesso aos dados das empresas.

Permissão sempre validada no backend (dependência FastAPI), nunca só no frontend.

## Módulo 1 — Tickets (escopo atual)

Campos do chamado: número sequencial legível por empresa (ex. SON-0001, prefixo da empresa), título, categoria, prioridade, status, descrição, anexos, solicitante, responsável, datas de abertura/atualização/resolução.

- **Categorias:** Pedido de equipamento, Problema técnico, Acesso a sistema, Acesso físico, Outros
- **Prioridades:** Baixa, Média, Alta
- **Status:** Aberto → Em andamento → Aguardando usuário → Resolvido → Fechado (reabrir permitido a partir de Resolvido)
- **Mensagens:** histórico por chamado; mensagens com flag `interna` são visíveis apenas para ti/admin.
- **Anexos:** imagens e PDF, até 10 MB, via camada de storage abstrata: disco local (`/data/uploads`) ou S3/GCS (`STORAGE_BACKEND=s3`).
- **Painel TI:** contadores (Abertos, Em andamento, Aguardando usuário, Resolvidos hoje — agora no widget "Resumo dos chamados" dos Dashboards), abas de status (Todos, Abertos, Em andamento, Aguardando, Resolvidos), filtro por data de abertura (`created_from`/`created_to`, dias no horário de Brasília), filtros por categoria/prioridade/responsável, busca por texto e paginação. Os mesmos atalhos aparecem sob "Tickets" no menu lateral.
- Toda mudança de status/responsável gera registro no histórico do chamado (auditoria).

### SLA e métricas
- Metas por prioridade (1ª resposta e resolução) em **minutos úteis**, configuráveis pelo admin (`sla_policies`), com expediente, dias úteis e feriados (`sla_settings`). Padrão: Alta 1h/8h, Média 4h/24h, Baixa 8h/40h; seg–sex 08–18h.
- Metas são gravadas no chamado na abertura (snapshot); mudança de prioridade recalcula a partir da abertura. Mudar a política não altera prazos já calculados.
- Relógio de resolução **pausa** em "Aguardando usuário" e "Resolvido"; ao sair da pausa o prazo é estendido. 1ª resposta = primeira mensagem pública de ti/admin (nota interna não conta; resolver sem responder conta).
- "Vence em breve" = faltam até 25% da meta, limitado a 2h. Regras em `modules/tickets/sla.py` (lógica pura, testada sem banco).
- Métricas por operador (`/api/tickets/metrics`): 1ª resposta → quem respondeu; resolução → quem resolveu; reabertos/fila/estourados → responsável atual. Admin vê todos; ti vê só a si + total da equipe.

### Setores
- `departments` + `department_members` (pessoas ti) + `department_access` (setor A vê os chamados do setor B; mão única, admin define). Todas com RLS.
- Todo chamado tem `department_id`. Ao abrir: setor escolhido; com um só setor ativo, ele é automático. Empresa nova nasce com o setor "TI" (`ensure_default` em `provision_tenant`).
- Regra única em `departments/service.py`: `scope_for(db, user)` → `Scope.sees(ticket)` (ver) / `Scope.handles(ticket)` (gerenciar). Admin = todos; funcionário = só os próprios. Lista, detalhe, anexos internos, contadores, estatísticas e métricas passam por ela.
- Responsável só entre quem atende o setor (`handlers`); transferir (`PATCH department_id`) gera evento `department_changed`, avisa a equipe nova e tira o responsável que não atende o setor novo.
- E-mail de chamado novo vai para membros do setor + admins. Estoque e Acessos continuam valendo para toda a equipe (não são por setor).

### Chamados por e-mail
- Caixa Microsoft 365 por empresa (`ticket_mail_settings`: caixa, ativa, setor padrão); leitura via Graph em `core/mailbox.py` (compartilhada com Contas). `TICKET_MAIL_INTEGRATION=simulated` traz e-mails de exemplo; em `live` o loop roda a cada `TICKET_MAIL_SYNC_MINUTES`.
- Regras em `tickets/inbound.py`: remetente precisa ser usuário ativo (não cria usuário: licenças); assunto com `[PREFIXO-NNNN]` de chamado que o remetente vê e não está fechado → resposta pública (solicitante respondendo um resolvido reabre); senão → chamado novo (`source=email`, categoria Outros). Setor: endereço do setor nos destinatários (`departments.email`) → setor padrão → primeiro ativo.
- Histórico citado é cortado (`clean_body`); anexos só imagem/PDF no limite, os demais são listados no texto; respostas automáticas e e-mails da própria Sonand são ignorados (frases específicas — não palavras soltas como "férias").
- Cada mensagem é registrada uma vez em `ticket_inbound_emails` (idempotente, com o motivo quando ignorada). E-mails ao solicitante saem com `Reply-To` na caixa, para a resposta voltar ao chamado.
- Chamado guarda a origem: `tickets.source` = web | email | api.

## Integrações (API)

- Guia para quem integra: `docs/API.md`. Referência gerada pelo FastAPI em `/api/docs`, `/api/redoc` e `/api/openapi.json` (sob `/api`, fora da CSP do app). Ao criar/alterar rotas, mantenha `description`/docstrings úteis: elas viram a documentação.
- Chaves por empresa (`api_keys`, RLS): admin cria em Administração › Integrações (API); só o hash SHA-256 é gravado e o valor (`snd_...`) aparece uma vez. Enviada como `Authorization: Bearer` ou `X-API-Key`; `get_current_user` reconhece o prefixo e chama `integrations/service.authenticate`.
- A chave age como o admin que a criou (deixa de valer se ele for desativado ou rebaixado), com escopo `read` (só GET) ou `write`; revogação e validade opcionais. Chaves não acessam `/api/integrations`, troca de senha nem logout-all.
- `POST /api/tickets` via chave grava `source=api` e aceita `requester_email` (usuário ativo da empresa) para abrir em nome de alguém; sem chave, `requester_email` é 400.

## Módulo 2 — Estoque

- Itens (`inventory_items`): SKU único por empresa (maiúsculas), categoria, unidade, saldo, mínimo, local.
- Saldo **só** muda por movimentação (`inventory_movements`: entrada, saída, ajuste) com `balance_after`; a linha do item é travada (`FOR UPDATE`). Saída nunca deixa saldo negativo (409).
- Saída pode apontar chamado de "Pedido de equipamento" (outra categoria → 400); destinatário padrão = solicitante; o chamado ganha nota interna.

## Módulo 3 — Acessos

- Recursos (`access_resources`): porta (Control iD; `external_id` = regra de acesso), grupo M365 (object id), licença M365 (skuId). Senha do equipamento em `device_secret`, criptografada (`core/crypto.py`), nunca devolvida.
- Concessões (`access_grants`): `active` / `revoked` / `failed`; no máximo uma ativa por pessoa+recurso (índice parcial). Nada é dado como concedido sem a integração confirmar; falha de revogação mantém `active` com `last_error` ("Precisa de atenção").
- Integrações atrás de `providers.provider_for(kind)`; `ACCESS_INTEGRATION=simulated` (padrão) não chama nada externo. Graph usa client credentials no diretório da empresa (`core/graph.py`).
- Desativar usuário → `revoke_all_for_user`. Validade (`expires_at`) → varredura em `main._lifespan`. Porta só com chamado "Acesso físico"; grupo/licença só com "Acesso a sistema".
- Gestão: ti/admin; cadastro de recursos: admin; `/api/access/me` para qualquer usuário.

## Módulo 4 — Contas a Pagar

- Contas (`bills`): fornecedor, CNPJ, valor (Numeric), vencimento (date), linha digitável (só dígitos), avisos da extração, pagamento, origem (email/upload/manual) e PDF no storage (`t<id>/bills/`).
- Fluxo: `to_review` → `open` → `paid` (estorno volta a `open`); `canceled` reabre para `open`. Aprovar/pagar exige valor e vencimento. "Vencida" é derivada (pendente com vencimento < hoje em SP).
- Importação idempotente por `email_message_id`; e-mail sem PDF e sem linha digitável é ignorado; mesma linha digitável em outra conta ativa vira aviso de duplicata.
- `boleto.py` (DV mód. 10/11, fator de vencimento com reinício em 22/02/2025, arrecadação 48 dígitos) e `extraction.py` são lógica pura com testes próprios (`test_boleto.py`).
- **Acesso restrito** (`contas/access.py`): admin sempre; os demais só se o admin liberar a pessoa (`payables_access_users`, qualquer perfil) ou um setor dela (`payables_access_departments`). Todas as rotas `/api/payables` usam `PayablesUser` (403 sem liberação); `/auth/me` e o login devolvem `can_payables` para o menu. O widget de contas sai do painel de quem não tem acesso.
- Caixa por empresa em `payables_settings` (admin configura). `PAYABLES_INTEGRATION=simulated` traz boletos de exemplo (`demo.py`).

## Dashboards

- Cada pessoa tem até 10 painéis (`dashboards`, RLS por empresa) com até 24 widgets cada; o painel é só de quem criou (outra pessoa recebe 404).
- Widgets são `{id, type, size: s|m|l, period?: 7|30|90}`; o catálogo fica em `dashboards/schemas.py` (`WidgetType`) e `frontend/src/modules/dashboards/catalog.ts`. Widgets em `STAFF_ONLY` são recusados (403) no painel de funcionário.
- Quem nunca personalizou vê o painel padrão do seu perfil (`layout.ts`), que só é gravado na primeira alteração.
- Gráficos usam `/api/tickets/stats?days=7|30|90` (abertos x resolvidos por dia, por categoria e prioridade; funcionário vê só os próprios). Cores das séries em `--chart-1/--chart-2` (validadas para daltonismo nos dois modos).

## Convenções

- Código e nomes de tabelas/colunas em inglês; textos da interface em português (pt-BR).
- Datas no banco em UTC; exibição em America/Sao_Paulo.
- Toda alteração de schema via migration Alembic — nunca `create_all` em produção.
- Segredos só em `.env` (nunca commitados); manter `.env.example` atualizado.
- Identidade visual Sonand (direção "Oceano"): azul `#1d5fd6` como cor principal, coral `#f2706a` só como detalhe, textos azul-grafite, fundo claro; títulos em Outfit, textos em Inter (fontes empacotadas via @fontsource, sem CDN). Cores **sempre** pelas variáveis de `src/index.css` (`bg-primary`, `text-heading`, `bg-accent`…), nunca hex solto: o modo escuro (`.dark`) troca só as variáveis.
- Tema claro/escuro/automático em `lib/theme.ts` (salvo no navegador; `public/theme-init.js` aplica antes de desenhar, pois a CSP bloqueia script inline).
- Menu lateral recolhível (`components/layout/AppLayout.tsx`): só ícones, abre ao passar o mouse e pode ser fixado. Ícones animam no hover (`animate-wiggle`, `hop`, `turn`, `nudge`, `pop`, `ring` em `index.css`); `prefers-reduced-motion` desliga as animações.
- Antes de concluir uma tarefa: rodar testes e lint (ruff no backend, eslint no frontend).

## Comandos

```
docker compose up -d                 # sobe db, api (migrations + seed automáticos), web e mailpit
docker compose exec api python -m app.seed   # dev: sonand.localhost, demo.localhost, admin.localhost
docker compose exec api pytest
cd frontend && npm run dev
docker build -t sonand .             # imagem de produção (API + frontend)
```
