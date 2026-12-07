import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Clock,
  Eye,
  Mail,
  RotateCcw,
} from "lucide-react";
import { isSelectable } from "../utils/onboardingRules";
import { useEffect, useMemo, useRef, useState, type MouseEvent } from "react";
import { PAGE_SIZE } from "../config/constants";
import type { OnboardingItem } from "../types/domain";
import { formatCnpj } from "../utils/cnpj";
import { formatEligibleElapsed } from "../utils/formatters";
import { VerdictBadge } from "./VerdictBadge";
import { btnSecondary, btnSmall, focusRing } from "./ui";

type SortKey = "client" | "tms" | "eligible";

interface OnboardingTableProps {
  items: OnboardingItem[];
  selectedIds: Set<string>;
  canOperate: boolean;
  onToggleSelect: (item: OnboardingItem) => void;
  onToggleSelectAll: () => void;
  onOpenDetail: (item: OnboardingItem) => void;
  onDeferItem: (item: OnboardingItem) => void;
  onRestoreItem: (item: OnboardingItem) => void;
  /** Seleção de intervalo (Shift + clique). */
  onSelectRange?: (items: OnboardingItem[], checked: boolean) => void;
  /** Itens que "Selecionar todos" marca; por padrão, todos os selecionáveis visíveis. */
  selectAllTargets?: OnboardingItem[];
  busyItemId?: string | null;
  dimmed?: boolean;
  /** Muda quando a aba ou a busca mudam; volta para a primeira página. */
  resetKey?: string;
  /** id da aba que controla esta tabela. */
  labelledBy?: string;
}

function isLocked(item: OnboardingItem): boolean {
  return !isSelectable(item);
}

function compareItems(a: OnboardingItem, b: OnboardingItem, key: SortKey): number {
  if (key === "client") return a.client_name.localeCompare(b.client_name, "pt-BR");
  if (key === "tms") return (a.tms_name || "").localeCompare(b.tms_name || "", "pt-BR");
  // Elegível: o mais antigo primeiro (há mais tempo esperando).
  const ta = a.eligible_since ? new Date(a.eligible_since).getTime() : Number.POSITIVE_INFINITY;
  const tb = b.eligible_since ? new Date(b.eligible_since).getTime() : Number.POSITIVE_INFINITY;
  return ta - tb;
}

