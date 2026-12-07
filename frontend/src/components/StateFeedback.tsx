import { AlertTriangle, Inbox, Loader2 } from "lucide-react";
import { btnSecondary, focusRing } from "./ui";

interface LoadingStateProps {
  message?: string;
}

export function LoadingState({ message = "Carregando dados..." }: LoadingStateProps) {
  return (
    <div role="status" className="rounded-[var(--radius-ndd)] flex items-center justify-center gap-3 border border-[var(--border-crisp)] bg-white p-8 text-sm text-[var(--text-muted)]">
      <Loader2 className="h-4 w-4 animate-spin text-ink" />
      <span>{message}</span>
    </div>
  );
}

interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="rounded-[var(--radius-ndd)] flex flex-wrap items-center justify-between gap-3 border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
    >
      <div className="flex items-center gap-2">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className={`rounded-[var(--radius-ndd)] border border-rose-400 bg-white px-3 py-1 text-xs font-semibold text-rose-900 hover:bg-rose-100 ${focusRing}`}
        >
          Tentar novamente
        </button>
      )}
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  description: string;
  action?: { label: string; onClick: () => void };
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="rounded-[var(--radius-ndd)] flex flex-col items-center justify-center border border-[var(--border-crisp)] bg-white px-6 py-12 text-center">
      <Inbox className="mb-2 h-6 w-6 text-slate-400" aria-hidden="true" />
      <p className="text-sm font-semibold text-slate-900">{title}</p>
      <p className="mt-1 max-w-md text-xs text-slate-600">{description}</p>
      {action && (
        <button type="button" onClick={action.onClick} className={`${btnSecondary} mt-4`}>
          {action.label}
        </button>
      )}
    </div>
  );
}
