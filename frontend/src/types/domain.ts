export type UserRole = "ADMIN" | "COORDENADOR" | "OPERADOR" | "VISUALIZADOR";

export type EnvironmentMode = "TEST" | "PRODUCTION";

export type OperationalStatus =
  | "READY_FOR_HANDOFF"
  | "STANDBY"
  | "MANUAL_REQUIRED"
  | "BLOCKED"
  | "PROTECTED"
  | "FINALIZED"
  | "DISPATCHED"
  | "SKIPPED"
  | "ERROR";

export type AuthorizationType =
  | "STANDARD"
  | "OPERATOR_AUTHORIZED"
  | "COORDINATOR_AUTHORIZED"
  | "MANUAL_EXCEPTION";

export interface UserRead {
  id: string;
  microsoft_oid: string;
  email: string;
  name: string;
  role: UserRole;
  active: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface AuthSessionInfo {
  authenticated: boolean;
  user: UserRead | null;
  csrf_token: string | null;
  environment_mode: EnvironmentMode;
  salesforce_mode: string;
  dev_local_auth_enabled: boolean;
}

export interface OnboardingItem {
  id: string;
  cnpj_normalized: string;
  order_number: string;
  product: string;
  client_name: string;
  partner_name: string | null;
  tms_name: string | null;
  responsible_name: string | null;
  spreadsheet_status: string;
  salesforce_account_id: string | null;
  salesforce_contact_name: string | null;
  salesforce_contact_email: string | null;
  verdict: string;
  operational_status: OperationalStatus;
  applied_rule_code: string;
  verdict_reason: string;
  evidences: Record<string, unknown>;
  eligible_since: string | null;
  deferred_for_date: string | null;
  deferred_reason: string | null;
  last_synced_at: string;
}

export interface OnboardingSummaryCounts {
  ready_for_handoff: number;
  standby: number;
  manual_required: number;
  blocked: number;
  protected: number;
  finalized: number;
  dispatched: number;
  skipped: number;
  deferred_today: number;
  total: number;
}

export interface OnboardingListResponse {
  items: OnboardingItem[];
  counts: OnboardingSummaryCounts;
  excluded_tms: string[];
}

export interface TmsRegistryItem {
  id: string;
  name: string;
  integration_mode: "INTEGRATED" | "MANUAL" | "PENDING_HOMOLOGATION";
  exclude_from_handoff: boolean;
  external_id: string | null;
  active: boolean;
  notes: string | null;
  item_count: number;
  ready_before_filter_count: number;
}

export interface BatchPreviewItem {
  item_id: string;
  cnpj_normalized: string;
  order_number: string;
  product: string;
  client_name: string;
  tms_name: string | null;
  spreadsheet_status: string;
  operational_status: OperationalStatus;
  effective_recipient: string | null;
  original_client_email: string | null;
  email_subject: string;
  email_html_preview: string;
  warnings: string[];
  already_dispatched_in_prod: boolean;
  is_exception_item: boolean;
}

export interface BatchPreviewResponse {
  environment_mode: EnvironmentMode;
  salesforce_mode: string;
  total_selected: number;
  valid_email_count: number;
  missing_email_count: number;
  exception_count: number;
  already_dispatched_count: number;
  items: BatchPreviewItem[];
}

export interface DispatchResultItem {
  item_id: string | null;
  cnpj_normalized: string;
  order_number: string;
  product: string;
  client_name: string;
  email_status: "SENT" | "FAILED" | "SKIPPED";
  writeback_status: "PENDING" | "SUCCESS" | "FAILED" | "NOT_APPLICABLE";
  salesforce_message_id: string | null;
  recipient_email: string;
  error_message: string | null;
  skipped_reason: string | null;
}

export interface BatchExecuteResponse {
  batch_id: string;
  environment_mode: EnvironmentMode;
  total_items: number;
  success_count: number;
  partial_failure_count: number;
  skipped_idempotent: number;
  error_count: number;
  results: DispatchResultItem[];
}

export type BatchRunStatus = "RUNNING" | "COMPLETED" | "FAILED" | "INTERRUPTED";

/** Lote que roda em segundo plano no servidor; `results` só vem quando ele termina. */
export interface BatchProgress extends BatchExecuteResponse {
  status: BatchRunStatus;
  triggered_by_name: string | null;
  processed_count: number;
  failure_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface DispatchHistoryItem {
  id: string;
  batch_id: string;
  cnpj_normalized: string;
  order_number: string;
  product: string;
  client_name: string;
  environment_mode: EnvironmentMode;
  authorization_type: AuthorizationType;
  authorization_reason: string | null;
  previous_status: string;
  target_status: string;
  recipient_email: string;
  original_client_email: string | null;
  salesforce_message_id: string | null;
  email_status: "SENT" | "FAILED" | "SKIPPED";
  writeback_status: "PENDING" | "SUCCESS" | "FAILED" | "NOT_APPLICABLE";
  writeback_attempts: number;
  last_error: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface WritebackFailureItem {
  id: string;
  dispatch_id: string;
  cnpj_normalized: string;
  order_number: string;
  product: string;
  target_status: string;
  status: "OPEN" | "RESOLVED";
  attempts: number;
  last_http_status: number | null;
  last_error: string;
  retry_history: Array<Record<string, unknown>>;
  next_auto_retry_at: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface DailyReportItem {
  id: string;
  report_date: string;
  trigger_type: "SCHEDULED" | "MANUAL";
  recipient_email: string;
  cc_emails: string[];
  summary_metrics: Record<string, unknown>;
  html_content: string;
  delivery_status: "SENT" | "FAILED" | "SKIPPED";
  graph_message_id: string | null;
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  event_type: string;
  actor_name: string | null;
  actor_email: string | null;
  ip_address: string | null;
  entity_type: string | null;
  entity_id: string | null;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface SystemSettings {
  version: number;
  environment_mode: EnvironmentMode;
  test_recipient_email: string;
  coordinator_email: string;
  coordinator_cc_emails: string[];
  sync_cron_time: string;
  daily_report_cron_time: string;
  writeback_cron_time: string;
  target_finalized_status: string;
  writeback_fill_handoff_date: boolean;
  max_batch_size: number;
  email_subject_template: string;
  email_body_template: string;
  support_contact_info: Record<string, string>;
  email_domain_blocklist: string[];
  email_domain_allowlist: string[];
  updated_at: string;
}

export interface HealthOverview {
  overall_status: string;
  environment_mode: EnvironmentMode;
  salesforce_mode: string;
  spreadsheet_source: string;
  integrations: Array<{
    name: string;
    status: string;
    detail: string;
    mode: string | null;
  }>;
  last_sync: {
    id: string;
    status: string;
    total_implantacao_rows: number;
    total_volumetria_rows: number;
    ready_count: number;
    started_at: string;
    finished_at: string | null;
  } | null;
  scheduler_jobs: Array<{ id: string; next_run_time: string }>;
}

/** Gravação diária em lote na planilha de implantação. */
export interface SpreadsheetWritebackStatus {
  pending_count: number;
  scheduled_time: string;
  next_run_at: string | null;
}

export interface SpreadsheetWritebackRunResult {
  pending: number;
  written: number;
  failed: number;
  error: string | null;
}
