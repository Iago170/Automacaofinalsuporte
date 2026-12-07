"""Gatilho do banco: só ADMIN ou COORDENADOR ativo altera o modelo de e-mail ao cliente.

Por quê: a API já confere o perfil (rota e serviço). O gatilho é a última barreira, para que
um bug em outro caminho do código não consiga trocar o texto enviado aos clientes. Ele
confere, na tabela users, o perfil de quem está em updated_by_user_id na própria gravação.

Exceção única: enquanto ninguém editou as configurações (updated_by_user_id nulo antes e
depois), a subida da API pode atualizar o modelo padrão de fábrica.

A migração 0005 cria o mesmo gatilho no PostgreSQL de homologação/produção; este módulo
cobre bancos criados por create_all (desenvolvimento e testes).
"""

from __future__ import annotations

from sqlalchemy import Connection, Table, event, text

TRIGGER_NAME = "trg_system_settings_email_template_editor"
FUNCTION_NAME = "enforce_email_template_editor"
ERROR_MESSAGE = "Somente ADMIN ou COORDENADOR ativo pode alterar o modelo de e-mail ao cliente."

POSTGRES_FUNCTION_SQL = f"""
CREATE OR REPLACE FUNCTION {FUNCTION_NAME}() RETURNS trigger AS $$
BEGIN
    IF NEW.email_subject_template IS DISTINCT FROM OLD.email_subject_template
       OR NEW.email_body_template IS DISTINCT FROM OLD.email_body_template
       OR NEW.support_contact_info::text IS DISTINCT FROM OLD.support_contact_info::text THEN
        IF NEW.updated_by_user_id IS NULL AND OLD.updated_by_user_id IS NULL THEN
            RETURN NEW;
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM users u
            WHERE u.id = NEW.updated_by_user_id
              AND u.active
              AND u.role IN ('ADMIN', 'COORDENADOR')
        ) THEN
            RAISE EXCEPTION '{ERROR_MESSAGE}' USING ERRCODE = 'insufficient_privilege';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql
"""
POSTGRES_TRIGGER_SQL = f"""
CREATE TRIGGER {TRIGGER_NAME}
BEFORE UPDATE ON system_settings
FOR EACH ROW EXECUTE FUNCTION {FUNCTION_NAME}()
"""

SQLITE_TRIGGER_SQL = f"""
CREATE TRIGGER IF NOT EXISTS {TRIGGER_NAME}
BEFORE UPDATE ON system_settings
FOR EACH ROW
WHEN (
    NEW.email_subject_template IS NOT OLD.email_subject_template
    OR NEW.email_body_template IS NOT OLD.email_body_template
    OR NEW.support_contact_info IS NOT OLD.support_contact_info
)
AND NOT (NEW.updated_by_user_id IS NULL AND OLD.updated_by_user_id IS NULL)
AND NOT EXISTS (
    SELECT 1 FROM users u
    WHERE u.id = NEW.updated_by_user_id
      AND u.active = 1
      AND u.role IN ('ADMIN', 'COORDENADOR')
)
BEGIN
    SELECT RAISE(ABORT, '{ERROR_MESSAGE}');
END
"""


def install_email_template_guard(connection: Connection) -> None:
    """Cria o gatilho se ainda não existir (idempotente)."""
    dialect = connection.dialect.name
    if dialect == "sqlite":
        connection.execute(text(SQLITE_TRIGGER_SQL))
    elif dialect == "postgresql":
        exists = connection.execute(
            text("SELECT 1 FROM pg_trigger WHERE tgname = :name"), {"name": TRIGGER_NAME}
        ).first()
        if exists is None:
            connection.execute(text(POSTGRES_FUNCTION_SQL))
            connection.execute(text(POSTGRES_TRIGGER_SQL))


def register_email_template_guard(table: Table) -> None:
    @event.listens_for(table, "after_create")
    def _after_create(_target: Table, connection: Connection, **_kw: object) -> None:
        install_email_template_guard(connection)
