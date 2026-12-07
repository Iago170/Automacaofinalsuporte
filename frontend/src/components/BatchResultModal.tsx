import { AlertTriangle, CheckCircle2, History } from "lucide-react";
import { EMAIL_STATUS_LABELS, WRITEBACK_STATUS_LABELS } from "../config/constants";
import type { BatchProgress, DispatchResultItem } from "../types/domain";
import { formatCnpj } from "../utils/cnpj";
import { Dialog } from "./Dialog";
import { btnPrimary, btnSecondary } from "./ui";

interface BatchResultModalProps {
  result: BatchProgress | null;
  onClose: () => void;
  onOpenHistory?: () => void;
}

function rowTone(r: DispatchResultItem): string {
  if (r.email_status === "FAILED") return "text-rose-800";
  if (r.writeback_status === "FAILED") return "text-amber-900";
  if (r.email_status === "SKIPPED") return "text-slate-600";
  return "text-emerald-800";
}

function detailFor(r: DispatchResultItem): string {
  if (r.error_message) return r.error_message;
  if (r.skipped_reason) return r.skipped_reason;
  return r.recipient_email ? `Enviado para ${r.recipient_email}` : "Concluído";
}

export function BatchResultModal({ result, onClose, onOpenHistory }: BatchResultModalProps) {
  if (!result) return null;

  const isTest = result.environment_mode === "TEST";
  const hasErrors = result.error_count > 0;
  const hasPartial = result.partial_failure_count > 0;
  // Lote encerrado antes do fim (erro inesperado ou servidor reiniciado): parte dos itens não foi processada.
  const stoppedEarly = result.status === "FAILED" || result.status === "INTERRUPTED";
  const notProcessed = Math.max(0, result.total_items - result.processed_count);
  const allGood = !hasErrors && !hasPartial && !stoppedEarly;

  const headline = stoppedEarly
    ? `Lote interrompido: ${result.processed_count} de ${result.total_items} item(ns) processados`
    : allGood
      ? `${result.success_count} de ${result.total_items} item(ns) enviados com sucesso`
      : `Lote concluído com pendências: ${result.error_count + result.partial_failure_count} item(ns) precisam de atenção`;

  return (
    <Dialog
      open
      onClose={onClose}
      size="lg"
      title={isTest ? "Resultado do lote de teste" : "Resultado do lote"}
      footer={
        <>
          {onOpenHistory && (
            <button type="button" onClick={onOpenHistory} className={`${btnSecondary} mr-auto`}>
              <History className="h-3.5 w-3.5" aria-hidden="true" />
              Ver no histórico de disparos
            </button>
          )}
          <button type="button" data-autofocus onClick={onClose} className={btnPrimary}>
            Voltar para a fila
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <div
          className={`rounded-[var(--radius-ndd)] flex items-start gap-2.5 border p-3 ${
            allGood ? "border-emerald-300 bg-emerald-50 text-emerald-950" : "border-amber-300 bg-amber-50 text-amber-950"
          }`}
        >
          {allGood ? (
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          ) : (
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          )}
          <div className="space-y-1 text-sm">
            <p className="font-bold">{headline}</p>
            <ul className="space-y-0.5 text-xs">
              {stoppedEarly && result.failure_message && <li>{result.failure_message}</li>}
              {stoppedEarly && notProcessed > 0 && (
                <li>
                  {notProcessed} item(ns) não foram processados e continuam na fila. Você pode selecioná-los e enviar
                  de novo{isTest ? "" : "; quem já recebeu não recebe o e-mail duas vezes"}.
                </li>
              )}
              {result.success_count > 0 && <li>{result.success_count} enviado(s) sem problemas.</li>}
              {!isTest && result.success_count > 0 && (
                <li>A planilha será atualizada na gravação diária programada (horário em Configurações).</li>
              )}
              {hasPartial && (
                <li>
                  {result.partial_failure_count} e-mail(s) enviados, mas a planilha não foi atualizada. Tente gravar
                  de novo em <strong>Auditoria &amp; Problemas</strong>; o e-mail não será reenviado.
                </li>
              )}
              {hasErrors && (
                <li>{result.error_count} item(ns) falharam no envio do e-mail e continuam na fila.</li>
              )}
              {result.skipped_idempotent > 0 && (
                <li>{result.skipped_idempotent} ignorado(s) porque já tinham sido tombados ou são protegidos.</li>
              )}
              {isTest && (
                <li>
                  Teste: os e-mails foram para o endereço de homologação, a planilha não mudou e os itens continuam
                  em &quot;Prontos para tombar&quot;.
                </li>
              )}
            </ul>
          </div>
        </div>

        <div className="rounded-[var(--radius-ndd)] max-h-[45vh] overflow-y-auto border border-[var(--border-crisp)]">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 border-b border-[var(--border-crisp)] bg-slate-50 font-bold text-slate-600 uppercase">
              <tr>
                <th className="px-2.5 py-2">CNPJ</th>
                <th className="px-2.5 py-2">Pedido</th>
                <th className="px-2.5 py-2">Cliente</th>
                <th className="px-2.5 py-2">E-mail</th>
                <th className="px-2.5 py-2">Planilha</th>
                <th className="px-2.5 py-2">Detalhe</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {result.results.map((r) => (
                <tr key={r.item_id ?? `${r.cnpj_normalized}|${r.order_number}|${r.product}`}>
                  <td className="px-2.5 py-2 font-mono whitespace-nowrap tabular-nums">
                    {formatCnpj(r.cnpj_normalized)}
                  </td>
                  <td className="px-2.5 py-2 font-semibold whitespace-nowrap">{r.order_number}</td>
                  <td className="px-2.5 py-2">{r.client_name}</td>
                  <td className={`px-2.5 py-2 font-semibold whitespace-nowrap ${rowTone(r)}`}>
                    {EMAIL_STATUS_LABELS[r.email_status] ?? r.email_status}
                  </td>
                  <td className="px-2.5 py-2 whitespace-nowrap">
                    {WRITEBACK_STATUS_LABELS[r.writeback_status] ?? r.writeback_status}
                  </td>
                  <td className="px-2.5 py-2 text-slate-700">{detailFor(r)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </Dialog>
  );
}
