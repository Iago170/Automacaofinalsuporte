# Guia de Configuração, Integrações e Deploy em Produção

Este guia descreve passo a passo como configurar o **Microsoft Entra ID (SSO + SharePoint + Mail.Send)**, o **Salesforce Connected App**, o **PostgreSQL** e o deploy em produção do **Sistema de Automação Assistida de Tombamento para o Suporte**.

---

## 1. Microsoft Entra ID — App Registration Único ou Separado (SSO + Graph)

Você pode criar um **App Registration** dedicado para o sistema no **Portal do Azure → Microsoft Entra ID → App registrations → New registration**:
- **Nome:** `Automacao-Tombamento-Suporte`
- **Supported account types:** *Accounts in this organizational directory only (Single tenant)*
- **Redirect URI (Web):** `https://seu-dominio-interno.empresa.com.br/api/auth/callback` (em desenvolvimento local: `http://localhost:8000/api/auth/callback`).

Anote:
- `ENTRA_TENANT_ID` / `GRAPH_TENANT_ID` (Directory/Tenant ID)
- `ENTRA_CLIENT_ID` / `GRAPH_CLIENT_ID` (Application/Client ID)
- Crie um **Client Secret** em *Certificates & secrets* → `ENTRA_CLIENT_SECRET` / `GRAPH_CLIENT_SECRET`.

### 1.1. Permissões para Login Corporativo (SSO BFF / OIDC)
Em **API permissions → Add a permission → Microsoft Graph → Delegated permissions**:
- `openid`
- `profile`
- `email`
- `User.Read`

Em **Authentication → Implicit grant and hybrid flows**: mantenha desativado (o sistema usa **Authorization Code + PKCE S256** no backend, nunca expondo tokens ao browser).

### 1.2. Permissões para Planilhas no SharePoint (`Sites.Selected` — Menor Privilégio)
Em **API permissions → Microsoft Graph → Application permissions**:
- Adicione `Sites.Selected` (evite `Sites.ReadWrite.All` ou `Files.ReadWrite.All`).
- Clique em **Grant admin consent**.
- Conceda acesso de **Write** apenas ao site onde ficam `Implantações.xlsx` e `Relatório Volumetria Clientes.csv` via Graph Explorer ou PowerShell PnP (`POST /sites/{site-id}/permissions` com `"roles": ["write"]`).
- Preencha `GRAPH_SHAREPOINT_SITE_ID`, `GRAPH_SHAREPOINT_DRIVE_ID`, `GRAPH_IMPLANTACAO_FILE_PATH` e `GRAPH_VOLUMETRIA_FILE_PATH` no `.env`.

### 1.3. Permissões para Relatório Diário via E-mail (`Mail.Send` restrito)
Em **API permissions → Microsoft Graph → Application permissions**:
- Adicione `Mail.Send` e conceda *Admin consent*.
- **Obrigatório por segurança:** restrinja `Mail.Send` exclusivamente à caixa remetente configurada em `GRAPH_MAIL_SENDER_UPN` (ex.: `automacao-suporte@empresa.com.br`) usando **RBAC for Applications in Exchange Online** (ou *Application Access Policy*):

```powershell
Connect-ExchangeOnline
New-ServicePrincipal -AppId "<GRAPH_CLIENT_ID>" -ObjectId "<ENTERPRISE_APP_OBJECT_ID>"
New-ManagementScope -Name "TombamentoSenderOnly" -RecipientRestrictionFilter "PrimarySmtpAddress -eq 'automacao-suporte@empresa.com.br'"
New-ManagementRoleAssignment -App "<GRAPH_CLIENT_ID>" -Role "Application Mail.Send" -CustomResourceScope "TombamentoSenderOnly"
```

Configure no `.env`:
- `SPREADSHEET_SOURCE=graph`
- `GRAPH_MAIL_MODE=live`
- `GRAPH_MAIL_SENDER_UPN=automacao-suporte@empresa.com.br`

---

## 2. Salesforce API — Como Ativar quando Receber as Credenciais

O conector da API do Salesforce já está **100% pré-pronto** em:
- `backend/app/integrations/salesforce_auth.py` (OAuth2 `client_credentials` e `jwt_bearer` RS256)
- `backend/app/integrations/salesforce_client.py` (consulta SOQL em lote + envio via `actions/standard/emailSimple` + health check)

Enquanto as credenciais não estão disponíveis, o sistema opera com `SALESFORCE_MODE=stub` (exibindo aviso claro na barra superior). Assim que receber os acessos do Salesforce:

