# Sonand — Plataforma central de TI

Plataforma interna da TI. Módulo atual: **Tickets**. Estoque, Acessos e Contas a Pagar aparecem no menu como "Em breve".
Convenções e escopo: veja [`CLAUDE.md`](CLAUDE.md).

## Subindo localmente (Docker)

```bash
cp .env.example .env
docker compose up -d
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed   # usuários de exemplo para o login simulado
```

- Web: http://localhost:5173 · API: http://localhost:8000/docs
- Com `AUTH_MODE=dev`, a tela de login lista os usuários do seed (funcionário, TI, admin).

### Sem Docker

```bash
# backend (Python 3.12 + Postgres 16 rodando)
cd backend
uv venv && uv pip install -e ".[dev]"
export DATABASE_URL=postgresql+asyncpg://sonand:sonand@localhost:5432/sonand UPLOAD_DIR=./data/uploads
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload

# frontend
cd frontend && npm install && npm run dev
```

## Testes e lint

```bash
docker compose exec api pytest          # usa o banco sonand_test (criado pelo docker/db-init)
docker compose exec api ruff check .
cd frontend && npm test && npm run lint
```

## Login com Microsoft Entra ID (`AUTH_MODE=oidc`)

1. Crie um *App registration* com plataforma **SPA** e redirect URI = URL do frontend.
2. Em *Expose an API*, crie o escopo `access_as_user` (ex.: `api://<client-id>/access_as_user`).
3. Em *App roles*, crie os papéis `ti` e `admin` e atribua aos usuários/grupos em *Enterprise applications*.
4. Preencha no `.env`: `OIDC_TENANT_ID`, `OIDC_CLIENT_ID`, `OIDC_API_SCOPE`, `OIDC_AUDIENCE` (normalmente `api://<client-id>`).

Regra de perfil: se o token tiver app role `admin`/`ti`, ela vale; sem role, vale o perfil salvo no banco (padrão: funcionário).
`BOOTSTRAP_ADMIN_EMAILS` promove e-mails a admin no primeiro login. `AUTH_MODE=dev` é recusado com `APP_ENV=production`.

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
  Storage em `backend/app/core/storage.py` (`LocalStorage`); para S3/Blob, implemente `Storage` e troque `get_storage()`.
- Busca: título, descrição ou número (`SON-0012`, `12`).

## SLA e métricas

- Admin configura em **Administração › SLA**: prazos por prioridade (horas úteis), expediente, dias úteis, feriados ou 24x7.
- O relógio pausa em *Aguardando usuário* e *Resolvido*. Chamados criados antes do SLA aparecem como "Sem SLA".
- Painel da TI: contador de SLA estourado, filtro "SLA: estourado / vence em breve" e ordenação por prazo.
- **Tickets › Métricas**: por operador — 1ªs respostas, resolvidos, tempos médios, % no SLA, reabertos, fila e estourados.
