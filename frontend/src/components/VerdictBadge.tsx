import {
  Ban,
  CheckCheck,
  CheckCircle2,
  CircleDashed,
  CircleSlash,
  Hand,
  Hourglass,
  ShieldCheck,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import { VERDICT_META } from "../config/constants";
import type { OperationalStatus } from "../types/domain";

interface VerdictBadgeProps {
  status: OperationalStatus;
  ruleCode?: string;
}

const VERDICT_ICONS: Record<OperationalStatus, LucideIcon> = {
  READY_FOR_HANDOFF: CheckCircle2,
  STANDBY: Hourglass,
  MANUAL_REQUIRED: Hand,
  BLOCKED: Ban,
  PROTECTED: ShieldCheck,
  FINALIZED: CheckCheck,
  DISPATCHED: CheckCheck,
  SKIPPED: CircleDashed,
  ERROR: XCircle,
};

const RULE_HINTS: Record<string, string> = {
  EXCLUDED_BY_TMS_FILTER: "O TMS deste cliente está bloqueado pela regra global de TMS.",
  BLOCKED_INCONSISTENT_NO_EMISSION:
    "Planilha diz 'Pendente tombar', mas a volumetria não comprova emissão de todos os produtos.",
  STANDBY_AWAITING_FULL_EMISSION: "Aguardando emissão de todos os produtos contratados.",
  PROTECTED_NDDPAY: "Status com '- nddPay': só entra no lote como exceção, com motivo.",
  PROTECTED_VIP_OR_HYPERCARE: "Em Hypercare ou Suporte Premium VIP: a automação não altera.",
};

export function VerdictBadge({ status, ruleCode }: VerdictBadgeProps) {
  const meta = VERDICT_META[status] ?? VERDICT_META.SKIPPED;
  const Icon = VERDICT_ICONS[status] ?? CircleSlash;
  const label =
    ruleCode === "EXCLUDED_BY_TMS_FILTER"
      ? "Excluído por Filtro TMS"
      : ruleCode === "BLOCKED_INCONSISTENT_NO_EMISSION"
        ? "Inconsistente / Sem Emissão"
        : meta.label;

  return (
    <span
      title={ruleCode ? RULE_HINTS[ruleCode] : undefined}
      className={`inline-flex items-center gap-1.5 rounded-[var(--radius-ndd)] border px-2 py-0.5 text-xs font-semibold whitespace-nowrap ${meta.bgClass} ${meta.textClass} ${meta.borderClass}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
