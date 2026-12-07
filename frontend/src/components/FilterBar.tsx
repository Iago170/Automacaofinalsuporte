import { Info, Loader2, Search, X } from "lucide-react";
import { useEffect, useRef, type KeyboardEvent } from "react";
import {
  STATUS_FILTER_TABS,
  STATUS_MODULE_STYLES,
  STATUS_TAB_GROUP_LABELS,
  type StatusTabGroup,
} from "../config/constants";
import type { OnboardingSummaryCounts, TmsRegistryItem } from "../types/domain";
import { TmsExclusionFilter } from "./TmsExclusionFilter";
import { focusRing } from "./ui";

interface FilterBarProps {
  statusFilter: string;
  onStatusFilterChange: (next: string) => void;
  search: string;
  onSearchChange: (next: string) => void;
  refreshing: boolean;
  includeDeferredToday: boolean;
  onToggleDeferredToday: (next: boolean) => void;
  counts: OnboardingSummaryCounts | null;
  tmsList: TmsRegistryItem[];
  excludedTms: string[];
  updatingTms: boolean;
  canEditTms: boolean;
  onApplyTmsExclusions: (nextExcluded: string[]) => Promise<void>;
}

function getTabCount(id: string, counts: OnboardingSummaryCounts | null): number | null {
  if (!counts) return null;
  switch (id) {
    case "READY_FOR_HANDOFF":
      return counts.ready_for_handoff;
    case "STANDBY":
      return counts.standby;
    case "MANUAL_REQUIRED":
      return counts.manual_required;
    case "BLOCKED":
      return counts.blocked;
    case "PROTECTED":
      return counts.protected;
    case "DISPATCHED":
      return counts.dispatched;
    case "OPEN_ALL":
      return (
        counts.ready_for_handoff +
        counts.standby +
        counts.manual_required +
        counts.blocked +
        counts.protected +
        counts.skipped
      );
    default:
      return null;
  }
}

const GROUP_ORDER: StatusTabGroup[] = ["primary", "attention", "other"];

