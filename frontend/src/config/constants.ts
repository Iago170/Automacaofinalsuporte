import type {
  AuthorizationType,
  EnvironmentMode,
  OperationalStatus,
  UserRole,
} from "../types/domain";


export const PAGE_SIZE = 50;

export type StatusTabGroup = "primary" | "attention" | "other";

export const STATUS_FILTER_TABS: ReadonlyArray<{
  id: string;
  label: string;
  group: StatusTabGroup;
  description?: string;
}> = [
  {
    id: "READY_FOR_HANDOFF",
    label: "Prontos para tombar",
    group: "primary",
    description:
      "Emissão comprovada na volumetria para todos os produtos contratados. Selecione os clientes e envie o lote do dia.",
  },
  {
    id: "BLOCKED",
    label: "Bloqueados",
    group: "attention",
  },
  {
    id: "MANUAL_REQUIRED",
    label: "Só manual (nddPay)",
    group: "attention",
  },
  {
    id: "PROTECTED",
    label: "Protegidos (VIP / Hypercare)",
    group: "attention",
    description:
      "Em Hypercare ou Suporte Premium VIP. A automação nunca altera estes clientes.",
  },
  {
    id: "STANDBY",
    label: "Stand-by",
    group: "other",
    description:
      "Ainda aguardam a emissão de todos os produtos contratados. Entram em \"Prontos\" quando a volumetria comprovar.",
  },
  {
    id: "OPEN_ALL",
    label: "Todos em aberto",
    group: "other",
    description: "Todos os itens ainda não tombados, de qualquer status.",
  },
  {
    id: "DISPATCHED",
    label: "Já tombados",
    group: "other",
    description:
      "Itens tombados em PRODUÇÃO. Envios feitos em TESTE não mudam o status e não aparecem aqui.",
  },
];

const NEUTRAL_MODULE_IDLE = "border-line bg-white text-ink hover:border-[#c3c8d0]";
const NEUTRAL_MODULE_ACTIVE = "border-ink bg-ink text-white";

/**
 * Cor de cada módulo de situação na faixa da fila (o módulo é o próprio filtro).
 * Só três situações levam cor de marca; o resto fica em tinta/neutro para a tela
 * não virar "colorida demais".
 */
export const STATUS_MODULE_STYLES: Record<
  string,
  { mark: string; idle: string; active: string }
> = {
  READY_FOR_HANDOFF: {
    mark: "bg-ndd-cyan",
    idle: "border-ndd-cyan/45 bg-ndd-cyan-tint text-ink hover:border-ndd-cyan",
    active: "border-ndd-cyan bg-ndd-cyan text-ink",
  },
  BLOCKED: {
    mark: "bg-ndd-violet",
    idle: "border-ndd-violet/35 bg-ndd-violet-tint text-ink hover:border-ndd-violet",
    active: "border-ndd-violet bg-ndd-violet text-white",
  },
  MANUAL_REQUIRED: {
    mark: "bg-ndd-magenta",
    idle: "border-ndd-magenta/35 bg-ndd-magenta-tint text-ink hover:border-ndd-magenta",
    active: "border-ndd-magenta-fill bg-ndd-magenta-fill text-white",
  },
  PROTECTED: { mark: "bg-muted", idle: NEUTRAL_MODULE_IDLE, active: NEUTRAL_MODULE_ACTIVE },
  // Marcas sólidas em cinzas distintos: um contorno vazado se confundia com a caixa de seleção.
  STANDBY: { mark: "bg-[#8a919e]", idle: NEUTRAL_MODULE_IDLE, active: NEUTRAL_MODULE_ACTIVE },
  OPEN_ALL: { mark: "bg-[#b6bcc6]", idle: NEUTRAL_MODULE_IDLE, active: NEUTRAL_MODULE_ACTIVE },
  DISPATCHED: { mark: "bg-ink", idle: NEUTRAL_MODULE_IDLE, active: NEUTRAL_MODULE_ACTIVE },
};

export const STATUS_TAB_GROUP_LABELS: Record<StatusTabGroup, string> = {
  primary: "Fila do dia",
  attention: "Precisam de atenção",
  other: "Outros",
};

export const VERDICT_META: Record<
  OperationalStatus,
  {
    label: string;
    symbol: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
  }
> = {
  READY_FOR_HANDOFF: {
    label: "Pronto para tombar",
    symbol: "●",
    bgClass: "bg-ndd-cyan-tint",
    textClass: "text-ndd-cyan-ink",
    borderClass: "border-ndd-cyan",
  },
  STANDBY: {
    label: "Stand-by",
    symbol: "◐",
    bgClass: "bg-white",
    textClass: "text-muted",
    borderClass: "border-line",
  },
  MANUAL_REQUIRED: {
    label: "Apenas Manual",
    symbol: "◆",
    bgClass: "bg-ndd-magenta-tint",
    textClass: "text-ndd-magenta-ink",
    borderClass: "border-ndd-magenta",
  },
  BLOCKED: {
    label: "Bloqueado",
    symbol: "▲",
    bgClass: "bg-ndd-violet-tint",
    textClass: "text-ndd-violet-ink",
    borderClass: "border-ndd-violet",
  },
  PROTECTED: {
    label: "Protegido",
    symbol: "■",
    bgClass: "bg-ground",
    textClass: "text-ink",
    borderClass: "border-[#9aa1ad]",
  },
  FINALIZED: {
    label: "Já finalizado",
    symbol: "✓",
    bgClass: "bg-white",
    textClass: "text-ink",
    borderClass: "border-line",
  },
  DISPATCHED: {
    label: "Tombado",
    symbol: "✔",
    bgClass: "bg-ink",
    textClass: "text-white",
    borderClass: "border-ink",
  },
  SKIPPED: {
    label: "Ignorado",
    symbol: "○",
    bgClass: "bg-white",
    textClass: "text-muted",
    borderClass: "border-line",
  },
  ERROR: {
    label: "Erro",
    symbol: "✕",
    bgClass: "bg-red-100",
    textClass: "text-red-900",
    borderClass: "border-red-400",
  },
};

