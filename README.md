# Sonand — Plataforma central de TI

Central de TI **multiempresa**: a Sonand opera uma única instalação em nuvem e cada empresa cliente
acessa pelo seu subdomínio (`acme.sonand.com.br`), com usuários e dados isolados das demais.
A Sonand gerencia as empresas pelo console (`admin.sonand.com.br`).

Módulos: **Tickets**, **Estoque**, **Acessos** e **Contas a Pagar**.
Convenções e escopo: [`CLAUDE.md`](CLAUDE.md). Deploy em GCP/AWS: [`docs/DEPLOY.md`](docs/DEPLOY.md). Integração com outros sistemas (chaves de API, exemplos): [`docs/API.md`](docs/API.md).

## Subindo localmente (Docker)

Pré-requisito: Docker Desktop (no Windows, com WSL 2). No PowerShell, dentro da pasta do projeto:

```bash
copy .env.example .env      # Linux/macOS: cp .env.example .env
docker compose up -d        # sobe banco, API, frontend e Mailpit; migrations e seed rodam sozinhos
```

Na primeira vez o build leva alguns minutos. Acompanhe com `docker compose logs -f api`.
Para zerar tudo (apaga o banco local): `docker compose down -v`.

Em desenvolvimento, `*.localhost` resolve sozinho no navegador:

| Endereço | O que é |
|---|---|
| http://sonand.localhost:5173 | empresa **Sonand** (prefixo SON) |
| http://demo.localhost:5173 | empresa **Empresa Demo** (DEM) |
| http://admin.localhost:5173 | **Console Sonand**: `ops@sonand.example.com` |

Senha de todos os usuários do seed: `sonand-dev-123`. Com `DEV_LOGIN=true`, a tela de login também
lista os usuários para entrar com um clique. API: http://localhost:8000/docs.
E-mails enviados (convites, avisos de chamado) caem no **Mailpit**: http://localhost:8025.

### Roteiro de teste local

Tudo funciona sem nenhuma conta externa: as integrações começam em **modo simulado**
(`ACCESS_INTEGRATION=simulated`, `PAYABLES_INTEGRATION=simulated`).

1. **Tickets:** entre como *Ana Souza* e abra um chamado; entre como *Carla TI* e responda/resolva.
2. **Estoque:** como *Carla TI*, abra **Estoque** (o seed já traz 5 itens; o mouse está abaixo do mínimo).
   Abra um chamado "Pedido de equipamento" como *Ana* e dê saída do item pelo cartão **Estoque** no chamado.
3. **Acessos:** como *Admin Sonand*, veja **Acessos › Recursos** (portas e grupos de exemplo) e conceda um
   acesso. Desative um usuário em **Usuários**: os acessos dele são revogados. *Ana* vê os dela em **Acessos**.
4. **Contas a Pagar:** clique em **Ler e-mails** (traz 3 boletos de exemplo) ou **Importar PDF** com um boleto
   real. Confira os dados extraídos, aprove e registre o pagamento.
5. **Console:** http://admin.localhost:5173 cria empresas e define licenças; os dados de uma empresa nunca
   aparecem em outra (teste em http://demo.localhost:5173).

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

## Módulos além de Tickets

Os três ficam com a equipe de TI (perfis `ti` e `admin`); funcionários só veem **Meus acessos**.

- **Estoque:** itens com código (SKU), saldo e mínimo. O saldo só muda por movimentação (entrada, saída,
  ajuste de inventário), com histórico de quem fez. Saída nunca deixa saldo negativo e pode ser vinculada a um
  chamado de "Pedido de equipamento" (o chamado recebe uma nota interna com a entrega).
- **Acessos:** recursos são portas (equipamentos **Control iD**), grupos e licenças do **Microsoft 365**.
  Conceder e revogar passam pela integração; se ela falhar, o registro mostra o erro e o botão "Tentar de novo".
  Acesso temporário (visitantes, prestadores) cai sozinho na validade. Desativar um usuário revoga tudo o que ele
  tem. Concessões podem nascer de chamados "Acesso a sistema" / "Acesso físico". Senha dos equipamentos fica
  criptografada no banco e nunca volta pela API.
- **Contas a Pagar:** a Sonand lê a caixa de e-mail de contas da empresa (Microsoft 365) e importa boletos e
  faturas em PDF; também aceita upload de PDF e cadastro manual. Extrai fornecedor, CNPJ, valor, vencimento e
  linha digitável (conferida pelo dígito verificador). Fluxo: **A conferir → A pagar → Paga** (com estorno e
  cancelamento). Avisa vencidas e possíveis duplicatas (mesma linha digitável).

Ativar as integrações reais (Graph e Control iD): [`docs/DEPLOY.md`](docs/DEPLOY.md#6-integrações-acessos-e-contas-a-pagar).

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
