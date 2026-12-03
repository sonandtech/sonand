# Sonand — Plataforma central de TI

Plataforma interna com quatro módulos: **Tickets**, **Estoque**, **Acessos** e **Contas a Pagar**.
Construída em etapas: um módulo por vez, começando por Tickets. Não implemente módulos futuros sem pedido explícito — apenas deixe o item no menu com tela "Em breve".

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2
- **Banco:** PostgreSQL 16
- **Frontend:** React + Vite + TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, React Router
- **Auth:** OIDC com Microsoft Entra ID (configurável por variável de ambiente). Em desenvolvimento, `AUTH_MODE=dev` permite login simulado escolhendo o usuário/perfil.
- **Infra local:** Docker Compose (api, web, db)
- **Testes:** pytest + httpx (backend), Vitest (frontend)

## Estrutura

```
sonand/
  backend/
    app/
      core/          # config, segurança, db, dependências
      modules/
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

## Perfis e permissões

- **funcionario:** abre chamados, vê e responde apenas os próprios.
- **ti:** vê todos os chamados, muda status, atribui responsável, responde e escreve notas internas.
- **admin:** tudo do perfil ti + gerencia usuários e configurações.

Permissão sempre validada no backend (dependência FastAPI), nunca só no frontend.

## Módulo 1 — Tickets (escopo atual)

Campos do chamado: número sequencial legível (ex. SON-0001), título, categoria, prioridade, status, descrição, anexos, solicitante, responsável, datas de abertura/atualização/resolução.

- **Categorias:** Pedido de equipamento, Problema técnico, Acesso a sistema, Acesso físico, Outros
- **Prioridades:** Baixa, Média, Alta
- **Status:** Aberto → Em andamento → Aguardando usuário → Resolvido → Fechado (reabrir permitido a partir de Resolvido)
- **Mensagens:** histórico por chamado; mensagens com flag `interna` são visíveis apenas para ti/admin.
- **Anexos:** imagens e PDF, até 10 MB, salvos em disco local (`/data/uploads`) via camada de storage abstrata (para trocar por S3/Blob depois).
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
docker compose exec api pytest
cd frontend && npm run dev
```
