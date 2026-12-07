import { ChevronRight, Search } from "lucide-react";
import { useMemo, useState, type KeyboardEvent } from "react";
import {
  AUDIT_EVENT_LABELS,
  AUDIT_PAYLOAD_LABELS,
  AUTHORIZATION_TYPE_LABELS,
  EMAIL_STATUS_LABELS,
  ENVIRONMENT_LABELS,
  ROLE_LABELS,
  WRITEBACK_STATUS_LABELS,
  labelFor,
} from "../config/constants";
import type { AuditLogItem, UserRole } from "../types/domain";
import { useAuditoria } from "../hooks/useAuditoria";
import { formatCnpj } from "../utils/cnpj";
import { formatDateTimeBr } from "../utils/formatters";
import { DailyReportViewer } from "../components/DailyReportViewer";
import { EmptyState, ErrorState, LoadingState } from "../components/StateFeedback";
import { WritebackAlertBanner } from "../components/WritebackAlertBanner";
import { focusRing } from "../components/ui";

interface AuditProblemsPageProps {
  userRole: UserRole;
}

type SubTab = "dispatches" | "reports" | "logs";

function emailTone(status: string): string {
  if (status === "SENT") return "text-emerald-800";
  if (status === "FAILED") return "text-rose-800";
  return "text-slate-600";
}

function formatPayloadValue(value: unknown, key?: string): string {
  if (key === "cnpj_normalized" && typeof value === "string") return formatCnpj(value);
  if (key === "email_status" && typeof value === "string") return labelFor(EMAIL_STATUS_LABELS, value);
  if ((key === "role" || key === "actor_role") && typeof value === "string")
    return labelFor(ROLE_LABELS, value);
  if (key === "method" && value === "dev_local") return "login local (desenvolvimento)";
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) {
    if (value.length === 0) return "nenhum";
    if (value.every((v) => typeof v !== "object")) return value.join(", ");
    return `${value.length} item(ns)`;
  }
  if (typeof value === "boolean") return value ? "sim" : "não";
  if (typeof value === "object") return "…";
  if (typeof value === "string") {
    return AUTHORIZATION_TYPE_LABELS[value as keyof typeof AUTHORIZATION_TYPE_LABELS] ??
      ENVIRONMENT_LABELS[value as keyof typeof ENVIRONMENT_LABELS] ??
      value;
  }
  return String(value);
}

function PayloadSummary({ log }: { log: AuditLogItem }) {
  const entries = Object.entries(log.payload ?? {}).filter(([, v]) => v !== null && v !== "");
  if (entries.length === 0) return <span className="text-slate-500">—</span>;
  const known = entries.filter(([k]) => k in AUDIT_PAYLOAD_LABELS);
  const shown = (known.length > 0 ? known : entries).slice(0, 6);
  return (
    <details className="group">
      <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-3 gap-y-0.5">
        <ChevronRight className="h-3 w-3 shrink-0 text-slate-400 transition-transform group-open:rotate-90" aria-hidden="true" />
        {shown.map(([k, v]) => (
          <span key={k}>
            <span className="text-slate-500">{AUDIT_PAYLOAD_LABELS[k] ?? k}:</span>{" "}
            <span className="text-slate-800">{formatPayloadValue(v, k)}</span>
          </span>
        ))}
      </summary>
      <pre className="rounded-[var(--radius-ndd)] mt-1.5 max-h-48 overflow-auto border border-slate-200 bg-slate-50 p-2 font-mono text-xs whitespace-pre-wrap text-slate-700">
        {JSON.stringify(log.payload, null, 2)}
      </pre>
    </details>
  );
}

