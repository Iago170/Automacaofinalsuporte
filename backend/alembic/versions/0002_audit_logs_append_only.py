"""Trilha de auditoria append-only no nível do banco para a role da aplicação.

Por quê: os default privileges concedem UPDATE/DELETE em todas as tabelas para
tombamento_app. Sem este REVOKE, qualquer falha na API (ou credencial vazada da
aplicação) permitiria apagar ou reescrever a auditoria que deveria ser imutável.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0002_audit_logs_append_only"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

APP_ROLE = "tombamento_app"
AUDIT_TABLE = "audit_logs"


def _app_role_exists() -> bool:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        # SQLite (dev/testes) não tem roles nem GRANT/REVOKE.
        return False
    query = sa.text("SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = :role")
    return bind.execute(query, {"role": APP_ROLE}).first() is not None


def upgrade() -> None:
    if not _app_role_exists():
        return
    op.execute(f"REVOKE UPDATE, DELETE, TRUNCATE ON {AUDIT_TABLE} FROM {APP_ROLE}")


def downgrade() -> None:
    if not _app_role_exists():
        return
    op.execute(f"GRANT UPDATE, DELETE ON {AUDIT_TABLE} TO {APP_ROLE}")
