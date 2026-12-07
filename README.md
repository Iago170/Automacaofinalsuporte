# Tombamento Assistido

Ferramenta interna da NDD para a passagem de clientes da **implantação** para o **suporte** (o "tombamento").
O sistema lê a planilha de implantação e o relatório de volumetria, confirma no Salesforce o contato
de cada cliente, classifica cada pedido (pronto, bloqueado, só manual, protegido…) e monta o e-mail de
boas-vindas. **Nenhum e-mail sai sem uma pessoa confirmar o lote.**

- Contexto de produto, usuários e princípios: [PRODUCT.md](PRODUCT.md)
- Sistema visual da interface: [DESIGN.md](DESIGN.md)
- Configuração do Entra ID, Salesforce, PostgreSQL e deploy: [docs/GUIA_CONFIGURACAO_DEPLOY.md](docs/GUIA_CONFIGURACAO_DEPLOY.md)

## Stack

| Parte | Tecnologia |
|---|---|
| Backend | Python 3.12+ · FastAPI · SQLAlchemy 2 · Alembic · APScheduler · openpyxl |
| Frontend | React 19 · TypeScript · Vite · Tailwind CSS 4 · Tiptap (editor do e-mail) |
| Banco | PostgreSQL 16 (produção) · SQLite (desenvolvimento local e testes) |
| Integrações | Microsoft Entra ID (login) · Microsoft Graph (SharePoint e e-mail) · Salesforce |

## Rodar localmente

Pré-requisitos: Python 3.12 ou mais novo e Node 22 ou mais novo.

### 1. Configuração (`.env` na raiz do projeto)

```powershell
copy .env.example .env
```

Para desenvolver sem Entra ID, Salesforce nem SharePoint, ajuste no `.env`:

```ini
APP_ENV=development
DEV_LOCAL_AUTH_ENABLED=true          # login local sem senha; o backend recusa isso fora de development
DATABASE_URL=sqlite:///C:/caminho/do/projeto/data/dev.db
SPREADSHEET_SOURCE=local             # lê as planilhas da pasta planilhas/ (fora do Git)
SALESFORCE_MODE=stub                 # Salesforce simulado: nenhum e-mail sai de verdade
GRAPH_MAIL_MODE=log_only
SESSION_SECRET_KEY=<gere com: python -c "import secrets; print(secrets.token_urlsafe(48))">
```

Com SQLite, as tabelas são criadas na primeira subida da API. As planilhas reais ficam em `planilhas/`
(caminhos em `LOCAL_IMPLANTACAO_PATH` e `LOCAL_VOLUMETRIA_PATH`) e **nunca** vão para o Git.

### 2. Backend (porta 8000)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.lock
pip install --no-deps -e .
uvicorn app.main:app --reload --port 8000
```

Documentação da API: http://localhost:8000/docs (só fora de produção).

### 3. Frontend (porta 5173)

```powershell
cd frontend
npm ci
npm run dev
```

Abra http://localhost:5173. O Vite repassa `/api` para o backend na porta 8000.

### Alternativa: tudo no Docker (PostgreSQL)

```powershell
docker compose up -d --build
```

Exige `POSTGRES_ADMIN_PASSWORD` e `POSTGRES_APP_PASSWORD` no `.env`. O serviço `migrate` aplica as
migrações (`alembic upgrade head`) antes de o backend subir. Frontend em http://localhost:5173.

## Testes e verificações

Os mesmos comandos rodam no CI (GitHub Actions) a cada push e pull request; veja
[.github/workflows/ci.yml](.github/workflows/ci.yml).

```powershell
# backend (na pasta backend, com o .venv ativo)
pytest -q                          # testes
mypy app                           # tipos
ruff check app tests --select E9,F # erros reais de código

# frontend (na pasta frontend)
npm test                           # testes (vitest)
npm run build                      # checagem de tipos + build de produção
```

Os testes não usam rede nem o `.env`: Salesforce, SharePoint e e-mail são substituídos por versões
falsas em `backend/tests/conftest.py`, e cada teste usa um banco SQLite em memória.

## Estrutura

```
backend/app/
  api/            rotas HTTP, autenticação, CSRF e checagem de perfil (dependencies.py)
  services/       regras de negócio: sincronização, lote, gravação na planilha, e-mail, relatório
  rules/          motor de regras que classifica cada pedido (tombamento_engine.py)
  parsers/        leitura da planilha de implantação e do CSV de volumetria
  integrations/   Salesforce, Microsoft Graph, planilha local e gravação no Excel
  repositories/   acesso ao banco (SQLAlchemy) e modelos (orm_models.py)
  scheduler/      rotinas agendadas: sincronização, relatório diário, gravação, retentativas
  config/         variáveis de ambiente (settings.py) e constantes
