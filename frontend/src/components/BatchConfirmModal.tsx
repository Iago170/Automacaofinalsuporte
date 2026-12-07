import { AlertTriangle, CheckCircle2, ChevronRight, Send, ShieldCheck } from "lucide-react";
import { useId, useState } from "react";
import { AUTHORIZATION_REASONS, PERFORMED_BY_NAME_MAX_LENGTH, ROLE_LABELS } from "../config/constants";
import type { AuthorizationType, BatchPreviewResponse, UserRole } from "../types/domain";
import { formatCnpj } from "../utils/cnpj";
import { Dialog } from "./Dialog";
import { SandboxedHtmlPreview } from "./SandboxedHtmlPreview";
import { btnPrimary, btnSecondary, inputBase, labelBase, hintBase } from "./ui";

interface BatchConfirmModalProps {
  preview: BatchPreviewResponse | null;
  userRole: UserRole;
  /** Nome do usuário logado: é quem fica na auditoria em PRODUÇÃO. */
  userName: string;
  executing: boolean;
  onClose: () => void;
  onConfirm: (payload: {
    authorizationType: AuthorizationType;
    reason?: string;
    notes?: string;
    allowAuthorizedResend?: boolean;
    performedByName?: string;
  }) => Promise<void>;
}

const OTHER_REASON = "__other__";

interface AuthOption {
  value: AuthorizationType;
  label: string;
  hint: string;
}

function authOptionsFor(role: UserRole): AuthOption[] {
  const roleLabel = ROLE_LABELS[role];
  if (role === "ADMIN" || role === "COORDENADOR") {
    return [
      {
        value: "COORDINATOR_AUTHORIZED",
        label: "Autorizo como coordenação",
        hint: `Fica registrado na auditoria em seu nome (${roleLabel}).`,
      },
      {
        value: "MANUAL_EXCEPTION",
        label: "Exceção manual",
        hint: "Para casos fora de qualquer regra (ex.: TMS manual homologado para o cliente).",
      },
    ];
  }
  return [
    {
      value: "OPERATOR_AUTHORIZED",
      label: "Eu autorizo este envio",
      hint: `Fica registrado na auditoria em seu nome (${roleLabel}), com o motivo abaixo.`,
    },
    {
      value: "COORDINATOR_AUTHORIZED",
      label: "O coordenador autorizou",
      hint: "Registra que a autorização veio da coordenação. Você continua registrado como quem enviou.",
    },
  ];
}

function Stat({ label, value, tone }: { label: string; value: number; tone: "good" | "bad" | "warn" }) {
  const toneClass =
    value === 0
      ? "text-slate-500"
      : tone === "good"
        ? "text-emerald-800"
        : tone === "bad"
          ? "text-rose-800"
          : "text-amber-900";
  return (
    <div className="px-4 py-2.5">
      <dt className="text-xs text-slate-600">{label}</dt>
      <dd className={`text-lg font-bold tabular-nums ${toneClass}`}>{value}</dd>
    </div>
  );
}