export function OnboardingTable({
  items,
  selectedIds,
  canOperate,
  onToggleSelect,
  onToggleSelectAll,
  onOpenDetail,
  onDeferItem,
  onRestoreItem,
  onSelectRange,
  selectAllTargets,
  busyItemId = null,
  dimmed = false,
  resetKey = "",
  labelledBy,
}: OnboardingTableProps) {
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 } | null>(null);
  const [page, setPage] = useState(0);
  const lastClickedIndex = useRef<number | null>(null);
  const headerCheckboxRef = useRef<HTMLInputElement>(null);

  const sortedItems = useMemo(() => {
    if (!sort) return items;
    return [...items].sort((a, b) => compareItems(a, b, sort.key) * sort.dir);
  }, [items, sort]);

  const pageCount = Math.max(1, Math.ceil(sortedItems.length / PAGE_SIZE));
  useEffect(() => {
    setPage(0);
    lastClickedIndex.current = null;
  }, [resetKey, sort]);
  const safePage = Math.min(page, pageCount - 1);
  const pageStart = safePage * PAGE_SIZE;
  const pageItems = sortedItems.slice(pageStart, pageStart + PAGE_SIZE);

  const targets = selectAllTargets ?? items.filter((i) => !isLocked(i));
  const selectedTargets = targets.filter((i) => selectedIds.has(i.id)).length;
  const allSelected = targets.length > 0 && selectedTargets === targets.length;
  const someSelected = selectedTargets > 0 && !allSelected;

  useEffect(() => {
    if (headerCheckboxRef.current) headerCheckboxRef.current.indeterminate = someSelected;
  }, [someSelected]);

  const handleRowCheckbox = (e: MouseEvent<HTMLInputElement>, item: OnboardingItem, index: number) => {
    const globalIndex = pageStart + index;
    if (e.shiftKey && onSelectRange && lastClickedIndex.current !== null) {
      const [from, to] = [lastClickedIndex.current, globalIndex].sort((x, y) => x - y);
      const range = sortedItems.slice(from, to + 1).filter((i) => !isLocked(i));
      onSelectRange(range, !selectedIds.has(item.id));
    } else {
      onToggleSelect(item);
    }
    lastClickedIndex.current = globalIndex;
  };

  const toggleSort = (key: SortKey) => {
    setSort((prev) => {
      if (!prev || prev.key !== key) return { key, dir: 1 };
      if (prev.dir === 1) return { key, dir: -1 };
      return null;
    });
  };

  const sortHeader = (key: SortKey, label: string) => {
    const active = sort?.key === key;
    const Icon = !active ? ArrowUpDown : sort.dir === 1 ? ArrowUp : ArrowDown;
    return (
      <th
        className="px-3 py-2.5 text-left"
        aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
      >
        <button
          type="button"
          onClick={() => toggleSort(key)}
          className={`text-left tracking-wider uppercase hover:text-ink ${focusRing}`}
        >
          {/* Rótulo e ícone como texto corrido: em rótulos que quebram linha, o ícone segue a última palavra. */}
          {label}
          <Icon
            className={`ml-1 inline-block h-3 w-3 align-[-2px] ${active ? "text-ink" : "text-slate-400"}`}
            aria-hidden="true"
          />
        </button>
      </th>
    );
  };

  const stickyBg = (checked: boolean) => (checked ? "bg-select" : "bg-white group-hover:bg-ground");

  return (
    <div
      id="fila-tombamento-tabela"
      role="tabpanel"
      aria-labelledby={labelledBy}
      aria-label={labelledBy ? undefined : "Itens da fila"}
      className={`overflow-hidden rounded-[var(--radius-ndd)] border border-line bg-white transition-opacity ${dimmed ? "opacity-60" : ""}`}
      aria-busy={dimmed}
    >
      <div className="overflow-auto md:max-h-[calc(100vh-17rem)] md:min-h-[16rem]">
        <table className="w-full border-separate border-spacing-0 text-left text-xs max-md:block">
          <thead className="sticky top-0 z-20 bg-ground max-md:hidden text-xs font-bold tracking-wider text-muted uppercase">
            <tr className="[&>th]:border-b [&>th]:border-[var(--border-crisp)]">
              <th className="sticky left-0 z-10 w-10 bg-ground px-3 py-2.5">
                <input
                  ref={headerCheckboxRef}
                  type="checkbox"
                  aria-label="Selecionar todos"
                  title="Seleciona os itens prontos visíveis. Exceções são marcadas uma a uma."
                  disabled={!canOperate || targets.length === 0}
                  checked={allSelected}
                  onChange={onToggleSelectAll}
                  className="accent-ink"
                />
              </th>
              <th className="px-3 py-2.5">CNPJ</th>
              <th className="px-3 py-2.5">Pedido / Produto</th>
              {sortHeader("client", "Cliente · contato Salesforce")}
              {sortHeader("tms", "TMS")}
              <th className="px-3 py-2.5">Status na planilha</th>
              {sortHeader("eligible", "Veredito · elegível")}
              <th className="sticky right-0 z-10 bg-ground px-3 py-2.5 text-right">Ações</th>
            </tr>
          </thead>
          <tbody className="max-md:block">
            {pageItems.map((item, index) => {
              const locked = isLocked(item);
              const checked = selectedIds.has(item.id);
              const busy = busyItemId === item.id;
              return (
                <tr
                  key={item.id}
                  className={`group [&>td]:border-b [&>td]:border-slate-200 max-md:grid max-md:grid-cols-[28px_minmax(0,1fr)] max-md:gap-x-2 max-md:gap-y-1.5 max-md:border-b max-md:border-slate-200 max-md:p-3 max-md:[&>td]:border-0 max-md:[&>td]:p-0 ${checked ? "bg-select" : "hover:bg-ground"}`}
                >
                  <td className={`z-[1] px-3 py-2.5 max-md:row-span-4 max-md:pt-0.5 md:sticky md:left-0 ${stickyBg(checked)}`}>
                    <input
                      type="checkbox"
                      aria-label={`Selecionar ${item.client_name} pedido ${item.order_number}`}
                      title={locked ? "Hypercare/VIP: protegido, não pode ser tombado pelo sistema." : undefined}
                      disabled={!canOperate || locked}
                      checked={checked}
                      onClick={(e) => handleRowCheckbox(e, item, index)}
                      onChange={() => {}}
                      className="accent-ink"
                    />
                  </td>
                  <td className="px-3 py-2.5 font-mono whitespace-nowrap text-slate-800 tabular-nums max-md:col-start-2 max-md:font-semibold">
                    {formatCnpj(item.cnpj_normalized)}
                  </td>
                  <td className="max-w-[9rem] px-3 py-2.5 max-md:col-start-2 max-md:flex max-md:max-w-none max-md:gap-2">
                    <span className="block font-semibold break-all text-slate-900 tabular-nums">{item.order_number}</span>
                    <span className="block whitespace-nowrap text-slate-600">{item.product}</span>
                  </td>
                  <td className="max-w-[240px] min-w-[170px] px-3 py-2.5 max-md:col-start-2 max-md:max-w-none">
                    <span className="line-clamp-2 font-medium text-slate-900" title={item.client_name}>
                      {item.client_name}
                    </span>
                    {item.salesforce_contact_email ? (
                      <span
                        className="mt-0.5 flex items-center gap-1.5 text-slate-600"
                        title={item.salesforce_contact_email}
                      >
                        <Mail className="h-3.5 w-3.5 shrink-0 text-emerald-700" aria-hidden="true" />
                        <span className="truncate">{item.salesforce_contact_email}</span>
                      </span>
                    ) : (
                      <span className="mt-0.5 flex items-center gap-1.5 font-semibold text-rose-700">
                        <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        Sem e-mail no Salesforce
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2.5 whitespace-nowrap text-slate-700 max-md:hidden">{item.tms_name || "—"}</td>
                  <td className="max-w-[220px] min-w-[150px] px-3 py-2.5 text-slate-700 max-md:hidden">
                    {item.spreadsheet_status}
                    {item.deferred_for_date && (
                      <span className="mt-0.5 block text-xs font-semibold text-amber-800">Adiado hoje</span>
                    )}
                  </td>
                  <td className="px-3 py-2.5 whitespace-nowrap max-md:col-start-2">
                    <VerdictBadge status={item.operational_status} ruleCode={item.applied_rule_code} />
                    {item.eligible_since && (
                      <span className="mt-1 block text-slate-600 tabular-nums">
                        Elegível {formatEligibleElapsed(item.eligible_since)}
                      </span>
                    )}
                  </td>
                  <td className={`z-[1] px-3 py-2.5 text-right max-md:col-span-2 max-md:mt-1 max-md:text-left md:sticky md:right-0 ${stickyBg(checked)}`}>
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => onOpenDetail(item)}
                        aria-label={`Ver detalhes de ${item.client_name} pedido ${item.order_number}`}
                        className={`${btnSecondary} ${btnSmall}`}
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Detalhes</span>
                      </button>
                      {canOperate && !item.deferred_for_date && item.operational_status === "READY_FOR_HANDOFF" && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => onDeferItem(item)}
                          title="Tira do lote de hoje. O item continua elegível e volta amanhã."
                          className={`${btnSecondary} ${btnSmall}`}
                        >
                          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Adiar</span>
                        </button>
                      )}
                      {canOperate && item.deferred_for_date && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => onRestoreItem(item)}
                          title="Devolve o item para o lote de hoje."
                          className={`${btnSecondary} ${btnSmall}`}
                        >
                          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{busy ? "Restaurando..." : "Restaurar"}</span>
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-crisp)] px-3 py-2 text-xs text-slate-600">
        <span className="tabular-nums">
          {sortedItems.length === 0
            ? "Nenhum item"
            : `Mostrando ${pageStart + 1}–${pageStart + pageItems.length} de ${sortedItems.length}`}
          {canOperate && onSelectRange && (
            <span className="ml-3 text-slate-500">Dica: Shift + clique seleciona um intervalo.</span>
          )}
        </span>
        {pageCount > 1 && (
          <nav aria-label="Paginação" className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setPage(Math.max(0, safePage - 1))}
              disabled={safePage === 0}
              aria-label="Página anterior"
              className={`${btnSecondary} ${btnSmall}`}
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </button>
            <span className="tabular-nums">
              Página {safePage + 1} de {pageCount}
            </span>
            <button
              type="button"
              onClick={() => setPage(Math.min(pageCount - 1, safePage + 1))}
              disabled={safePage >= pageCount - 1}
              aria-label="Próxima página"
              className={`${btnSecondary} ${btnSmall}`}
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </nav>
        )}
      </div>
    </div>
  );
}
