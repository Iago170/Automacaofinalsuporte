import { CheckSquare, Clock, Square } from "lucide-react";
import type { ReactNode } from "react";
import type { OnboardingItem } from "../types/domain";
import { formatCnpj } from "../utils/cnpj";
import { formatDateTimeBr } from "../utils/formatters";
import { Dialog } from "./Dialog";
import { VerdictBadge } from "./VerdictBadge";
import { btnPrimary, btnSecondary, btnWarning } from "./ui";

interface ItemDetailDrawerProps {
  item: OnboardingItem | null;
  onClose: () => void;
  selected?: boolean;
  canSelect?: boolean;
  onToggleSelect?: (item: OnboardingItem) => void;
  onDefer?: (item: OnboardingItem) => void;
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[9rem_1fr] gap-2 py-1">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-slate-900">{children}</dd>
    </div>
  );
}

export function ItemDetailDrawer({
  item,
  onClose,
  selected = false,
  canSelect = false,
  onToggleSelect,
  onDefer,
}: ItemDetailDrawerProps) {
  if (!item) return null;

  const ev = item.evidences || {};
  const requiredOps = (ev.required_operations as string[]) || [];
  const confirmedOps = (ev.confirmed_operations as string[]) || [];
  const missingOps = (ev.missing_operations as string[]) || [];
  const dupCount = Number(ev.duplicate_rows_in_sheet || 0);
  const canDefer = Boolean(onDefer) && !item.deferred_for_date && item.operational_status === "READY_FOR_HANDOFF";

  return (
    <Dialog
      open
      variant="drawer"
      onClose={onClose}
      title={item.client_name}
      description={
        <span className="tabular-nums">
          {formatCnpj(item.cnpj_normalized)} · Pedido {item.order_number} · {item.product}
        </span>
      }
      footer={
        (canSelect && onToggleSelect) || canDefer ? (
          <>
            {canDefer && (
              <button type="button" onClick={() => onDefer?.(item)} className={`${btnWarning} mr-auto`}>
                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                Adiar
              </button>
            )}
            {canSelect && onToggleSelect && (
              <button
                type="button"
                onClick={() => onToggleSelect(item)}
                className={selected ? btnSecondary : btnPrimary}
              >
                {selected ? (
                  <CheckSquare className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Square className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {selected ? "Remover do lote" : "Incluir no lote"}
              </button>
            )}
          </>
        ) : undefined
      }
    >
      <div className="space-y-4">
        <section className="rounded-[var(--radius-ndd)] space-y-2 border border-[var(--border-crisp)] bg-slate-50 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-slate-900">Decisão do motor de regras</h3>
            <VerdictBadge status={item.operational_status} ruleCode={item.applied_rule_code} />
          </div>
          <p className="text-sm leading-relaxed text-slate-800">{item.verdict_reason}</p>
          <p className="text-xs text-slate-600">
            Regra aplicada: <code className="font-mono">{item.applied_rule_code}</code>
          </p>
        </section>

        {dupCount > 1 && (
          <div className="rounded-[var(--radius-ndd)] border border-amber-300 bg-amber-50 p-3 text-amber-950">
            Atenção: <strong>{dupCount}</strong> linhas duplicadas na planilha para este mesmo CNPJ + Pedido +
            Produto. Todas serão atualizadas juntas.
          </div>
        )}

        {item.deferred_for_date && (
          <div className="rounded-[var(--radius-ndd)] border border-amber-300 bg-amber-50 p-3 text-amber-950">
            Adiado hoje{item.deferred_reason ? `: ${item.deferred_reason}` : ""}. Volta para a fila amanhã.
          </div>
        )}

        <section className="rounded-[var(--radius-ndd)] space-y-1 border border-[var(--border-crisp)] p-3">
          <h3 className="mb-1 text-sm font-bold text-slate-900">Emissão: produto contratado × volumetria</h3>
          <dl>
            <Field label="Operações exigidas">{requiredOps.length > 0 ? requiredOps.join(" + ") : "—"}</Field>
            <Field label="Confirmadas (Qtd > 0)">
              {confirmedOps.length > 0 ? (
                <span className="font-semibold text-emerald-800">{confirmedOps.join(", ")}</span>
              ) : (
                <span className="text-slate-500">Nenhuma</span>
              )}
            </Field>
            <Field label="Faltando emissão">
              {missingOps.length > 0 ? (
                <span className="font-semibold text-rose-800">{missingOps.join(", ")}</span>
              ) : (
                <span className="text-slate-500">Nenhuma</span>
              )}
            </Field>
          </dl>
        </section>

        <section className="rounded-[var(--radius-ndd)] space-y-1 border border-[var(--border-crisp)] p-3">
          <h3 className="mb-1 text-sm font-bold text-slate-900">Cadastro e Salesforce</h3>
          <dl>
            <Field label="TMS">{item.tms_name || "Não informado"}</Field>
            <Field label="Parceiro">{item.partner_name || "—"}</Field>
            <Field label="Status na planilha">{item.spreadsheet_status}</Field>
            <Field label="Responsável">{item.responsible_name || "—"}</Field>
            <Field label="Contato Salesforce">{item.salesforce_contact_name || "—"}</Field>
            <Field label="E-mail do contato">
              {item.salesforce_contact_email || <span className="font-semibold text-rose-700">Sem e-mail</span>}
            </Field>
            <Field label="Última sincronização">
              <span className="tabular-nums">{formatDateTimeBr(item.last_synced_at)}</span>
            </Field>
          </dl>
        </section>
      </div>
    </Dialog>
  );
}
