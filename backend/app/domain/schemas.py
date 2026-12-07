"""Modelos Pydantic v2 de entrada/saída entre camadas e endpoints REST."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.config.constants import CRON_TIME_PATTERN, PERFORMED_BY_NAME_MAX_LENGTH
from app.domain.enums import (
    AuthorizationType,
    BatchRunStatus,
    EmailDispatchStatus,
    EnvironmentMode,
    OperationalStatus,
    SyncStatus,
    TmsIntegrationMode,
    TriggerType,
    UserRole,
    WritebackFailureState,
    WritebackStatus,
)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    microsoft_oid: str
    email: str
    name: str
    role: UserRole
    active: bool
    last_login_at: datetime | None = None
    created_at: datetime


class UserCreateOrUpdate(BaseModel):
    email: str
    name: str
    role: UserRole
    active: bool = True


class UserRoleUpdate(BaseModel):
    role: UserRole | None = None
    active: bool | None = None


class AuthSessionInfo(BaseModel):
    authenticated: bool
    user: UserRead | None = None
    csrf_token: str | None = None
    environment_mode: EnvironmentMode = EnvironmentMode.TEST
    salesforce_mode: str = "stub"
    dev_local_auth_enabled: bool = False


class DevLoginRequest(BaseModel):
    email: str
    name: str | None = None
    role: UserRole = UserRole.ADMIN


class OnboardingItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cnpj_normalized: str
    order_number: str
    product: str
    client_name: str
    partner_name: str | None = None
    tms_name: str | None = None
    responsible_name: str | None = None
    spreadsheet_status: str
    salesforce_account_id: str | None = None
    salesforce_contact_name: str | None = None
    salesforce_contact_email: str | None = None
    verdict: str
    operational_status: OperationalStatus
    applied_rule_code: str
    verdict_reason: str
    evidences: dict[str, Any] = Field(default_factory=dict)
    eligible_since: datetime | None = None
    deferred_for_date: date | None = None
    deferred_reason: str | None = None
    last_synced_at: datetime


class OnboardingSummaryCounts(BaseModel):
    ready_for_handoff: int = 0
    standby: int = 0
    manual_required: int = 0
    blocked: int = 0
    protected: int = 0
    finalized: int = 0
    dispatched: int = 0
    skipped: int = 0
    deferred_today: int = 0
    total: int = 0


class OnboardingListResponse(BaseModel):
    items: list[OnboardingItemRead]
    counts: OnboardingSummaryCounts
    excluded_tms: list[str] = Field(default_factory=list)


class DeferItemRequest(BaseModel):
    reason: str = Field(default="Descartado do lote atual para execução futura", max_length=300)
    target_date: date | None = None


class SyncRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trigger_type: TriggerType
    status: SyncStatus
    total_implantacao_rows: int
    total_volumetria_rows: int
    ready_count: int
    standby_count: int
    manual_required_count: int
    blocked_count: int
    skipped_count: int
    source_metadata: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    started_at: datetime
    finished_at: datetime | None = None


class BatchPreviewRequest(BaseModel):
    item_ids: list[UUID] = Field(min_length=1, max_length=500)
    authorization_type: AuthorizationType = AuthorizationType.STANDARD
    reason: str | None = Field(default=None, max_length=255)


class BatchPreviewItem(BaseModel):
    item_id: UUID
    cnpj_normalized: str
    order_number: str
    product: str
    client_name: str
    tms_name: str | None = None
    spreadsheet_status: str
    operational_status: OperationalStatus
    effective_recipient: str | None = None
    original_client_email: str | None = None
    email_subject: str
    email_html_preview: str
    warnings: list[str] = Field(default_factory=list)
    already_dispatched_in_prod: bool = False
    is_exception_item: bool = False


class BatchPreviewResponse(BaseModel):
    environment_mode: EnvironmentMode
    salesforce_mode: str
    total_selected: int
    valid_email_count: int
    missing_email_count: int
    exception_count: int
    already_dispatched_count: int
    items: list[BatchPreviewItem]


class BatchExecuteRequest(BaseModel):
    item_ids: list[UUID] = Field(min_length=1, max_length=500)
    authorization_type: AuthorizationType = AuthorizationType.STANDARD
    reason: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)
    allow_authorized_resend: bool = False
    # Obrigatório só no modo TESTE (homologação); em PRODUÇÃO o backend ignora e usa o usuário logado.
    performed_by_name: str | None = Field(default=None, max_length=PERFORMED_BY_NAME_MAX_LENGTH)


class DispatchResultItem(BaseModel):
    # Opcional: o disparo guarda o vínculo com o item da fila, que pode deixar de existir.
    item_id: UUID | None = None
    cnpj_normalized: str
    order_number: str
    product: str
    client_name: str
    email_status: EmailDispatchStatus
    writeback_status: WritebackStatus
    salesforce_message_id: str | None = None
    recipient_email: str
    error_message: str | None = None
    skipped_reason: str | None = None


class BatchExecuteResponse(BaseModel):
    batch_id: UUID
    environment_mode: EnvironmentMode
    total_items: int
    success_count: int
    partial_failure_count: int
    skipped_idempotent: int
    error_count: int
    results: list[DispatchResultItem]


class BatchProgressRead(BaseModel):
    """Andamento de um lote que roda em segundo plano; a tela consulta até status != RUNNING."""

    batch_id: UUID
    status: BatchRunStatus
    environment_mode: EnvironmentMode
    triggered_by_name: str | None = None
    total_items: int
    processed_count: int
    success_count: int
    partial_failure_count: int
    skipped_idempotent: int
    error_count: int
    failure_message: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    # Preenchido só quando o lote termina, para a consulta de progresso continuar leve.
    results: list[DispatchResultItem] = Field(default_factory=list)


class DispatchHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    batch_id: UUID
    cnpj_normalized: str
    order_number: str
    product: str
    client_name: str
    environment_mode: EnvironmentMode
    authorization_type: AuthorizationType
    authorization_reason: str | None = None
    previous_status: str
    target_status: str
    recipient_email: str
    original_client_email: str | None = None
    salesforce_message_id: str | None = None
    email_status: EmailDispatchStatus
    writeback_status: WritebackStatus
    writeback_attempts: int
    last_error: str | None = None
    sent_at: datetime | None = None
    created_at: datetime


class WritebackFailureRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dispatch_id: UUID
    cnpj_normalized: str
    order_number: str
    product: str
    target_status: str
    status: WritebackFailureState
    attempts: int
    last_http_status: int | None = None
    last_error: str
    retry_history: list[dict[str, Any]] = Field(default_factory=list)
    next_auto_retry_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class WritebackRetryBatchRequest(BaseModel):
    failure_ids: list[UUID] = Field(min_length=1, max_length=200)


class DailyReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    report_date: date
    trigger_type: TriggerType
    recipient_email: str
    cc_emails: list[str] = Field(default_factory=list)
    summary_metrics: dict[str, Any] = Field(default_factory=dict)
    report_payload: dict[str, Any] = Field(default_factory=dict)
    html_content: str
    delivery_status: EmailDispatchStatus
    graph_message_id: str | None = None
    error_message: str | None = None
    sent_at: datetime | None = None
    created_at: datetime


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    actor_user_id: UUID | None = None
    actor_name: str | None = None
    actor_email: str | None = None
    ip_address: str | None = None
    entity_type: str | None = None
    entity_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SystemSettingsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    environment_mode: EnvironmentMode
    test_recipient_email: str
    coordinator_email: str
    coordinator_cc_emails: list[str]
    sync_cron_time: str
    daily_report_cron_time: str
    writeback_cron_time: str
    target_finalized_status: str
    writeback_fill_handoff_date: bool
    max_batch_size: int
    email_subject_template: str
    email_body_template: str
    support_contact_info: dict[str, str]
    email_domain_blocklist: list[str]
    email_domain_allowlist: list[str]
    updated_at: datetime


class SystemSettingsUpdate(BaseModel):
    test_recipient_email: str | None = None
    coordinator_email: str | None = None
    coordinator_cc_emails: list[str] | None = None
    sync_cron_time: str | None = Field(default=None, pattern=CRON_TIME_PATTERN)
    daily_report_cron_time: str | None = Field(default=None, pattern=CRON_TIME_PATTERN)
    writeback_cron_time: str | None = Field(default=None, pattern=CRON_TIME_PATTERN)
    target_finalized_status: str | None = None
    writeback_fill_handoff_date: bool | None = None
    max_batch_size: int | None = Field(default=None, ge=1, le=500)
    # Limites brutos para recusar cedo; a validação completa fica em email_template_security.
    email_subject_template: str | None = Field(default=None, max_length=1_000)
    email_body_template: str | None = Field(default=None, max_length=100_000)
    support_contact_info: dict[str, str] | None = Field(default=None, max_length=10)
    email_domain_blocklist: list[str] | None = None
    email_domain_allowlist: list[str] | None = None


class EnvironmentSwitchRequest(BaseModel):
    environment_mode: EnvironmentMode
    confirmation_phrase: str


class TmsRegistryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    integration_mode: TmsIntegrationMode
    exclude_from_handoff: bool
    external_id: str | None = None
    active: bool
    notes: str | None = None
    item_count: int = 0
    ready_before_filter_count: int = 0


class TmsExclusionUpdateRequest(BaseModel):
    excluded_tms_names: list[str] = Field(default_factory=list)


class TmsCreateOrUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    integration_mode: TmsIntegrationMode = TmsIntegrationMode.INTEGRATED
    exclude_from_handoff: bool = False
    active: bool = True
    notes: str | None = None


class IntegrationHealthItem(BaseModel):
    name: str
    status: str  # OK | STUB | DEGRADED | ERROR
    detail: str
    mode: str | None = None


class HealthOverviewResponse(BaseModel):
    overall_status: str
    environment_mode: EnvironmentMode
    salesforce_mode: str
    spreadsheet_source: str
    integrations: list[IntegrationHealthItem]
    last_sync: SyncRunRead | None = None
    scheduler_jobs: list[dict[str, str]] = Field(default_factory=list)


class SpreadsheetWritebackStatus(BaseModel):
    pending_count: int
    scheduled_time: str
    next_run_at: str | None = None


class SpreadsheetWritebackRunResult(BaseModel):
    pending: int
    written: int
    failed: int
    error: str | None = None