1. No Salesforce **Setup → App Manager → New Connected App** (ou *External Client App*):
   - Ative **OAuth Settings**.
   - Selecione os escopos `Manage user data via APIs (api)` e `Perform requests at any time (refresh_token, offline_access)`.
   - Para server-to-server sem usuário interativo, habilite **Enable Client Credentials Flow** (associando um usuário de integração com permissão de leitura em `Account`/`Contact` e envio de e-mail) **ou** configure **Use digital signatures** com certificado X.509 para `jwt_bearer`.
2. Verifique o nome API do campo de CNPJ na sua org (`Account.CNPJ__c` ou equivalente) e informe em `SALESFORCE_CNPJ_FIELD`.
3. Atualize o `.env`:
   ```env
   SALESFORCE_MODE=live
   SALESFORCE_AUTH_FLOW=client_credentials
   SALESFORCE_LOGIN_URL=https://login.salesforce.com
   SALESFORCE_INSTANCE_URL=https://sua-org.my.salesforce.com
   SALESFORCE_API_VERSION=v61.0
   SALESFORCE_CLIENT_ID=seu_consumer_key
   SALESFORCE_CLIENT_SECRET=seu_consumer_secret
   SALESFORCE_CNPJ_FIELD=CNPJ__c
   SALESFORCE_EMAIL_SENDER_ADDRESS=suporte@suaempresa.com.br
   ```
4. Reinicie o container/serviço do backend e confirme no painel que o status **Salesforce API** mudou de `STUB` para `OK`.

---

## 3. Banco de Dados PostgreSQL & Migrações

1. Crie um usuário dedicado **sem** privilégios de `SUPERUSER`:
   - Em Docker local, `docker/postgres/init-app-role.sh` cria a role `tombamento_app` com privilégios restritos (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) usando a senha de `POSTGRES_APP_PASSWORD`. O script só roda com volume vazio; se o volume já existir, crie a role manualmente ou recrie o volume.
   - Em produção, exija SSL na string de conexão:
     ```env
     DATABASE_URL=postgresql+psycopg://tombamento_app:SENHA_FORTE@db-host:5432/tombamento_suporte?sslmode=require
     DATABASE_SSL_MODE=require
     ```
   - Com `APP_ENV=production`, a API **não inicia** se `DATABASE_URL` usar uma role superusuário.
2. Execute as migrações versionadas com Alembic usando a credencial **dona do schema** (não a `tombamento_app`), em um passo separado do processo da API:
   ```bash
   cd backend
   DATABASE_URL=postgresql+psycopg://OWNER:SENHA@db-host:5432/tombamento_suporte?sslmode=require alembic upgrade head
   ```
   No compose isso é feito pelo serviço `migrate`. A migration `0002` remove `UPDATE/DELETE/TRUNCATE` da `tombamento_app` em `audit_logs` (auditoria append-only).
3. Não publique a porta do PostgreSQL na rede. No compose ela fica restrita a `127.0.0.1`.
4. Atrás de proxy reverso/ingress, defina `FORWARDED_ALLOW_IPS` com o IP do proxy. Sem isso, o rate limit e a auditoria registram o IP do proxy e não o do usuário.

---

## 4. Execução Local e Deploy com Docker Compose

### 4.1. Subindo via Docker Compose
```bash
cp .env.example .env
# Preencha SESSION_SECRET_KEY (>= 32 chars) e demais variáveis
docker compose up -d --build
```
- Frontend: `http://localhost:5173`
- Backend API / OpenAPI: `http://localhost:8000/docs`
- Liveness probe: `http://localhost:8000/api/health/live`

### 4.2. Checklist Obrigatório antes de Produção (`APP_ENV=production`)
O backend **bloqueia a inicialização** (`fail-fast`) se qualquer item abaixo estiver inseguro quando `APP_ENV=production`:
- [ ] `DEV_LOCAL_AUTH_ENABLED=false` (também obrigatório em `staging`/homologação: o backend não inicia com ele ligado fora de `development`)
- [ ] Backend acessível somente via proxy (nginx/ingress), nunca com a porta 8000 publicada na rede
- [ ] App Registration do Entra com **"Assignment required"** ligado, liberando só os grupos que usam o sistema
- [ ] `COOKIE_SECURE=true` (HTTPS obrigatório via reverse proxy/ingress)
- [ ] `SPREADSHEET_SOURCE=graph`
- [ ] `SESSION_SECRET_KEY` aleatória e forte (>= 32 caracteres)
- [ ] `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID` e `ENTRA_CLIENT_SECRET` configurados
- [ ] `DATABASE_URL` com `sslmode=require` (ou `DATABASE_SSL_MODE=require`)
- [ ] `INITIAL_ADMIN_EMAIL` configurado com o e-mail corporativo do primeiro administrador
- [ ] Somente após validar envios em `MODO HOMOLOGAÇÃO (TESTE)`, um `ADMIN` alterna para `PRODUÇÃO` no painel digitando `ATIVAR PRODUCAO`.
