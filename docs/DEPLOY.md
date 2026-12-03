# Deploy em nuvem (GCP ou AWS)

A Sonand roda como **uma imagem Docker** (API FastAPI + frontend compilado) e um
**PostgreSQL 16** gerenciado. Todas as empresas compartilham a mesma instalação e o
mesmo banco. O isolamento é feito pelo banco (Row-Level Security), não só pelo código.

```
              *.sonand.com.br  (DNS curinga + certificado curinga)
                        │
                Load balancer HTTPS
                        │
          ┌─────────────┴─────────────┐
          │ container sonand (N réplicas) │  ← Dockerfile da raiz
          └─────────────┬─────────────┘
       Postgres 16 (RLS)        Bucket de anexos (S3 / GCS)
```

- `acme.sonand.com.br` → empresa **acme** (usuários, chamados e anexos dela).
- `admin.sonand.com.br` → **Console Sonand**: cria, edita e suspende empresas. O console
  não acessa os chamados das empresas.

## 1. Banco

PostgreSQL 16: Cloud SQL (GCP) ou RDS/Aurora (AWS). Crie **dois papéis**:

```sql
-- dono das tabelas: roda as migrations
CREATE ROLE sonand LOGIN PASSWORD '...';
CREATE DATABASE sonand OWNER sonand;
-- usado pela API: NÃO pode ser dono das tabelas nem ter BYPASSRLS
CREATE ROLE sonand_app LOGIN PASSWORD '...' NOBYPASSRLS;
GRANT CONNECT ON DATABASE sonand TO sonand_app;
```

> No Cloud SQL e no RDS, o usuário administrador padrão (`postgres`) tem privilégios
> que podem ignorar o RLS. **Nunca** use esse usuário na `DATABASE_URL`.

Crie o `sonand_app` **antes** da primeira migration. A migration `0003` concede a ele
acesso às tabelas e configura os privilégios padrão para as tabelas futuras.

## 2. Bucket de anexos

| | AWS | GCP |
|---|---|---|
| Bucket | S3, privado, criptografia padrão | Cloud Storage, privado, *uniform access* |
| Variáveis | `STORAGE_BACKEND=s3`, `S3_BUCKET`, `S3_REGION` | Os mesmos, mais `S3_ENDPOINT_URL=https://storage.googleapis.com` |
| Credencial | IAM role do serviço (sem chave) | Chave HMAC de uma service account (`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`) |

Os arquivos ficam em `t<id-da-empresa>/tickets/<id-do-chamado>/...`. O download passa
sempre pela API, que confere a empresa e a permissão. O bucket nunca é público.

## 3. Variáveis e segredos

Guarde os segredos no Secret Manager (GCP) ou no Secrets Manager / SSM (AWS) e injete-os
como variáveis de ambiente:

| Variável | Valor |
|---|---|
| `APP_ENV` | `production` (já vem na imagem) |
| `SECRET_KEY` | segredo aleatório de 32 caracteres ou mais (`openssl rand -hex 32`) |
| `DATABASE_URL` | `postgresql+asyncpg://sonand_app:...@host/sonand` |
| `MIGRATIONS_DATABASE_URL` | `postgresql+asyncpg://sonand:...@host/sonand` (só no job de migration) |
| `BASE_DOMAIN` | `sonand.com.br` |
| `STORAGE_BACKEND`, `S3_*` | ver item 2 |
| `MS_CLIENT_ID`, `MS_API_SCOPE` | opcional, ver item 5 |
| `MS_CLIENT_SECRET` | segredo do app, para as integrações do item 6 |
| `ACCESS_INTEGRATION`, `PAYABLES_INTEGRATION` | `simulated` (padrão) ou `live`, ver item 6 |
| `DATA_ENCRYPTION_KEY` | chave Fernet dos segredos no banco (senha dos equipamentos); gere uma e guarde no cofre |

A aplicação **não sobe** com `APP_ENV=production` se `DEV_LOGIN` ou
`ALLOW_TENANT_HEADER` estiverem ligados, ou se `SECRET_KEY` for fraco.

## 4. Imagem, migrations e serviço

```bash
docker build -t sonand .
```

- **GCP:** envie a imagem ao Artifact Registry e rode no **Cloud Run**, conectado ao Cloud
  SQL. As migrations rodam num **Cloud Run Job** com o comando `alembic upgrade head`.
- **AWS:** envie ao ECR e rode no **ECS Fargate** ou no **App Runner**. As migrations rodam
  numa task avulsa com `alembic upgrade head`.

O container escuta em `$PORT` (padrão 8000) e responde `/api/health`. Ele confia nos
cabeçalhos `X-Forwarded-*` do load balancer.

**DNS e HTTPS:** crie um registro curinga `*.sonand.com.br` apontando para o load
balancer, com certificado curinga:

