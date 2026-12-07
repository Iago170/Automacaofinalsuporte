"""Schema inicial completo do PostgreSQL para Tombamento Assistido."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("microsoft_oid", sa.String(128), nullable=False, unique=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("idx_user_sessions_expires_at", "user_sessions", ["expires_at"])

    op.create_table(
        "oidc_auth_states",
        sa.Column("state", sa.String(128), primary_key=True),
        sa.Column("nonce", sa.String(128), nullable=False),
        sa.Column("code_verifier", sa.String(255), nullable=False),
        sa.Column("redirect_to", sa.String(255), nullable=False, server_default="/"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trigger_type", sa.String(24), nullable=False),
        sa.Column("triggered_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("total_implantacao_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_volumetria_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ready_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("standby_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("manual_required_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("blocked_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_metadata", json_type, nullable=False, server_default="{}"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_sync_runs_started_at", "sync_runs", ["started_at"])

    op.create_table(
        "onboarding_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("cnpj_normalized", sa.String(14), nullable=False),
        sa.Column("order_number", sa.String(100), nullable=False),
        sa.Column("product", sa.String(80), nullable=False),
        sa.Column("client_name", sa.String(255), nullable=False),
        sa.Column("partner_name", sa.String(255), nullable=True),
        sa.Column("tms_name", sa.String(255), nullable=True),
        sa.Column("responsible_name", sa.String(255), nullable=True),
        sa.Column("spreadsheet_status", sa.String(160), nullable=False),
        sa.Column("salesforce_account_id", sa.String(64), nullable=True),
        sa.Column("salesforce_contact_name", sa.String(255), nullable=True),
        sa.Column("salesforce_contact_email", sa.String(255), nullable=True),
        sa.Column("verdict", sa.String(32), nullable=False),
        sa.Column("operational_status", sa.String(32), nullable=False),
        sa.Column("applied_rule_code", sa.String(100), nullable=False),
        sa.Column("verdict_reason", sa.Text(), nullable=False),
        sa.Column("evidences", json_type, nullable=False, server_default="{}"),
        sa.Column("eligible_since", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deferred_for_date", sa.Date(), nullable=True),
        sa.Column("deferred_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("deferred_reason", sa.Text(), nullable=True),
        sa.Column("last_sync_run_id", sa.Uuid(), sa.ForeignKey("sync_runs.id"), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("cnpj_normalized", "order_number", "product", name="uq_onboarding_items_key"),
    )
    op.create_index("idx_onboarding_items_op_status", "onboarding_items", ["operational_status"])
    op.create_index("idx_onboarding_items_verdict", "onboarding_items", ["verdict"])
    op.create_index("idx_onboarding_items_cnpj", "onboarding_items", ["cnpj_normalized"])
    op.create_index("idx_onboarding_items_deferred_date", "onboarding_items", ["deferred_for_date"])

    op.create_table(
        "dispatch_batches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("triggered_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("environment_mode", sa.String(16), nullable=False),
        sa.Column("authorization_type", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("total_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("partial_failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_idempotent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_dispatch_batches_started_at", "dispatch_batches", ["started_at"])

    op.create_table(
        "dispatches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("batch_id", sa.Uuid(), sa.ForeignKey("dispatch_batches.id"), nullable=False),
        sa.Column("onboarding_item_id", sa.Uuid(), sa.ForeignKey("onboarding_items.id"), nullable=True),
        sa.Column("cnpj_normalized", sa.String(14), nullable=False),
        sa.Column("order_number", sa.String(100), nullable=False),
        sa.Column("product", sa.String(80), nullable=False),
        sa.Column("client_name", sa.String(255), nullable=False),
        sa.Column("environment_mode", sa.String(16), nullable=False),
        sa.Column("authorization_type", sa.String(32), nullable=False),
        sa.Column("authorization_reason", sa.String(255), nullable=True),
        sa.Column("authorization_notes", sa.Text(), nullable=True),
        sa.Column("is_authorized_resend", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("previous_status", sa.String(160), nullable=False),
        sa.Column("target_status", sa.String(160), nullable=False),
        sa.Column("recipient_email", sa.String(255), nullable=False),
        sa.Column("original_client_email", sa.String(255), nullable=True),
        sa.Column("email_subject", sa.String(500), nullable=False),
        sa.Column("email_body_snapshot", sa.Text(), nullable=False),
        sa.Column("salesforce_message_id", sa.String(160), nullable=True),
        sa.Column("email_status", sa.String(24), nullable=False),
        sa.Column("writeback_status", sa.String(24), nullable=False),
        sa.Column("writeback_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("triggered_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("writeback_succeeded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_dispatches_batch_id", "dispatches", ["batch_id"])
    op.create_index("idx_dispatches_key", "dispatches", ["cnpj_normalized", "order_number", "product"])
    op.create_index("idx_dispatches_created_at", "dispatches", ["created_at"])
    op.create_index(
        "uq_dispatches_prod_idempotency",
        "dispatches",
        ["cnpj_normalized", "order_number", "product"],
        unique=True,
        postgresql_where=sa.text(
            "environment_mode = 'PRODUCTION' AND email_status = 'SENT' AND is_authorized_resend = FALSE"
        ),
        sqlite_where=sa.text(
            "environment_mode = 'PRODUCTION' AND email_status = 'SENT' AND is_authorized_resend = 0"
        ),
    )

    op.create_table(
        "writeback_failures",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("dispatch_id", sa.Uuid(), sa.ForeignKey("dispatches.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("cnpj_normalized", sa.String(14), nullable=False),
        sa.Column("order_number", sa.String(100), nullable=False),
        sa.Column("product", sa.String(80), nullable=False),
        sa.Column("target_status", sa.String(160), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_http_status", sa.Integer(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=False),
        sa.Column("retry_history", json_type, nullable=False, server_default="[]"),
        sa.Column("next_auto_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_writeback_failures_status", "writeback_failures", ["status"])

    op.create_table(
        "daily_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("trigger_type", sa.String(24), nullable=False),
        sa.Column("triggered_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("recipient_email", sa.String(255), nullable=False),
        sa.Column("cc_emails", json_type, nullable=False, server_default="[]"),
        sa.Column("summary_metrics", json_type, nullable=False, server_default="{}"),
        sa.Column("report_payload", json_type, nullable=False, server_default="{}"),
        sa.Column("html_content", sa.Text(), nullable=False),
        sa.Column("delivery_status", sa.String(24), nullable=False),
        sa.Column("graph_message_id", sa.String(255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_daily_reports_date", "daily_reports", ["report_date"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("actor_oid", sa.String(128), nullable=True),
        sa.Column("actor_name", sa.String(255), nullable=True),
        sa.Column("actor_email", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("entity_type", sa.String(64), nullable=True),
        sa.Column("entity_id", sa.String(128), nullable=True),
        sa.Column("payload", json_type, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("idx_audit_logs_event_type", "audit_logs", ["event_type"])
    op.create_index("idx_audit_logs_actor", "audit_logs", ["actor_user_id"])

    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("environment_mode", sa.String(16), nullable=False, server_default="TEST"),
        sa.Column("test_recipient_email", sa.String(255), nullable=False),
        sa.Column("coordinator_email", sa.String(255), nullable=False),
        sa.Column("coordinator_cc_emails", json_type, nullable=False, server_default="[]"),
        sa.Column("sync_cron_time", sa.String(5), nullable=False, server_default="07:15"),
        sa.Column("daily_report_cron_time", sa.String(5), nullable=False, server_default="18:00"),
        sa.Column("target_finalized_status", sa.String(160), nullable=False, server_default="Implantação finalizada"),
        sa.Column("writeback_fill_handoff_date", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("max_batch_size", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("email_subject_template", sa.String(500), nullable=False),
        sa.Column("email_body_template", sa.Text(), nullable=False),
        sa.Column("support_contact_info", json_type, nullable=False, server_default="{}"),
        sa.Column("email_domain_blocklist", json_type, nullable=False, server_default="[]"),
        sa.Column("email_domain_allowlist", json_type, nullable=False, server_default="[]"),
        sa.Column("rule_engine_params", json_type, nullable=False, server_default="{}"),
        sa.Column("updated_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "tms_registry",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False, unique=True),
        sa.Column("integration_mode", sa.String(32), nullable=False, server_default="INTEGRATED"),
        sa.Column("exclude_from_handoff", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("external_id", sa.String(128), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("tms_registry")
    op.drop_table("system_settings")
    op.drop_table("audit_logs")
    op.drop_table("daily_reports")
    op.drop_table("writeback_failures")
    op.drop_index("uq_dispatches_prod_idempotency", table_name="dispatches")
    op.drop_table("dispatches")
    op.drop_table("dispatch_batches")
    op.drop_table("onboarding_items")
    op.drop_table("sync_runs")
    op.drop_table("oidc_auth_states")
    op.drop_table("user_sessions")
    op.drop_table("users")
