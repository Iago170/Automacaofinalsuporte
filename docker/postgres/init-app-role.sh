#!/bin/sh
# Inicialização do PostgreSQL (executado pela imagem oficial apenas com volume vazio).
#
# Por que .sh e não .sql: a senha da role da aplicação precisa vir de variável de
# ambiente (POSTGRES_APP_PASSWORD). Arquivos .sql de initdb não leem o ambiente,
# o que obrigava a deixar a senha fixa e versionada no repositório.
#
# Separação de privilégios:
#   - POSTGRES_USER (superusuário) só é usado pelo serviço "migrate" para DDL.
#   - tombamento_app (NOSUPERUSER) é a única credencial entregue ao backend: apenas DML.
#
# Sem "set -u": se o volume montado não preservar o bit de execução, o entrypoint da
# imagem faz "source" deste arquivo e a opção vazaria para o próprio entrypoint.
set -e

: "${POSTGRES_APP_PASSWORD:?POSTGRES_APP_PASSWORD deve ser definida para criar a role da aplicação}"

# format(%L) faz o quoting seguro da senha; \gexec executa o comando gerado.
psql -v ON_ERROR_STOP=1 \
     --username "$POSTGRES_USER" \
     --dbname "$POSTGRES_DB" \
     -v app_password="$POSTGRES_APP_PASSWORD" <<-'EOSQL'
	CREATE EXTENSION IF NOT EXISTS "pgcrypto";

	SELECT format(
	    'CREATE ROLE tombamento_app LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE',
	    :'app_password'
	)
	WHERE NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'tombamento_app')
	\gexec

	GRANT CONNECT ON DATABASE tombamento_suporte TO tombamento_app;
	GRANT USAGE ON SCHEMA public TO tombamento_app;
	-- Vale para tabelas criadas pelo superusuário via migrations (serviço "migrate").
	ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO tombamento_app;
	ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO tombamento_app;
EOSQL
