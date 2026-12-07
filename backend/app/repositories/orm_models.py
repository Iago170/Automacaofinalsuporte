"""Modelos ORM SQLAlchemy 2.0 mapeando todas as tabelas do PostgreSQL."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.repositories.email_template_guard import register_email_template_guard

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    microsoft_oid: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class UserSessionModel(Base):
    __tablename__ = "user_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class OidcAuthStateModel(Base):
    __tablename__ = "oidc_auth_states"

    state: Mapped[str] = mapped_column(String(128), primary_key=True)
    nonce: Mapped[str] = mapped_column(String(128), nullable=False)
    code_verifier: Mapped[str] = mapped_column(String(255), nullable=False)
    redirect_to: Mapped[str] = mapped_column(String(255), nullable=False, default="/")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class SyncRunModel(Base):
    __tablename__ = "sync_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trigger_type: Mapped[str] = mapped_column(String(24), nullable=False)
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    total_implantacao_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_volumetria_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ready_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    standby_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    manual_required_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blocked_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_metadata: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OnboardingItemModel(Base):
    __tablename__ = "onboarding_items"
    __table_args__ = (
        UniqueConstraint("cnpj_normalized", "order_number", "product", name="uq_onboarding_items_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cnpj_normalized: Mapped[str] = mapped_column(String(14), nullable=False, index=True)
    order_number: Mapped[str] = mapped_column(String(100), nullable=False)
    product: Mapped[str] = mapped_column(String(80), nullable=False)
    client_name: Mapped[str] = mapped_column(String(255), nullable=False)
    partner_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tms_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    responsible_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    spreadsheet_status: Mapped[str] = mapped_column(String(160), nullable=False)
    salesforce_account_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    salesforce_contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    salesforce_contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    operational_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    applied_rule_code: Mapped[str] = mapped_column(String(100), nullable=False)
    verdict_reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidences: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    eligible_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deferred_for_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    deferred_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    deferred_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_sync_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sync_runs.id"), nullable=True
    )
    last_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class DispatchBatchModel(Base):
    __tablename__ = "dispatch_batches"
    __table_args__ = (
        # Um lote por vez: o banco recusa um segundo lote RUNNING, inclusive quando dois
        # pedidos chegam ao mesmo tempo. Impede que o mesmo item entre em dois lotes paralelos.
        Index(
            "uq_dispatch_batches_single_running",
            "status",
            unique=True,
            postgresql_where=text("status = 'RUNNING'"),
            sqlite_where=text("status = 'RUNNING'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    triggered_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    environment_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    authorization_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    partial_failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_idempotent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="RUNNING")
    failure_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DispatchModel(Base):
    __tablename__ = "dispatches"
    __table_args__ = (
        Index(
            "uq_dispatches_prod_idempotency",
            "cnpj_normalized",
            "order_number",
            "product",
            unique=True,
            postgresql_where=text(
                "environment_mode = 'PRODUCTION' AND email_status = 'SENT' AND is_authorized_resend = FALSE"
            ),
            sqlite_where=text(
                "environment_mode = 'PRODUCTION' AND email_status = 'SENT' AND is_authorized_resend = 0"
            ),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dispatch_batches.id"), nullable=False, index=True
    )
    onboarding_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("onboarding_items.id"), nullable=True
    )
    cnpj_normalized: Mapped[str] = mapped_column(String(14), nullable=False)
    order_number: Mapped[str] = mapped_column(String(100), nullable=False)
    product: Mapped[str] = mapped_column(String(80), nullable=False)
    client_name: Mapped[str] = mapped_column(String(255), nullable=False)
    environment_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    authorization_type: Mapped[str] = mapped_column(String(32), nullable=False)
    authorization_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    authorization_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_authorized_resend: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    previous_status: Mapped[str] = mapped_column(String(160), nullable=False)
    target_status: Mapped[str] = mapped_column(String(160), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    original_client_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_subject: Mapped[str] = mapped_column(String(500), nullable=False)
    email_body_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    salesforce_message_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    email_status: Mapped[str] = mapped_column(String(24), nullable=False)
    writeback_status: Mapped[str] = mapped_column(String(24), nullable=False)
    writeback_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    triggered_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    writeback_succeeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class WritebackFailureModel(Base):
    __tablename__ = "writeback_failures"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dispatch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dispatches.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    cnpj_normalized: Mapped[str] = mapped_column(String(14), nullable=False)
    order_number: Mapped[str] = mapped_column(String(100), nullable=False)
    product: Mapped[str] = mapped_column(String(80), nullable=False)
    target_status: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error: Mapped[str] = mapped_column(Text, nullable=False)
    retry_history: Mapped[list[dict[str, Any]]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    next_auto_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class DailyReportModel(Base):
    __tablename__ = "daily_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    trigger_type: Mapped[str] = mapped_column(String(24), nullable=False)
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    cc_emails: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    summary_metrics: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    report_payload: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    html_content: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(24), nullable=False)
    graph_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class AuditLogModel(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True
    )
    actor_oid: Mapped[str | None] = mapped_column(String(128), nullable=True)
    actor_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class SystemSettingsModel(Base):
    __tablename__ = "system_settings"
    # Mesmos limites de email_template_security, repetidos no banco (migração 0005).
    __table_args__ = (
        CheckConstraint(
            "length(email_subject_template) BETWEEN 1 AND 250",
            name="ck_system_settings_email_subject_length",
        ),
        CheckConstraint(
            "length(email_body_template) BETWEEN 1 AND 50000",
            name="ck_system_settings_email_body_length",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    environment_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="TEST")
    test_recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    coordinator_email: Mapped[str] = mapped_column(String(255), nullable=False)
    coordinator_cc_emails: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    sync_cron_time: Mapped[str] = mapped_column(String(5), nullable=False, default="07:15")
    daily_report_cron_time: Mapped[str] = mapped_column(String(5), nullable=False, default="18:00")
    writeback_cron_time: Mapped[str] = mapped_column(
        String(5), nullable=False, default="19:00", server_default="19:00"
    )
    target_finalized_status: Mapped[str] = mapped_column(String(160), nullable=False, default="Implantação finalizada")
    writeback_fill_handoff_date: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_batch_size: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    email_subject_template: Mapped[str] = mapped_column(String(500), nullable=False)
    email_body_template: Mapped[str] = mapped_column(Text, nullable=False)
    support_contact_info: Mapped[dict[str, str]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    email_domain_blocklist: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    email_domain_allowlist: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    rule_engine_params: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class TmsRegistryModel(Base):
    __tablename__ = "tms_registry"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    integration_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="INTEGRATED")
    exclude_from_handoff: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


register_email_template_guard(Base.metadata.tables[SystemSettingsModel.__tablename__])