export function BatchConfirmModal({
  preview,
  userRole,
  userName,
  executing,
  onClose,
  onConfirm,
}: BatchConfirmModalProps) {
  const options = authOptionsFor(userRole);
  const [authType, setAuthType] = useState<AuthorizationType>(options[0].value);
  const [reasonChoice, setReasonChoice] = useState<string>(AUTHORIZATION_REASONS[0]);
  const [otherReason, setOtherReason] = useState<string>("");
  const [notes, setNotes] = useState<string>("");
  const [allowResend, setAllowResend] = useState<boolean>(false);
  const [performerName, setPerformerName] = useState<string>("");
  const ids = { reason: useId(), other: useId(), notes: useId(), auth: useId(), performer: useId() };

  if (!preview) return null;

  const hasExceptions = preview.exception_count > 0;
  const isTest = preview.environment_mode === "TEST";
  const isStub = preview.salesforce_mode.toLowerCase() !== "live";
  const isCoordinatorOrAdmin = userRole === "ADMIN" || userRole === "COORDENADOR";
  const firstValidPreview = preview.items.find((i) => i.email_html_preview);
  const testRecipient = preview.items.find((i) => i.effective_recipient)?.effective_recipient;

  const effectiveAuthType: AuthorizationType = hasExceptions ? authType : "STANDARD";
  const reason = reasonChoice === OTHER_REASON ? otherReason.trim() : reasonChoice;
  const missingReason = hasExceptions && !reason;
  // Homologação usa contas compartilhadas: o nome digitado identifica quem tombou.
  // Em produção o backend ignora este campo e registra o usuário logado.
  const missingPerformer = isTest && !performerName.trim();
  const blockingMessage = missingPerformer
    ? "Informe o nome de quem está tombando."
    : missingReason
      ? "Informe o motivo da exceção para continuar."
      : null;
  const total = preview.total_selected;

  return (
    <Dialog
      open
      onClose={onClose}
      locked={executing}
      size="xl"
      title={`Confirmar envio do lote · ${total} item(ns)`}
      description={
        <>
          Ambiente: <strong>{isTest ? "Teste (homologação)" : "Produção"}</strong> · Canal: Salesforce
          {isStub ? " (simulado)" : ""}
        </>
      }
      footer={
        <>
          {blockingMessage && (
            <span className="mr-auto text-xs font-semibold text-amber-900">{blockingMessage}</span>
          )}
          <button type="button" disabled={executing} onClick={onClose} className={btnSecondary}>
            Cancelar
          </button>
          <button
            type="button"
            disabled={executing || Boolean(blockingMessage)}
            onClick={() =>
              void onConfirm({
                authorizationType: effectiveAuthType,
                reason: effectiveAuthType === "STANDARD" ? undefined : reason,
                notes: notes.trim() || undefined,
                allowAuthorizedResend: allowResend,
                performedByName: isTest ? performerName.trim() : undefined,
              })
            }
            className={`${btnPrimary} px-4 py-2`}
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              {executing
                ? "Iniciando envio..."
                : isTest
                  ? `Enviar teste (${total})`
                  : `Enviar e finalizar ${total} item(ns)`}
            </span>
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <div
          className={`rounded-[var(--radius-ndd)] border p-3 text-sm leading-relaxed ${
            isTest ? "border-amber-300 bg-amber-50 text-amber-950" : "border-line bg-white text-ink"
          }`}
        >
          {isTest ? (
            <p>
              <strong>Isto é um teste.</strong> {preview.valid_email_count} e-mail(s) vão para o endereço de
              homologação{testRecipient ? ` (${testRecipient})` : ""}, não para os clientes. A planilha não é
              alterada e os itens continuam na fila.
            </p>
          ) : (
            <p>
              Ao confirmar, <strong>{preview.valid_email_count} e-mail(s) serão enviados aos clientes</strong> pelo
              Salesforce. A planilha passa para <strong>Implantação finalizada</strong> na gravação diária programada
              (horário em Configurações), não no momento do envio.
              E-mails enviados não podem ser desfeitos.
            </p>
          )}
          {isStub && (
            <p className="mt-1 text-xs">O Salesforce está simulado: nenhum e-mail sai de verdade.</p>
          )}
        </div>

        <dl className="rounded-[var(--radius-ndd)] grid grid-cols-2 divide-x divide-y divide-[var(--border-crisp)] border border-[var(--border-crisp)] sm:grid-cols-4 sm:divide-y-0">
          <Stat label="Serão enviados" value={preview.valid_email_count} tone="good" />
          <Stat label="Sem e-mail (vão falhar)" value={preview.missing_email_count} tone="bad" />
          <Stat label="Exceções" value={preview.exception_count} tone="warn" />
          <Stat label="Já tombados antes" value={preview.already_dispatched_count} tone="warn" />
        </dl>

        {preview.missing_email_count > 0 && (
          <p className="flex items-start gap-2 text-xs text-rose-900">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {preview.missing_email_count} item(ns) sem e-mail válido no Salesforce vão registrar falha individual.
            Os demais seguem normalmente.
          </p>
        )}

        {hasExceptions ? (
          <fieldset className="rounded-[var(--radius-ndd)] space-y-3 border border-[var(--border-crisp)] bg-white p-3">
            <legend className="px-1 text-sm font-bold text-ink">
              {preview.exception_count} item(ns) fora da fila padrão
            </legend>
            <p className="text-xs text-slate-700">
              Bloqueados, só manual (nddPay), stand-by ou já tombados podem ser enviados. Escolha quem autoriza e o motivo: tudo
              fica registrado na auditoria.
            </p>

            <div role="radiogroup" aria-labelledby={ids.auth} className="grid gap-2 sm:grid-cols-2">
              <span id={ids.auth} className="sr-only">
                Quem autoriza a exceção
              </span>
              {options.map((opt) => (
                <label
                  key={opt.value}
                  className={`rounded-[var(--radius-ndd)] flex cursor-pointer items-start gap-2 border bg-white p-2.5 ${
                    authType === opt.value ? "border-ink ring-1 ring-ink" : "border-[var(--border-crisp)]"
                  }`}
                >
                  <input
                    type="radio"
                    name="authorization-type"
                    value={opt.value}
                    checked={authType === opt.value}
                    onChange={() => setAuthType(opt.value)}
                    className="mt-0.5 accent-ink"
                  />
                  <span>
                    <span className="block text-xs font-semibold text-slate-900">{opt.label}</span>
                    <span className="block text-xs text-slate-600">{opt.hint}</span>
                  </span>
                </label>
              ))}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor={ids.reason} className={labelBase}>
                  Motivo da exceção
                </label>
                <select
                  id={ids.reason}
                  value={reasonChoice}
                  onChange={(e) => setReasonChoice(e.target.value)}
                  className={inputBase}
                >
                  {AUTHORIZATION_REASONS.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                  <option value={OTHER_REASON}>Outro motivo...</option>
                </select>
              </div>
              {reasonChoice === OTHER_REASON && (
                <div>
                  <label htmlFor={ids.other} className={labelBase}>
                    Descreva o motivo
                  </label>
                  <input
                    id={ids.other}
                    type="text"
                    autoFocus
                    value={otherReason}
                    onChange={(e) => setOtherReason(e.target.value)}
                    maxLength={300}
                    className={inputBase}
                  />
                </div>
              )}
            </div>
          </fieldset>
        ) : (
          <p className="flex items-center gap-2 text-xs text-slate-700">
            <ShieldCheck className="h-4 w-4 text-emerald-700" aria-hidden="true" />
            Lote padrão: todos os itens estão em &quot;Prontos para tombar&quot;. Não precisa de autorização extra.
          </p>
        )}

        {isTest ? (
          <div>
            <label htmlFor={ids.performer} className={labelBase}>
              Quem está tombando
            </label>
            <input
              id={ids.performer}
              type="text"
              value={performerName}
              onChange={(e) => setPerformerName(e.target.value)}
              maxLength={PERFORMED_BY_NAME_MAX_LENGTH}
              autoComplete="name"
              placeholder="Nome e sobrenome"
              aria-required="true"
              className={inputBase}
            />
            <p className={hintBase}>Homologação: este nome vai para a auditoria como responsável pelo tombamento.</p>
          </div>
        ) : (
          <p className="text-xs text-slate-700">
            Registrado na auditoria em nome de <strong>{userName}</strong> (usuário logado).
          </p>
        )}

        <div>
          <label htmlFor={ids.notes} className={labelBase}>
            Observação <span className="font-normal text-slate-500">(opcional)</span>
          </label>
          <input
            id={ids.notes}
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            maxLength={500}
            placeholder="Ex.: lote da manhã, conferido com a coordenação"
            className={inputBase}
          />
          <p className={hintBase}>Fica registrada na auditoria junto com o lote.</p>
        </div>

        {preview.already_dispatched_count > 0 && isCoordinatorOrAdmin && (
          <label className="rounded-[var(--radius-ndd)] flex items-start gap-2 border border-[var(--border-crisp)] p-2.5 text-xs">
            <input
              type="checkbox"
              checked={allowResend}
              onChange={(e) => setAllowResend(e.target.checked)}
              className="mt-0.5 accent-ink"
            />
            <span>
              <strong>Autorizar reenvio</strong> para {preview.already_dispatched_count} item(ns) já tombado(s)
              anteriormente. Sem isso, eles são ignorados e não recebem e-mail de novo.
            </span>
          </label>
        )}

        <div>
          <h3 className="mb-1.5 text-sm font-bold text-slate-900">Itens do lote</h3>
          <div className="rounded-[var(--radius-ndd)] max-h-56 overflow-y-auto border border-[var(--border-crisp)]">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="sticky top-0 bg-slate-50 font-bold text-slate-600 uppercase">
                <tr>
                  <th className="px-2.5 py-1.5">CNPJ</th>
                  <th className="px-2.5 py-1.5">Pedido</th>
                  <th className="px-2.5 py-1.5">Cliente</th>
                  <th className="px-2.5 py-1.5">{isTest ? "Destinatário (teste)" : "Destinatário"}</th>
                  <th className="px-2.5 py-1.5">Situação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {preview.items.map((item) => (
                  <tr key={item.item_id}>
                    <td className="px-2.5 py-1.5 font-mono whitespace-nowrap tabular-nums">
                      {formatCnpj(item.cnpj_normalized)}
                    </td>
                    <td className="px-2.5 py-1.5 font-semibold whitespace-nowrap">{item.order_number}</td>
                    <td className="px-2.5 py-1.5">
                      {item.client_name}
                      {item.is_exception_item && (
                        <span className="rounded-[var(--radius-ndd)] ml-1.5 border border-amber-300 bg-amber-50 px-1 text-xs font-semibold text-amber-900">
                          Exceção
                        </span>
                      )}
                    </td>
                    <td className="px-2.5 py-1.5">
                      {item.effective_recipient || <span className="font-semibold text-rose-700">Sem e-mail</span>}
                    </td>
                    <td className="px-2.5 py-1.5">
                      {item.warnings.length > 0 ? (
                        <span className="text-amber-900">{item.warnings.join(" · ")}</span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-emerald-800">
                          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                          OK
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {firstValidPreview && (
          <details className="rounded-[var(--radius-ndd)] group border border-[var(--border-crisp)]">
            <summary className="flex cursor-pointer list-none items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50">
              <ChevronRight className="h-3.5 w-3.5 transition-transform group-open:rotate-90" aria-hidden="true" />
              Ver prévia do e-mail
              <span className="font-normal text-slate-500">· {firstValidPreview.email_subject}</span>
            </summary>
            <SandboxedHtmlPreview
              html={firstValidPreview.email_html_preview}
              title="Prévia do e-mail ao cliente"
              className="h-64 border-t border-slate-200"
            />
          </details>
        )}
      </div>
    </Dialog>
  );
}
