"""Lote de disparo em segundo plano: situação do lote e um lote por vez.

Por quê: um lote de 100+ itens leva minutos (uma chamada ao Salesforce por item). Rodando
dentro da requisição, o proxy cortava a conexão e o operador via erro com o lote ainda
enviando. O lote passa a rodar em segundo plano e a tela acompanha pelo status gravado aqui.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_batch_background_status"
down_revision = "0003_writeback_cron_time"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Lotes antigos rodaram dentro da requisição e já terminaram.
    op.add_column(
        "dispatch_batches",
        sa.Column("status", sa.String(16), nullable=False, server_default="COMPLETED"),
    )
    op.add_column("dispatch_batches", sa.Column("failure_message", sa.Text(), nullable=True))
    op.create_index(
        "uq_dispatch_batches_single_running",
        "dispatch_batches",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'RUNNING'"),
        sqlite_where=sa.text("status = 'RUNNING'"),
    )


def downgrade() -> None:
    op.drop_index("uq_dispatch_batches_single_running", table_name="dispatch_batches")
    op.drop_column("dispatch_batches", "failure_message")
    op.drop_column("dispatch_batches", "status")
