import { AlertTriangle, CheckCircle2, RotateCw } from "lucide-react";
import { btnDanger, btnPrimary, btnSmall } from "./ui";
import type { WritebackFailureItem } from "../types/domain";
import { formatCnpj } from "../utils/cnpj";

interface WritebackAlertBannerProps {
  failures: WritebackFailureItem[];
  canRetry: boolean;
  busy: boolean;
  onRetryOne: (id: string) => void;
  onRetryAll: () => void;
}

export function WritebackAlertBanner({
  failures,
  canRetry,
  busy,
  onRetryOne,
  onRetryAll,
}: WritebackAlertBannerProps) {
  const openFailures = failures.filter((f) => f.status === "OPEN");
  if (openFailures.length === 0) {
    return (
      <p className="rounded-[var(--radius-ndd)] flex items-center gap-2 border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-950">
        <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
        Nenhuma falha de gravação na planilha aguardando nova tentativa.
      </p>
    );
  }

  return (
    <section className="rounded-[var(--radius-ndd)] space-y-3 border border-rose-300 bg-rose-50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-rose-900">
          <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-bold">
              {openFailures.length} envio(s) não gravado(s) na planilha
            </h2>
            <p className="text-xs text-rose-900">
              O e-mail já foi enviado ao cliente (não será reenviado). Apenas a gravação do status na
              planilha precisa de nova tentativa.
            </p>
          </div>
        </div>
        {canRetry && (
          <button
            type="button"
            disabled={busy}
            onClick={onRetryAll}
            className={btnDanger}
          >
            <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Tentar gravar todas ({openFailures.length})</span>
          </button>
        )}
      </div>

      <div className="rounded-[var(--radius-ndd)] overflow-x-auto border border-rose-200 bg-white">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="bg-rose-100/60 text-xs font-bold uppercase text-rose-900">
            <tr>
              <th className="px-3 py-2">CNPJ</th>
              <th className="px-3 py-2">Pedido</th>
              <th className="px-3 py-2">Produto</th>
              <th className="px-3 py-2">Tentativas</th>
              <th className="px-3 py-2">Último erro</th>
              <th className="px-3 py-2 text-right">Ação</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rose-100">
            {openFailures.map((f) => (
              <tr key={f.id}>
                <td className="px-3 py-2 font-mono whitespace-nowrap tabular-nums">
                  {formatCnpj(f.cnpj_normalized)}
                </td>
                <td className="px-3 py-2 font-semibold">{f.order_number}</td>
                <td className="px-3 py-2">{f.product}</td>
                <td className="px-3 py-2 tabular-nums">{f.attempts}</td>
                <td className="px-3 py-2 text-rose-800">{f.last_error}</td>
                <td className="px-3 py-2 text-right">
                  {canRetry && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onRetryOne(f.id)}
                      className={`${btnPrimary} ${btnSmall}`}
                    >
                      Tentar gravar de novo
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
