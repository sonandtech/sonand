# Sonand — Plataforma central de TI

Plataforma **multiempresa (SaaS)** com quatro módulos: **Tickets**, **Estoque**, **Acessos** e **Contas a Pagar**.
Construída em etapas: um módulo por vez, começando por Tickets. Não implemente módulos futuros sem pedido explícito — apenas deixe o item no menu com tela "Em breve".

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2
- **Banco:** PostgreSQL 16
- **Frontend:** React + Vite + TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, React Router
- **Auth:** e-mail/senha (convite por link) e Microsoft Entra ID multi-tenant; JWT próprio por empresa. Em desenvolvimento, `DEV_LOGIN=true` permite login simulado.
- **Infra local:** Docker Compose (api, web, db). **Produção:** imagem única (`Dockerfile` na raiz) em GCP ou AWS, ver `docs/DEPLOY.md`.
- **Testes:** pytest + httpx (backend), Vitest (frontend)

## Estrutura

```
sonand/
  backend/
    app/
      core/          # config, segurança, db, dependências
      modules/
        platform/    # empresas (tenants) e console Sonand
        users/       # usuários, login, convites
        tickets/     # models.py, schemas.py, service.py, router.py
        estoque/     # (futuro)
        acessos/     # (futuro)
        contas/      # (futuro)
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
- **ti:** vê todos os chamados, muda status, atribui responsável, responde e escreve notas internas.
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
- **Painel TI:** contadores (Abertos, Em andamento, Aguardando usuário, Resolvidos hoje), tabela com filtros por status/categoria/prioridade/responsável, busca por texto e paginação.
- Toda mudança de status/responsável gera registro no histórico do chamado (auditoria).

### SLA e métricas
- Metas por prioridade (1ª resposta e resolução) em **minutos úteis**, configuráveis pelo admin (`sla_policies`), com expediente, dias úteis e feriados (`sla_settings`). Padrão: Alta 1h/8h, Média 4h/24h, Baixa 8h/40h; seg–sex 08–18h.
- Metas são gravadas no chamado na abertura (snapshot); mudança de prioridade recalcula a partir da abertura. Mudar a política não altera prazos já calculados.
- Relógio de resolução **pausa** em "Aguardando usuário" e "Resolvido"; ao sair da pausa o prazo é estendido. 1ª resposta = primeira mensagem pública de ti/admin (nota interna não conta; resolver sem responder conta).
- "Vence em breve" = faltam até 25% da meta, limitado a 2h. Regras em `modules/tickets/sla.py` (lógica pura, testada sem banco).
- Métricas por operador (`/api/tickets/metrics`): 1ª resposta → quem respondeu; resolução → quem resolveu; reabertos/fila/estourados → responsável atual. Admin vê todos; ti vê só a si + total da equipe.

## Módulos futuros (não implementar ainda)

- **Estoque:** itens, quantidades, movimentações, vínculo com chamados de "Pedido de equipamento".
- **Acessos:** físico (equipamentos Control iD) e sistemas (contas/licenças/grupos via Microsoft Graph).
- **Contas a Pagar:** leitura de boletos/faturas de uma caixa de e-mail (Microsoft Graph), extração de fornecedor, valor e vencimento, controle de status de pagamento.

## Convenções

- Código e nomes de tabelas/colunas em inglês; textos da interface em português (pt-BR).
- Datas no banco em UTC; exibição em America/Sao_Paulo.
- Toda alteração de schema via migration Alembic — nunca `create_all` em produção.
- Segredos só em `.env` (nunca commitados); manter `.env.example` atualizado.
- Identidade visual Sonand: azul-petróleo como cor principal, grafite para textos, fundo claro; layout com menu lateral (Tickets, Estoque, Acessos, Contas a Pagar).
- Antes de concluir uma tarefa: rodar testes e lint (ruff no backend, eslint no frontend).

## Comandos

```
docker compose up -d                 # sobe api, web e db
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed   # dev: sonand.localhost, demo.localhost, admin.localhost
docker compose exec api pytest
cd frontend && npm run dev
docker build -t sonand .             # imagem de produção (API + frontend)
```
