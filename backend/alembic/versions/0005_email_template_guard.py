"""Modelo de e-mail protegido no banco: limites de tamanho e só ADMIN/COORDENADOR altera.

Por quê: a API já valida o perfil e o conteúdo. O banco repete as regras para que nenhum
outro caminho do código (ou um bug futuro) troque o texto enviado aos clientes.
"""

from __future__ import annotations

from alembic import op

revision = "0005_email_template_guard"
down_revision = "0004_batch_background_status"
branch_labels = None
depends_on = None

TABLE = "system_settings"
TRIGGER_NAME = "trg_system_settings_email_template_editor"
FUNCTION_NAME = "enforce_email_template_editor"
ERROR_MESSAGE = "Somente ADMIN ou COORDENADOR ativo pode alterar o modelo de e-mail ao cliente."

# Cópia de app/repositories/email_template_guard.py: migrações não importam código da app,
# para continuarem reproduzíveis se o módulo mudar depois.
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


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        # SQLite (dev/testes) recebe as mesmas regras pelo create_all da aplicação.
        return
    op.create_check_constraint(
        "ck_system_settings_email_subject_length",
        TABLE,
        "length(email_subject_template) BETWEEN 1 AND 250",
    )
    op.create_check_constraint(
        "ck_system_settings_email_body_length",
        TABLE,
        "length(email_body_template) BETWEEN 1 AND 50000",
    )
    op.execute(POSTGRES_FUNCTION_SQL)
    op.execute(
        f"CREATE TRIGGER {TRIGGER_NAME} BEFORE UPDATE ON {TABLE} "
        f"FOR EACH ROW EXECUTE FUNCTION {FUNCTION_NAME}()"
    )


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(f"DROP TRIGGER IF EXISTS {TRIGGER_NAME} ON {TABLE}")
    op.execute(f"DROP FUNCTION IF EXISTS {FUNCTION_NAME}()")
    op.drop_constraint("ck_system_settings_email_body_length", TABLE, type_="check")
    op.drop_constraint("ck_system_settings_email_subject_length", TABLE, type_="check")
