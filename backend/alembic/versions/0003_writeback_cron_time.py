"""Horário configurável da gravação diária em lote na planilha.

Por quê: a planilha de implantação é editada por mais de 10 pessoas. Gravar a cada envio
(baixar o arquivo inteiro, alterar e subir) conflitava com quem estava editando; a gravação
passa a rodar uma vez por dia, no horário escolhido em Configurações.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_writeback_cron_time"
down_revision = "0002_audit_logs_append_only"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "system_settings",
        sa.Column("writeback_cron_time", sa.String(5), nullable=False, server_default="19:00"),
    )


def downgrade() -> None:
    op.drop_column("system_settings", "writeback_cron_time")
