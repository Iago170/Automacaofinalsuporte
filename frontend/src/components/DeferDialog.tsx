import { Clock } from "lucide-react";
import { useEffect, useId, useState } from "react";
import type { OnboardingItem } from "../types/domain";
import { Dialog } from "./Dialog";
import { btnPrimary, btnSecondary, inputBase, labelBase, focusRing } from "./ui";

const QUICK_REASONS = [
  "Validar com o cliente antes de tombar",
  "Aguardando ajuste cadastral",
  "Contato do Salesforce precisa ser revisado",
  "Rever no próximo lote",
] as const;

interface DeferDialogProps {
  item: OnboardingItem | null;
  busy: boolean;
  onCancel: () => void;
  onConfirm: (item: OnboardingItem, reason: string) => Promise<void>;
}

export function DeferDialog({ item, busy, onCancel, onConfirm }: DeferDialogProps) {
  const [reason, setReason] = useState<string>(QUICK_REASONS[0]);
  const reasonId = useId();

  useEffect(() => {
    if (item) setReason(QUICK_REASONS[0]);
  }, [item]);

  if (!item) return null;

  const trimmed = reason.trim();

  const submit = async () => {
    if (!trimmed) return;
    try {
      await onConfirm(item, trimmed);
    } catch {
      // O aviso de erro já foi exibido; mantém o diálogo aberto para nova tentativa.
    }
  };

  return (
    <Dialog
      open
      onClose={onCancel}
      locked={busy}
      size="sm"
      title="Adiar do lote de hoje"
      description={
        <>
          <strong>{item.client_name}</strong> · Pedido {item.order_number} · {item.product}
        </>
      }
      footer={
        <>
          <button type="button" onClick={onCancel} disabled={busy} className={btnSecondary}>
            Cancelar
          </button>
          <button
            type="button"
            onClick={() => void submit()}
            disabled={busy || !trimmed}
            className={btnPrimary}
          >
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            {busy ? "Adiando..." : "Adiar item"}
          </button>
        </>
      }
    >
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <p className="text-slate-700">
          O item sai do lote de hoje, <strong>continua elegível</strong> e volta para a fila amanhã. Nada é
          enviado ao cliente.
        </p>

        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Motivos frequentes">
          {QUICK_REASONS.map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setReason(r)}
              aria-pressed={reason === r}
              className={`rounded-[var(--radius-ndd)] border px-2 py-1 text-xs ${focusRing} ${
                reason === r
                  ? "border-ink bg-select font-semibold text-ink"
                  : "border-[var(--border-crisp)] bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {r}
            </button>
          ))}
        </div>

        <div>
          <label htmlFor={reasonId} className={labelBase}>
            Motivo (fica registrado na auditoria)
          </label>
          <input
            id={reasonId}
            data-autofocus
            type="text"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            maxLength={300}
            required
            className={inputBase}
          />
        </div>
      </form>
    </Dialog>
  );
}