export function FilterBar({
  statusFilter,
  onStatusFilterChange,
  search,
  onSearchChange,
  refreshing,
  includeDeferredToday,
  onToggleDeferredToday,
  counts,
  tmsList,
  excludedTms,
  updatingTms,
  canEditTms,
  onApplyTmsExclusions,
}: FilterBarProps) {
  const searchRef = useRef<HTMLInputElement>(null);
  const activeTab = STATUS_FILTER_TABS.find((t) => t.id === statusFilter);

  // Atalho "/" para focar a busca, como em ferramentas de busca comuns.
  useEffect(() => {
    const handler = (e: globalThis.KeyboardEvent) => {
      if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
      const el = document.activeElement as HTMLElement | null;
      const typing =
        el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
      const visible = searchRef.current?.offsetParent !== null;
      if (typing || !visible || document.querySelector('[role="dialog"]')) return;
      e.preventDefault();
      searchRef.current?.focus();
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, []);

  // Setas esquerda/direita movem entre as abas (padrão WAI-ARIA de tablist).
  const handleTabKey = (e: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const delta = e.key === "ArrowRight" ? 1 : -1;
    const next = STATUS_FILTER_TABS[(index + delta + STATUS_FILTER_TABS.length) % STATUS_FILTER_TABS.length];
    onStatusFilterChange(next.id);
    document.getElementById(`status-tab-${next.id}`)?.focus();
  };

  return (
    <section className="space-y-4" aria-label="Filtros da fila">
      <div role="tablist" aria-label="Situação dos itens" className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-stretch sm:gap-x-6 sm:gap-y-4">
        {GROUP_ORDER.map((group) => (
          <div key={group} role="presentation" className="contents sm:flex sm:min-w-0 sm:flex-col sm:gap-1.5">
            <span className="hidden text-xs font-semibold text-muted sm:block" aria-hidden="true">
              {STATUS_TAB_GROUP_LABELS[group]}
            </span>
            <div role="presentation" className="contents sm:flex sm:flex-wrap sm:gap-2">
              {STATUS_FILTER_TABS.filter((t) => t.group === group).map((tab) => {
                const index = STATUS_FILTER_TABS.indexOf(tab);
                const active = statusFilter === tab.id;
                const count = getTabCount(tab.id, counts);
                const style = STATUS_MODULE_STYLES[tab.id] ?? STATUS_MODULE_STYLES.OPEN_ALL;
                return (
                  <button
                    key={tab.id}
                    id={`status-tab-${tab.id}`}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    aria-controls="fila-tombamento-tabela"
                    tabIndex={active ? 0 : -1}
                    onClick={() => onStatusFilterChange(tab.id)}
                    onKeyDown={(e) => handleTabKey(e, index)}
                    title={tab.description}
                    className={`flex min-w-0 flex-col items-start gap-2.5 rounded-[var(--radius-ndd)] border px-3.5 py-3 text-left transition-[background-color,border-color,color] duration-200 ease-out sm:min-w-[136px] ${focusRing} ${
                      active ? style.active : style.idle
                    }`}
                  >
                    <span className="flex items-center gap-2 text-xs font-semibold">
                      <span
                        className={`ndd-module ndd-module--lg ${active ? "bg-current opacity-80" : style.mark}`}
                        aria-hidden="true"
                      />
                      {tab.label}
                    </span>
                    <span className="text-[28px] leading-none font-extrabold tracking-tight tabular-nums">
                      {count ?? "–"}
                      <span className="sr-only"> itens</span>
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {activeTab?.description && (
        <p className="flex items-start gap-1.5 text-xs text-muted">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
          <span>{activeTab.description}</span>
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-ndd)] border border-line bg-white p-3">
        <div className="relative max-w-md min-w-[280px] flex-1">
          <label htmlFor="fila-busca" className="sr-only">
            Buscar na fila
          </label>
          <Search className="pointer-events-none absolute top-2.5 left-3 h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
          <input
            id="fila-busca"
            ref={searchRef}
            type="search"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape" && search) {
                e.preventDefault();
                onSearchChange("");
              }
            }}
            placeholder="Buscar CNPJ, pedido, cliente, TMS ou status"
            className="w-full rounded-[var(--radius-ndd)] border border-line bg-white py-2 pr-16 pl-9 text-xs text-slate-900 placeholder:text-slate-500 focus:border-ndd-violet focus:ring-2 focus:ring-ndd-violet/25 focus:outline-none [&::-webkit-search-cancel-button]:hidden"
          />
          <div className="absolute top-1.5 right-2 flex items-center gap-1">
            {refreshing && <Loader2 className="h-3.5 w-3.5 animate-spin text-ink" aria-label="Atualizando" />}
            {search ? (
              <button
                type="button"
                onClick={() => {
                  onSearchChange("");
                  searchRef.current?.focus();
                }}
                aria-label="Limpar busca"
                className={`p-1 text-slate-500 hover:text-slate-900 ${focusRing}`}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            ) : (
              <kbd className="rounded border border-line bg-ground px-1.5 text-xs text-slate-500" title="Pressione / para buscar">
                /
              </kbd>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={includeDeferredToday}
              onChange={(e) => onToggleDeferredToday(e.target.checked)}
              className="accent-ink"
            />
            <span>Mostrar adiados hoje ({counts?.deferred_today ?? 0})</span>
          </label>

          <TmsExclusionFilter
            tmsList={tmsList}
            excludedTms={excludedTms}
            updating={updatingTms}
            canEdit={canEditTms}
            onApplyExclusions={onApplyTmsExclusions}
          />
        </div>
      </div>

      {excludedTms.length > 0 && (
        <div className="rounded-[var(--radius-ndd)] border border-ndd-violet/40 bg-ndd-violet-tint px-3 py-2 text-xs text-ink">
          <strong>Regra global, vale para toda a equipe:</strong> {excludedTms.length} TMS bloqueado(s) do
          tombamento padrão ({excludedTms.join(", ")}). Itens desses TMS ficam em{" "}
          <em>Bloqueados</em> e só saem se o TMS for liberado ou se forem enviados como exceção.
        </div>
      )}
    </section>
  );
}
