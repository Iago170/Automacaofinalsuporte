import type { ReactNode } from "react";
import { Dialog } from "./Dialog";
import { btnDanger, btnPrimary, btnSecondary } from "./ui";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  children: ReactNode;
  confirmLabel: string;
  tone?: "primary" | "danger";
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

/** Confirmação curta para ações que mudam dados de outras pessoas ou disparam e-mails. */
export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel,
  tone = "primary",
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  return (
    <Dialog
      open={open}
      onClose={onCancel}
      title={title}
      size="sm"
      locked={busy}
      initialFocus="[data-cancel]"
      footer={
        <>
          <button type="button" data-cancel onClick={onCancel} disabled={busy} className={btnSecondary}>
            Cancelar
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={busy}
            className={tone === "danger" ? btnDanger : btnPrimary}
          >
            {busy ? "Aguarde..." : confirmLabel}
          </button>
        </>
      }
    >
      <div className="space-y-2 text-sm leading-relaxed text-slate-700">{children}</div>
    </Dialog>
  );
}