backend/alembic/  migrações do PostgreSQL
backend/tests/    unit/ (regras isoladas) e integration/ (serviços, API e banco)

frontend/src/
  pages/          telas: Fila, Auditoria & problemas, Configurações, Login
  components/     componentes de interface (confirmação do lote, editor do e-mail…)
  hooks/          estado e chamadas de cada tela
  services/       chamadas à API
  config/         rótulos, abas da fila e constantes da interface
```

## Regras de negócio que não podem quebrar

| Regra | Onde fica |
|---|---|
| Nenhum envio automático: todo lote é confirmado por uma pessoa | `services/dispatch_service.py` |
| Mesmo **CNPJ + Pedido + Produto** não é tombado duas vezes em PRODUÇÃO (também por índice único no banco) | `dispatch_service.py`, `orm_models.py` |
| **Hypercare / Suporte Premium VIP** nunca são enviados nem alterados na planilha, nem como exceção | `batch_preview_service.py`, `excel_writeback.py` |
| **"- nddPay"** e bloqueados só entram como exceção, com motivo registrado na auditoria | `rules/tombamento_engine.py`, `BatchConfirmModal.tsx` |
| **TESTE (homologação):** e-mails vão para o endereço de teste e a planilha não muda. Trocar para PRODUÇÃO exige frase de confirmação e perfil ADMIN | `services/settings_service.py`, `email_renderer.py` |
| A planilha é gravada **uma vez por dia** no horário configurado (padrão 19h), não a cada envio | `services/spreadsheet_writeback_service.py` |
| Se a linha virou Hypercare/VIP entre o envio e a gravação, a gravação **não sobrescreve** e abre uma falha no painel | `integrations/excel_writeback.py` |
| Só **ADMIN e COORDENADOR** alteram o e-mail ao cliente: checado na rota, no serviço e por gatilho no banco | `settings_service.py`, `repositories/email_template_guard.py` |
| O HTML do e-mail passa por lista de tags e links permitidos ao salvar **e** a cada envio | `services/email_template_security.py` |

### Por que a gravação na planilha é diária

A planilha de implantação no SharePoint é editada por mais de dez pessoas ao longo do dia. Gravar a
cada envio (baixar o arquivo, alterar e subir de novo) causava bloqueios (HTTP 423) e risco de
sobrescrever o trabalho de alguém. Os envios de PRODUÇÃO ficam pendentes e uma rotina grava todos de
uma vez, no horário configurado; a coordenação também pode usar "Gravar na planilha agora".

### Testar a gravação na planilha com segurança

A gravação só acontece para envios de PRODUÇÃO. Para testá-la sem afetar clientes nem a planilha da equipe:

1. Aponte `GRAPH_IMPLANTACAO_FILE_PATH` para uma **cópia** da planilha numa pasta de teste.
2. Mantenha `SALESFORCE_MODE=stub` (nenhum e-mail sai de verdade).
3. Ative PRODUÇÃO no painel, tombe poucos clientes e use "Gravar na planilha agora".
4. Volte para TESTE ao terminar. Use um banco local, não o de produção.

## Dependências

As versões exatas ficam travadas em `backend/requirements.lock` (produção) e
`backend/requirements-dev.lock` (com as ferramentas de teste); o frontend usa `package-lock.json`.
Instale sempre por esses arquivos (`pip install -r …` e `npm ci`) para todos usarem as mesmas versões.

Para atualizar uma dependência do backend: mude o `pyproject.toml` se preciso e gere os locks de novo
com o [uv](https://docs.astral.sh/uv/):

```powershell
pip install uv
uv pip compile pyproject.toml --universal --python-version 3.12 -o requirements.lock
uv pip compile pyproject.toml --extra dev --universal --python-version 3.12 -o requirements-dev.lock
```

Depois rode os testes e confira o CI antes de levar para produção.
