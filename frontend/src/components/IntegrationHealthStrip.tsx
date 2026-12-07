import { ChevronDown, RefreshCw } from "lucide-react";
import { useState } from "react";
import { INTEGRATION_STATUS_LABELS, labelFor } from "../config/constants";
import type { HealthOverview } from "../types/domain";
import { formatDateTimeBr } from "../utils/formatters";
import { btnSecondary, focusRing } from "./ui";

interface IntegrationHealthStripProps {
  health: HealthOverview | null;
  syncing: boolean;
  canSync: boolean;
  onSyncNow: () => void;
}

function dotClass(status: string): string {
  if (status === "OK") return "bg-emerald-600";
  if (status === "STUB") return "bg-amber-500";
  return "bg-rose-600";
}

export function IntegrationHealthStrip({
  health,
  syncing,
  canSync,
  onSyncNow,
}: IntegrationHealthStripProps) {
  const [expanded, setExpanded] = useState(false);
  const integrations = health?.integrations ?? [];
  const failing = integrations.filter((i) => i.status !== "OK" && i.status !== "STUB");
  const simulated = integrations.filter((i) => i.status === "STUB");

  const summary =
    failing.length > 0
      ? `Falha em ${failing.map((i) => i.name).join(", ")}`
      : simulated.length > 0
        ? `Integrações OK (${simulated.length} simulada${simulated.length > 1 ? "s" : ""})`
        : "Integrações OK";

  return (
    <section
      aria-label="Situação das integrações"
      className={`rounded-[var(--radius-ndd)] border bg-white px-4 py-2.5 ${failing.length > 0 ? "border-rose-300" : "border-[var(--border-crisp)]"}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            className={`inline-flex items-center gap-2 font-semibold ${failing.length > 0 ? "text-rose-800" : "text-slate-800"} ${focusRing}`}
          >
            <span
              aria-hidden="true"
              className={`ndd-module ${failing.length > 0 ? "bg-rose-600" : "bg-emerald-600"}`}
            />
            {summary}
            <ChevronDown
              aria-hidden="true"
              className={`h-3.5 w-3.5 text-slate-500 transition-transform ${expanded ? "rotate-180" : ""}`}
            />
          </button>

          {health?.last_sync && (
            <span className="text-slate-600">
              Última carga das planilhas:{" "}
              <strong className="text-slate-900 tabular-nums">
                {formatDateTimeBr(health.last_sync.finished_at ?? health.last_sync.started_at)}
              </strong>
            </span>
          )}
        </div>

        {canSync && (
          <button type="button" disabled={syncing} onClick={onSyncNow} className={btnSecondary}>
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>{syncing ? "Sincronizando..." : "Sincronizar agora"}</span>
          </button>
        )}
      </div>

      {expanded && (
        <div className="mt-2.5 flex flex-wrap gap-x-5 gap-y-1.5 border-t border-slate-100 pt-2.5 text-xs">
          {integrations.map((item) => (
            <div key={item.name} className="flex items-center gap-2" title={item.detail}>
              <span aria-hidden="true" className={`inline-block h-2 w-2 ${dotClass(item.status)}`} />
              <span className="font-semibold text-slate-800">{item.name}:</span>
              <span className="text-slate-600">{labelFor(INTEGRATION_STATUS_LABELS, item.status)}</span>
            </div>
          ))}
          {health?.last_sync && (
            <div className="text-slate-600 tabular-nums">
              Linhas lidas: {health.last_sync.total_implantacao_rows} implantação /{" "}
              {health.last_sync.total_volumetria_rows} volumetria
            </div>
          )}
        </div>
      )}
    </section>
  );
}
