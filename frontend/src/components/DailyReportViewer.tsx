import { Download, Mail } from "lucide-react";
import { useState } from "react";
import { EMAIL_STATUS_LABELS, labelFor } from "../config/constants";
import type { DailyReportItem } from "../types/domain";
import { formatDateTimeBr } from "../utils/formatters";
import { ConfirmDialog } from "./ConfirmDialog";
import { SandboxedHtmlPreview } from "./SandboxedHtmlPreview";
import { EmptyState } from "./StateFeedback";
import { btnPrimary, btnSecondary, focusRing } from "./ui";

interface DailyReportViewerProps {
  reports: DailyReportItem[];
  canSendReport: boolean;
  busy: boolean;
  onSendNow: () => Promise<void> | void;
}

function statusTone(status: string): string {
  if (status === "SENT") return "border-emerald-300 bg-emerald-50 text-emerald-900";
  if (status === "FAILED") return "border-rose-300 bg-rose-50 text-rose-900";
  return "border-slate-300 bg-slate-50 text-slate-700";
}

export function DailyReportViewer({ reports, canSendReport, busy, onSendNow }: DailyReportViewerProps) {
  const [selectedReport, setSelectedReport] = useState<DailyReportItem | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const current = selectedReport ?? reports[0] ?? null;
  const recipient = reports[0]?.recipient_email;

  return (
    <section className="rounded-[var(--radius-ndd)] space-y-4 border border-[var(--border-crisp)] bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-slate-900">Relatório diário para o coordenador</h2>
          <p className="text-xs text-slate-600">
            Resumo do dia enviado por e-mail automaticamente no horário configurado, ou agora, sob demanda.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href="/api/daily-reports/export-csv" className={btnSecondary}>
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Exportar CSV</span>
          </a>
          {canSendReport && (
            <button type="button" disabled={busy} onClick={() => setConfirmOpen(true)} className={btnPrimary}>
              <Mail className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Enviar relatório agora</span>
            </button>
          )}
        </div>
      </div>

      {reports.length === 0 ? (
        <EmptyState
          title="Nenhum relatório diário gerado ainda"
          description="O primeiro relatório é gerado automaticamente no horário configurado em Configurações."
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <div
            className="rounded-[var(--radius-ndd)] max-h-96 divide-y divide-slate-200 overflow-y-auto border border-[var(--border-crisp)]"
            role="listbox"
            aria-label="Relatórios gerados"
          >
            {reports.map((rep) => {
              const active = current?.id === rep.id;
              return (
                <button
                  key={rep.id}
                  type="button"
                  role="option"
                  aria-selected={active}
                  onClick={() => setSelectedReport(rep)}
                  className={`block w-full px-3 py-2.5 text-left text-xs ${focusRing} ${
                    active ? "bg-select font-semibold" : "hover:bg-ground"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="tabular-nums">{rep.report_date}</span>
                    <span className={`rounded-[var(--radius-ndd)] border px-1.5 py-0.5 text-xs ${statusTone(rep.delivery_status)}`}>
                      {labelFor(EMAIL_STATUS_LABELS, rep.delivery_status)}
                    </span>
                  </div>
                  <div className="mt-0.5 font-normal text-slate-600">Para: {rep.recipient_email}</div>
                  <div className="font-normal text-slate-500 tabular-nums">{formatDateTimeBr(rep.created_at)}</div>
                </button>
              );
            })}
          </div>

          {current && (
            <div className="rounded-[var(--radius-ndd)] border border-[var(--border-crisp)] p-3 lg:col-span-2">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2 text-xs">
                <span>
                  Destinatário: <strong>{current.recipient_email}</strong>
                </span>
                <span className="text-slate-500">ID da mensagem: {current.graph_message_id || "—"}</span>
              </div>
              {current.error_message && (
                <div className="rounded-[var(--radius-ndd)] mb-2 border border-rose-300 bg-rose-50 p-2 text-xs text-rose-900">
                  Erro no envio: {current.error_message}
                </div>
              )}
              <SandboxedHtmlPreview
                html={current.html_content}
                title="Conteúdo do relatório diário"
                className="rounded-[var(--radius-ndd)] h-80 border border-slate-200"
              />
            </div>
          )}
        </div>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="Enviar o relatório diário agora?"
        confirmLabel="Enviar relatório"
        busy={busy}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={async () => {
          await onSendNow();
          setConfirmOpen(false);
        }}
      >
        <p>
          Um e-mail com o resumo de hoje será enviado ao coordenador
          {recipient ? (
            <>
              {" "}
              (<strong>{recipient}</strong>)
            </>
          ) : null}
          . O envio automático do fim do dia continua acontecendo normalmente.
        </p>
      </ConfirmDialog>
    </section>
  );
}