export function AuditProblemsPage({ userRole }: AuditProblemsPageProps) {
  const audit = useAuditoria();
  const [subTab, setSubTab] = useState<SubTab>("dispatches");
  const [query, setQuery] = useState("");
  const canOperate = userRole !== "VISUALIZADOR";

  const q = query.trim().toLowerCase();
  const digits = q.replace(/\D/g, "");

  const dispatches = useMemo(() => {
    if (!q) return audit.dispatches;
    return audit.dispatches.filter(
      (d) =>
        d.client_name.toLowerCase().includes(q) ||
        d.order_number.toLowerCase().includes(q) ||
        (digits.length >= 3 && d.cnpj_normalized.includes(digits)) ||
        (d.recipient_email || "").toLowerCase().includes(q)
    );
  }, [audit.dispatches, q, digits]);

  const logs = useMemo(() => {
    if (!q) return audit.auditLogs;
    return audit.auditLogs.filter(
      (l) =>
        labelFor(AUDIT_EVENT_LABELS, l.event_type).toLowerCase().includes(q) ||
        (l.actor_email || "").toLowerCase().includes(q) ||
        (l.actor_name || "").toLowerCase().includes(q) ||
        JSON.stringify(l.payload ?? {}).toLowerCase().includes(q)
    );
  }, [audit.auditLogs, q]);

  if (audit.loading) {
    return <LoadingState message="Carregando histórico e auditoria..." />;
  }

  const tabs: Array<{ id: SubTab; label: string; count: number }> = [
    { id: "dispatches", label: "Histórico de disparos", count: audit.dispatches.length },
    { id: "reports", label: "Relatórios diários", count: audit.reports.length },
    { id: "logs", label: "Trilha de auditoria", count: audit.auditLogs.length },
  ];

  const handleTabKey = (e: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const next = tabs[(index + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length];
    setSubTab(next.id);
    document.getElementById(`audit-tab-${next.id}`)?.focus();
  };

  const showSearch = subTab !== "reports";

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Auditoria &amp; problemas</h1>
        <p className="mt-0.5 text-sm text-slate-600">
          Tudo o que foi enviado, quem enviou e com qual autorização. Falhas de gravação na planilha aparecem
          aqui para nova tentativa.
        </p>
      </div>

      {audit.error && <ErrorState message={audit.error} onRetry={() => void audit.loadAll()} />}

      <WritebackAlertBanner
        failures={audit.failures}
        canRetry={canOperate}
        busy={audit.busyAction}
        onRetryOne={(id) => void audit.retryOne(id)}
        onRetryAll={() => void audit.retryAllOpen()}
      />

      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-crisp)] pb-2">
        <div role="tablist" aria-label="Seções da auditoria" className="flex flex-wrap gap-1">
          {tabs.map((tab, index) => {
            const active = subTab === tab.id;
            return (
              <button
                key={tab.id}
                id={`audit-tab-${tab.id}`}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls="audit-panel"
                tabIndex={active ? 0 : -1}
                onClick={() => setSubTab(tab.id)}
                onKeyDown={(e) => handleTabKey(e, index)}
                className={`rounded-[var(--radius-ndd)] border px-3 py-1.5 text-xs font-semibold ${focusRing} ${
                  active
                    ? "border-ink bg-ink text-white"
                    : "border-[var(--border-crisp)] bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {tab.label}
                <span
                  className={`ml-1.5 rounded px-1.5 py-0.5 tabular-nums ${active ? "bg-white/20 text-white" : "bg-ground text-ink"}`}
                >
                  {tab.count}
                </span>
              </button>
            );
          })}
        </div>

        {showSearch && (
          <div className="relative w-full max-w-xs">
            <label htmlFor="audit-search" className="sr-only">
              Filtrar
            </label>
            <Search className="pointer-events-none absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            <input
              id="audit-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={subTab === "dispatches" ? "Filtrar por cliente, pedido ou CNPJ" : "Filtrar por evento ou usuário"}
              className="rounded-[var(--radius-ndd)] w-full border border-[var(--border-crisp)] bg-white py-1.5 pr-2 pl-8 text-xs placeholder:text-slate-500 focus:border-ndd-violet focus:ring-2 focus:ring-ndd-violet/25 focus:outline-none"
            />
          </div>
        )}
      </div>

      <div id="audit-panel" role="tabpanel" aria-labelledby={`audit-tab-${subTab}`}>
        {subTab === "dispatches" &&
          (audit.dispatches.length === 0 ? (
            <EmptyState
              title="Nenhum disparo registrado ainda"
              description="Depois que um lote for confirmado na fila, cada envio aparece aqui."
            />
          ) : dispatches.length === 0 ? (
            <EmptyState
              title={`Nenhum disparo encontrado para "${query.trim()}"`}
              description="Confira o termo ou limpe o filtro."
              action={{ label: "Limpar filtro", onClick: () => setQuery("") }}
            />
          ) : (
            <div className="rounded-[var(--radius-ndd)] max-h-[calc(100vh-18rem)] overflow-auto border border-[var(--border-crisp)] bg-white">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="sticky top-0 z-10 border-b border-[var(--border-crisp)] bg-slate-50 text-xs font-bold tracking-wider text-slate-600 uppercase">
                  <tr>
                    <th className="px-3 py-2">Data/Hora</th>
                    <th className="px-3 py-2">CNPJ</th>
                    <th className="px-3 py-2">Pedido</th>
                    <th className="px-3 py-2">Produto</th>
                    <th className="px-3 py-2">Cliente</th>
                    <th className="px-3 py-2">Ambiente</th>
                    <th className="px-3 py-2">Autorização</th>
                    <th className="px-3 py-2">Destinatário</th>
                    <th className="px-3 py-2">E-mail</th>
                    <th className="px-3 py-2">Planilha</th>
                    <th className="px-3 py-2">ID Salesforce</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {dispatches.map((d) => (
                    <tr key={d.id} className="hover:bg-slate-50">
                      <td className="px-3 py-2 whitespace-nowrap text-slate-600 tabular-nums">
                        {formatDateTimeBr(d.created_at)}
                      </td>
                      <td className="px-3 py-2 font-mono whitespace-nowrap tabular-nums">
                        {formatCnpj(d.cnpj_normalized)}
                      </td>
                      <td className="px-3 py-2 font-semibold whitespace-nowrap">{d.order_number}</td>
                      <td className="px-3 py-2 whitespace-nowrap">{d.product}</td>
                      <td className="min-w-[160px] px-3 py-2">{d.client_name}</td>
                      <td className="px-3 py-2 whitespace-nowrap">
                        {d.environment_mode === "PRODUCTION" ? (
                          <span className="font-semibold text-slate-900">Produção</span>
                        ) : (
                          <span className="rounded-[var(--radius-ndd)] border border-amber-300 bg-amber-50 px-1.5 text-amber-900">Teste</span>
                        )}
                      </td>
                      <td className="min-w-[150px] px-3 py-2" title={d.authorization_reason || undefined}>
                        <span className={d.authorization_type === "STANDARD" ? "text-slate-600" : "font-semibold text-amber-900"}>
                          {labelFor(AUTHORIZATION_TYPE_LABELS, d.authorization_type)}
                        </span>
                        {d.authorization_reason && (
                          <span className="block text-slate-500">{d.authorization_reason}</span>
                        )}
                      </td>
                      <td className="px-3 py-2">{d.recipient_email || "—"}</td>
                      <td className={`px-3 py-2 font-semibold whitespace-nowrap ${emailTone(d.email_status)}`}>
                        {labelFor(EMAIL_STATUS_LABELS, d.email_status)}
                      </td>
                      <td className="px-3 py-2 whitespace-nowrap">{labelFor(WRITEBACK_STATUS_LABELS, d.writeback_status)}</td>
                      <td className="px-3 py-2 font-mono text-slate-600">{d.salesforce_message_id || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}

        {subTab === "reports" && (
          <DailyReportViewer
            reports={audit.reports}
            canSendReport={canOperate}
            busy={audit.busyAction}
            onSendNow={() => audit.sendReportNow()}
          />
        )}

        {subTab === "logs" &&
          (logs.length === 0 ? (
            <EmptyState
              title={q ? `Nenhum evento encontrado para "${query.trim()}"` : "Nenhum evento de auditoria ainda"}
              description={q ? "Confira o termo ou limpe o filtro." : "Ações como login, envio de lote e mudanças de configuração aparecem aqui."}
              action={q ? { label: "Limpar filtro", onClick: () => setQuery("") } : undefined}
            />
          ) : (
            <div className="rounded-[var(--radius-ndd)] max-h-[calc(100vh-18rem)] overflow-auto border border-[var(--border-crisp)] bg-white">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="sticky top-0 z-10 border-b border-[var(--border-crisp)] bg-slate-50 text-xs font-bold tracking-wider text-slate-600 uppercase">
                  <tr>
                    <th className="px-3 py-2">Data/Hora</th>
                    <th className="px-3 py-2">Evento</th>
                    <th className="px-3 py-2">Usuário</th>
                    <th className="px-3 py-2">Detalhes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {logs.map((log) => (
                    <tr key={log.id} className="align-top hover:bg-slate-50">
                      <td className="px-3 py-2 whitespace-nowrap text-slate-600 tabular-nums">
                        {formatDateTimeBr(log.created_at)}
                      </td>
                      <td className="px-3 py-2 font-semibold whitespace-nowrap" title={log.event_type}>
                        {labelFor(AUDIT_EVENT_LABELS, log.event_type)}
                      </td>
                      <td className="px-3 py-2">{log.actor_name || log.actor_email || "Sistema"}</td>
                      <td className="px-3 py-2">
                        <PayloadSummary log={log} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
      </div>
    </div>
  );
}