- GCP: Certificate Manager com autorização DNS.
- AWS: ACM com validação DNS.

### Primeiro acesso

```bash
# no job/task de migration, com MIGRATIONS_DATABASE_URL:
alembic upgrade head
python -m app.platform_admin voce@sonand.com.br "Seu Nome"   # pede a senha
```

Depois, em `https://admin.sonand.com.br`:

1. Entre no console e clique em **Nova empresa**.
2. Envie o link de convite gerado ao administrador da empresa.
3. O administrador define a senha e convida o restante da equipe pela tela **Usuários**.

## 5. Login Microsoft (opcional, por empresa)

1. Crie **um** *App registration* da Sonand com *Supported account types* =
   **Accounts in any organizational directory (multitenant)**.
2. Configure a plataforma **SPA** com redirect URIs. O Entra não aceita curinga no
   subdomínio, então cadastre cada empresa: `https://acme.sonand.com.br`.
3. Em *Expose an API*, crie o escopo `access_as_user` e preencha `MS_CLIENT_ID` e
   `MS_API_SCOPE=api://<client-id>/access_as_user`.
4. Opcional: crie *App roles* `ti` e `admin`. O admin de cada cliente atribui os papéis
   no próprio Entra.
5. No console, informe o **ID do diretório** (Tenant ID) da empresa. A partir daí, o
   botão "Entrar com Microsoft" aparece para ela.
6. O administrador do cliente concede o consentimento ao app no primeiro acesso.

O backend só aceita tokens cujo diretório (`tid`) seja o vinculado à empresa daquele
subdomínio. A conta Microsoft de uma empresa não entra em outra.

## 6. Integrações (Acessos e Contas a Pagar)

Começam em `simulated`: tudo é registrado, mas nada sai da Sonand. Para ligar:

**Microsoft 365 (grupos, licenças e caixa de contas).** Use o mesmo app registration do item 5:

1. Em *Certificates & secrets*, crie um *client secret* e guarde em `MS_CLIENT_SECRET`.
2. Em *API permissions › Microsoft Graph › Application permissions*, adicione
   `GroupMember.ReadWrite.All`, `User.ReadWrite.All` (licenças), `User.Read.All` e, para Contas a Pagar,
   `Mail.Read`.
3. O admin de cada cliente concede consentimento de administrador para o app no próprio Entra
   (`https://login.microsoftonline.com/<tenant-id>/adminconsent?client_id=<client-id>`).
4. Recomendado: limite o `Mail.Read` à caixa de contas com uma *Application Access Policy* do Exchange
   (`New-ApplicationAccessPolicy -AccessRight RestrictAccess ...`).
5. Defina `ACCESS_INTEGRATION=live` e/ou `PAYABLES_INTEGRATION=live`. A empresa precisa ter o Tenant ID
   informado no console. No módulo Contas, o admin da empresa cadastra a caixa (ex.: `financeiro@empresa.com.br`)
   e liga a leitura automática (a cada `PAYABLES_SYNC_MINUTES`).

Os grupos e licenças são cadastrados com o *Object ID* do grupo e o *SKU ID* da licença (Entra › Grupos;
`GET /subscribedSkus`). O usuário é localizado no Microsoft 365 pelo e-mail cadastrado na Sonand.

**Control iD (portas).** A API fala direto com o equipamento (`login.fcgi`, `create_objects.fcgi`…), então
ele precisa estar alcançável a partir da API: rode a Sonand na rede do cliente, ou use VPN/túnel até o
equipamento. Cada porta é cadastrada com o endereço, login e senha do equipamento e o número da **regra de
acesso** que libera aquela porta. O usuário é criado no equipamento com o mesmo id da Sonand; o cadastro de
cartão ou biometria continua sendo feito no próprio equipamento.

As varreduras periódicas (acessos vencidos e leitura das caixas) rodam dentro do processo da API. Com mais de
uma instância, deixe-as ligadas em só uma (`ACCESS_EXPIRY_SWEEP_MINUTES=0` e `PAYABLES_SYNC_MINUTES=0` nas demais).

## Como o isolamento funciona

1. A empresa é identificada pelo subdomínio (`Host`). O token de sessão carrega o id da
   empresa e é recusado em outro subdomínio.
2. Cada requisição abre uma transação com `SET app.tenant_id = <empresa>`.
3. Toda tabela com dados de empresa tem `tenant_id` e uma política RLS que filtra e
   bloqueia gravações de outra empresa. Uma consulta sem `WHERE tenant_id` ainda assim só
   vê a empresa atual. Sem empresa definida, o banco devolve nada.
4. As chaves dos anexos têm o prefixo da empresa, e o download passa pela checagem do chamado.

Testes: `backend/tests/test_isolation.py` e `test_platform.py`.