/** Mesmo limite do backend (PERFORMED_BY_NAME_MAX_LENGTH em app/config/constants.py). */
export const PERFORMED_BY_NAME_MAX_LENGTH = 120;

export const AUTHORIZATION_REASONS: ReadonlyArray<string> = [
  "Emissão confirmada manualmente pelo suporte",
  "Autorizado pelo coordenador",
  "TMS manual homologado para o cliente",
  "Cliente sem prazo / liberação comercial",
  "Reenvio autorizado após ajuste cadastral",
];

export const ROLE_LABELS: Record<UserRole, string> = {
  ADMIN: "Administrador",
  COORDENADOR: "Coordenador",
  OPERADOR: "Operador",
  VISUALIZADOR: "Visualizador",
};

export const AUTHORIZATION_TYPE_LABELS: Record<AuthorizationType, string> = {
  STANDARD: "Padrão (fila elegível)",
  OPERATOR_AUTHORIZED: "Exceção autorizada por quem enviou",
  COORDINATOR_AUTHORIZED: "Exceção autorizada pelo coordenador",
  MANUAL_EXCEPTION: "Exceção manual (Coordenação/Admin)",
};

export const EMAIL_STATUS_LABELS: Record<"SENT" | "FAILED" | "SKIPPED", string> = {
  SENT: "Enviado",
  FAILED: "Falhou",
  SKIPPED: "Não enviado",
};

export const WRITEBACK_STATUS_LABELS: Record<
  "PENDING" | "SUCCESS" | "FAILED" | "NOT_APPLICABLE",
  string
> = {
  PENDING: "Aguardando gravação",
  SUCCESS: "Gravado na planilha",
  FAILED: "Falha ao gravar",
  NOT_APPLICABLE: "Não grava (teste ou ignorado)",
};

export const ENVIRONMENT_LABELS: Record<EnvironmentMode, string> = {
  TEST: "Teste",
  PRODUCTION: "Produção",
};

export const INTEGRATION_STATUS_LABELS: Record<string, string> = {
  OK: "OK",
  STUB: "Simulado",
  ERROR: "Falha",
  DOWN: "Fora do ar",
};

export const TMS_MODE_LABELS: Record<string, string> = {
  INTEGRATED: "Integrado",
  MANUAL: "Manual",
  PENDING_HOMOLOGATION: "Em homologação",
};

export const AUDIT_EVENT_LABELS: Record<string, string> = {
  BATCH_EXECUTED: "Lote enviado",
  BATCH_PREVIEWED: "Prévia de lote aberta",
  DAILY_REPORT_GENERATED: "Relatório diário gerado",
  ENVIRONMENT_MODE_SWITCHED: "Ambiente alterado",
  ITEM_DEFERRED: "Item adiado",
  ITEM_DISPATCHED: "Item tombado",
  ITEM_DISPATCHED_TEST: "Item enviado em teste",
  ITEM_RESTORED_TO_QUEUE: "Item restaurado à fila",
  ITEM_WRITEBACK_FAILED: "Falha ao gravar na planilha",
  LOGIN_BLOCKED_INACTIVE: "Login bloqueado (usuário inativo)",
  LOGIN_BLOCKED_IDENTITY_CONFLICT: "Login bloqueado (e-mail de outra conta)",
  PREPROVISIONED_USER_CLAIMED: "Pré-cadastro vinculado à conta Microsoft",
  LOGIN_SUCCESS: "Login",
  LOGOUT: "Logout",
  SETTINGS_UPDATED: "Configurações alteradas",
  SPREADSHEET_WRITEBACK_RUN: "Gravação diária na planilha",
  SYNC_COMPLETED: "Sincronização concluída",
  SYNC_FAILED: "Sincronização falhou",
  TMS_EXCLUSION_FILTER_UPDATED: "Regra de TMS bloqueados alterada",
  TMS_REGISTRY_UPDATED: "Cadastro de TMS alterado",
  USER_UPDATED: "Usuário alterado",
  USER_UPSERTED: "Usuário cadastrado",
  WRITEBACK_RETRY_FAILED: "Nova tentativa de gravação falhou",
  WRITEBACK_RETRY_RESOLVED: "Gravação na planilha resolvida",
};

export const AUDIT_PAYLOAD_LABELS: Record<string, string> = {
  client_name: "Cliente",
  order_number: "Pedido",
  product: "Produto",
  cnpj_normalized: "CNPJ",
  previous_status: "Status anterior",
  target_status: "Novo status",
  email_status: "E-mail",
  recipient_email: "Destinatário",
  method: "Login via",
  role: "Perfil",
  environment_mode: "Ambiente",
  performed_by: "Quem tombou",
  trigger_type: "Disparo",
  pending: "Pendentes",
  written: "Gravados",
  failed: "Com falha",
  error: "Erro",
  authorization_type: "Autorização",
  authorization_reason: "Motivo",
  notes: "Observação",
  actor_role: "Perfil",
  exception_item_count: "Exceções",
  total_items: "Itens",
  success_count: "Sucesso",
  partial_failure_count: "Falha parcial",
  skipped_idempotent: "Ignorados",
  error_count: "Erros",
  reason: "Motivo",
  excluded_tms: "TMS bloqueados",
};

/** Rótulo legível para um código interno, com o próprio código como último recurso. */
export function labelFor(map: Record<string, string>, code: string | null | undefined): string {
  if (!code) return "—";
  return map[code] ?? code;
}
