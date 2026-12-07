import { Loader2 } from "lucide-react";
import type { BatchProgress } from "../types/domain";
import { formatDateTimeBr } from "../utils/formatters";

interface BatchProgressBannerProps {
  batch: BatchProgress;
}

/** Andamento de um lote que está enviando no servidor. Não bloqueia a tela. */
export function BatchProgressBanner({ batch }: BatchProgressBannerProps) {
  const isTest = batch.environment_mode === "TEST";
  const total = Math.max(batch.total_items, 1);
  const percent = Math.min(100, Math.round((batch.processed_count / total) * 100));
  const failures = batch.error_count + batch.partial_failure_count;

  const details = [
    `${batch.success_count} enviado(s)`,
    failures > 0 ? `${failures} com falha` : null,
    batch.skipped_idempotent > 0 ? `${batch.skipped_idempotent} ignorado(s)` : null,
  ].filter(Boolean);

  return (
    <section
      aria-label="Lote em andamento"
      className="rounded-[var(--radius-ndd)] space-y-2 border border-ink bg-white px-4 py-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-2 text-sm font-bold text-ink" role="status" aria-live="polite">
          <Loader2 className="h-4 w-4 shrink-0 animate-spin" aria-hidden="true" />
          <span className="tabular-nums">
            {isTest ? "Enviando lote de teste" : "Enviando lote"}: {batch.processed_count} de {batch.total_items}{" "}
            processados
          </span>
        </p>
        <p className="text-xs text-muted tabular-nums">{details.join(" · ")}</p>
      </div>

      <div
        role="progressbar"
        aria-label="Progresso do lote"
        aria-valuemin={0}
        aria-valuemax={batch.total_items}
        aria-valuenow={batch.processed_count}
        className="h-2 overflow-hidden rounded-full bg-ground"
      >
        <div className="h-full bg-ink transition-[width] duration-500" style={{ width: `${percent}%` }} />
      </div>

      <p className="text-xs text-muted">
        {batch.triggered_by_name ? `Iniciado por ${batch.triggered_by_name}` : "Iniciado"} em{" "}
        {formatDateTimeBr(batch.started_at)}. O envio continua no servidor mesmo se você fechar esta página; o
        resultado aparece aqui quando terminar.
      </p>
    </section>
  );
}
