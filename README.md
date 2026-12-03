# Sonand — Plataforma central de TI

Central de TI **multiempresa**: a Sonand opera uma única instalação em nuvem e cada empresa cliente
acessa pelo seu subdomínio (`acme.sonand.com.br`), com usuários e dados isolados das demais.
A Sonand gerencia as empresas pelo console (`admin.sonand.com.br`).

Módulo atual: **Tickets**. Estoque, Acessos e Contas a Pagar aparecem no menu como "Em breve".
Convenções e escopo: [`CLAUDE.md`](CLAUDE.md). Deploy em GCP/AWS: [`docs/DEPLOY.md`](docs/DEPLOY.md).

## Subindo localmente (Docker)

```bash
cp .env.example .env
docker compose up -d
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed   # 2 empresas, usuários e operador do console
```

Em desenvolvimento, `*.localhost` resolve sozinho no navegador:

| Endereço | O que é |
|---|---|
| http://sonand.localhost:5173 | empresa **Sonand** (prefixo SON) |
| http://demo.localhost:5173 | empresa **Empresa Demo** (DEM) |
| http://admin.localhost:5173 | **Console Sonand**: `ops@sonand.example.com` |

Senha de todos os usuários do seed: `sonand-dev-123`. Com `DEV_LOGIN=true`, a tela de login também
lista os usuários para entrar com um clique. API: http://localhost:8000/docs.

### Sem Docker

```bash
# backend (Python 3.12 + Postgres 16 rodando)
cd backend
uv venv && uv pip install -r pyproject.toml --extra dev
# papel da API (sem BYPASSRLS): veja docker/db-init/00-app-role.sh
export DATABASE_URL=postgresql+asyncpg://sonand_app:sonand_app@localhost:5432/sonand UPLOAD_DIR=./data/uploads
export MIGRATIONS_DATABASE_URL=postgresql+asyncpg://sonand:sonand@localhost:5432/sonand
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload

# frontend
cd frontend && npm install && npm run dev
```

## Testes e lint

O GitHub Actions (`.github/workflows/ci.yml`) roda em todo push e PR: ruff, `alembic check` (migrations em dia
com os models), pytest com Postgres 16 e o papel sem BYPASSRLS, eslint, Vitest, build do frontend e da imagem Docker.

```bash
docker compose exec api pytest          # usa o banco sonand_test (criado pelo docker/db-init)
docker compose exec api ruff check .
cd frontend && npm test && npm run lint
```

## Acesso e perfis

- **Empresas:** os usuários entram com e-mail e senha (definida por link de convite) ou com Microsoft,
  quando a empresa tem o diretório vinculado. O admin da empresa convida usuários e gera links de
  redefinição de senha em **Administração › Usuários**. Após 5 senhas erradas, o acesso fica bloqueado por 15 minutos.
- **Microsoft:** app registration multi-tenant da Sonand, e cada empresa informa o seu Tenant ID no console.
  App roles `ti`/`admin` do token têm precedência sobre o perfil salvo. Passo a passo em [`docs/DEPLOY.md`](docs/DEPLOY.md#5-login-microsoft-opcional-por-empresa).
- **Minha conta** (menu do usuário): troca de senha e "Sair de todos os dispositivos". Trocar ou redefinir a
  senha e desativar o usuário encerram as sessões abertas (versão da sessão no token, `users.session_version`).
- **Licenças:** cada empresa contrata N usuários + 1 administrador incluso (definido no console, coluna "Usuários").
  Ativos e convites pendentes ocupam vaga; desativar libera. Com o plano cheio, convites, reativações e o 1º login
  Microsoft de alguém novo são recusados. O admin da empresa vê o uso em **Administração › Usuários**.
- **Console Sonand:** operadores (`platform_users`) criados com `python -m app.platform_admin email "Nome"`.

## Regras do módulo Tickets

| De | Para (TI/admin) |
|---|---|
| Aberto | Em andamento, Aguardando usuário, Resolvido, Fechado |
| Em andamento | Aguardando usuário, Resolvido, Fechado |
| Aguardando usuário | Em andamento, Resolvido, Fechado |
| Resolvido | Fechado, **Aberto (reabrir)** |
| Fechado | — |

- O solicitante pode **reabrir** um chamado Resolvido.
- Quando o solicitante responde um chamado *Aguardando usuário*, ele volta automaticamente para *Em andamento*.
- Chamado Fechado não aceita mensagens.
- Mudanças de status, responsável, prioridade e categoria geram eventos em `ticket_events` (auditoria), exibidos na linha do tempo.
- Notas internas (e seus anexos) só aparecem para TI/admin — o filtro é feito no backend.
- Anexos: PNG, JPG, GIF, WEBP e PDF até 10 MB; o tipo é detectado pelo conteúdo do arquivo, não pela extensão.
  Storage em `backend/app/core/storage.py`: `local` (disco) ou `s3` (AWS S3 ou Google Cloud Storage via API S3).
- Busca: título, descrição ou número (`SON-0012`, `12`).

## SLA e métricas

- Admin configura em **Administração › SLA**: prazos por prioridade (horas úteis), expediente, dias úteis, feriados ou 24x7.
- O relógio pausa em *Aguardando usuário* e *Resolvido*. Chamados criados antes do SLA aparecem como "Sem SLA".
- Painel da TI: contador de SLA estourado, filtro "SLA: estourado / vence em breve" e ordenação por prazo.
- **Tickets › Métricas**: por operador — 1ªs respostas, resolvidos, tempos médios, % no SLA, reabertos, fila e estourados.
