import { ChevronDown, FilterX, Globe2, Search } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { TmsRegistryItem } from "../types/domain";
import { btnPrimary, btnSecondary, btnSmall, focusRing } from "./ui";

interface TmsExclusionFilterProps {
  tmsList: TmsRegistryItem[];
  excludedTms: string[];
  updating: boolean;
  canEdit: boolean;
  onApplyExclusions: (nextExcluded: string[]) => Promise<void>;
}

export function TmsExclusionFilter({
  tmsList,
  excludedTms,
  updating,
  canEdit,
  onApplyExclusions,
}: TmsExclusionFilterProps) {
  const [open, setOpen] = useState(false);
  const [tmsQuery, setTmsQuery] = useState("");
  const [draftExcluded, setDraftExcluded] = useState<Set<string>>(
    () => new Set(excludedTms.map((n) => n.toUpperCase()))
  );
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelId = useId();
  const titleId = useId();

  const close = () => {
    setOpen(false);
    setTmsQuery("");
    triggerRef.current?.focus();
  };

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        close();
      }
    };
    const onDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) close();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const handleToggleOpen = () => {
    if (open) {
      close();
      return;
    }
    setDraftExcluded(new Set(excludedTms.map((n) => n.toUpperCase())));
    setOpen(true);
  };

  // Bloqueados primeiro, depois os que têm itens aptos, depois o resto em ordem alfabética.
  const filteredTms = useMemo(() => {
    const q = tmsQuery.trim().toLowerCase();
    const excludedNow = new Set(excludedTms.map((n) => n.toUpperCase()));
    return tmsList
      .filter((t) => !q || t.name.toLowerCase().includes(q))
      .sort((a, b) => {
        const ea = excludedNow.has(a.name.toUpperCase()) ? 1 : 0;
        const eb = excludedNow.has(b.name.toUpperCase()) ? 1 : 0;
        if (ea !== eb) return eb - ea;
        if (a.ready_before_filter_count !== b.ready_before_filter_count) {
          return b.ready_before_filter_count - a.ready_before_filter_count;
        }
        return a.name.localeCompare(b.name, "pt-BR");
      });
  }, [tmsList, tmsQuery, excludedTms]);

  const toggleName = (name: string) => {
    const upper = name.toUpperCase();
    setDraftExcluded((prev) => {
      const next = new Set(prev);
      if (next.has(upper)) next.delete(upper);
      else next.add(upper);
      return next;
    });
  };

  const currentSet = new Set(excludedTms.map((n) => n.toUpperCase()));
  const dirty =
    draftExcluded.size !== currentSet.size || [...draftExcluded].some((n) => !currentSet.has(n));

  const handleSave = async () => {
    const selectedCanonicalNames = tmsList
      .filter((t) => draftExcluded.has(t.name.toUpperCase()))
      .map((t) => t.name);
    try {
      await onApplyExclusions(selectedCanonicalNames);
      close();
    } catch {
      // O erro já aparece como aviso; o painel continua aberto para nova tentativa.
    }
  };

  return (
    <div className="relative" ref={rootRef}>
      <button
        ref={triggerRef}
        type="button"
        onClick={handleToggleOpen}
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        className={`rounded-[var(--radius-ndd)] inline-flex items-center gap-2 border px-3 py-1.5 text-xs font-semibold ${focusRing} ${
          excludedTms.length > 0
            ? "border-ink bg-select text-ink"
            : "border-[var(--border-crisp)] bg-white text-slate-800 hover:bg-slate-50"
        }`}
      >
        <FilterX className="h-3.5 w-3.5" aria-hidden="true" />
        <span>
          Filtro de TMS (regra global):{" "}
          {excludedTms.length > 0 ? `${excludedTms.length} bloqueado(s)` : "nenhum bloqueado"}
        </span>
        <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
      </button>

      {open && (
        <div
          id={panelId}
          role="dialog"
          aria-labelledby={titleId}
          className="rounded-[var(--radius-ndd)] absolute right-0 z-40 mt-1 w-[26rem] border border-[var(--border-crisp)] bg-white p-3 shadow-[0_12px_32px_-12px_rgba(15,23,42,0.35)]"
        >
          <p id={titleId} className="text-sm font-bold text-slate-900">
            TMS que não devem ser tombados
          </p>
          <p className="rounded-[var(--radius-ndd)] mt-1 flex items-start gap-1.5 border border-amber-200 bg-amber-50 px-2 py-1.5 text-xs text-amber-950">
            <Globe2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Vale para <strong>toda a equipe</strong> e fica registrado na auditoria. Os itens dos TMS
              marcados vão para <em>Bloqueados</em>.
            </span>
          </p>

          <div className="relative mt-2">
            <label htmlFor={`${panelId}-q`} className="sr-only">
              Buscar TMS
            </label>
            <Search className="pointer-events-none absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            <input
              id={`${panelId}-q`}
              type="text"
              autoFocus
              value={tmsQuery}
              onChange={(e) => setTmsQuery(e.target.value)}
              placeholder="Buscar TMS (ex: Bsoft, SSW, NDD)"
              className="rounded-[var(--radius-ndd)] w-full border border-[var(--border-crisp)] py-1.5 pr-2 pl-8 text-xs placeholder:text-slate-500 focus:border-ndd-violet focus:ring-2 focus:ring-ndd-violet/25 focus:outline-none"
            />
          </div>

          <div className="rounded-[var(--radius-ndd)] mt-2 max-h-56 divide-y divide-slate-100 overflow-y-auto border border-[var(--border-crisp)]">
            {filteredTms.length === 0 ? (
              <div className="p-3 text-center text-xs text-slate-500">Nenhum TMS encontrado.</div>
            ) : (
              filteredTms.map((tms) => {
                const checked = draftExcluded.has(tms.name.toUpperCase());
                return (
                  <label
                    key={tms.id}
                    className={`flex cursor-pointer items-center justify-between gap-2 px-2.5 py-1.5 text-xs hover:bg-slate-50 ${checked ? "bg-select" : ""}`}
                  >
                    <span className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        disabled={!canEdit}
                        checked={checked}
                        onChange={() => toggleName(tms.name)}
                        className="accent-ink"
                      />
                      <span className="font-medium text-slate-900">{tms.name}</span>
                    </span>
                    <span
                      className={`text-xs tabular-nums ${tms.ready_before_filter_count > 0 ? "font-semibold text-slate-800" : "text-slate-500"}`}
                    >
                      {tms.ready_before_filter_count} apto(s)
                    </span>
                  </label>
                );
              })
            )}
          </div>

          <div className="mt-3 flex items-center justify-between gap-2">
            <button
              type="button"
              disabled={!canEdit || updating || draftExcluded.size === 0}
              onClick={() => setDraftExcluded(new Set())}
              className={`${btnSecondary} ${btnSmall}`}
              title="Desmarca todos. Nada muda até clicar em Aplicar filtro."
            >
              Limpar filtro
            </button>
            <div className="flex gap-2">
              <button type="button" onClick={close} className={`${btnSecondary} ${btnSmall}`}>
                {dirty ? "Cancelar" : "Fechar"}
              </button>
              {canEdit && (
                <button
                  type="button"
                  disabled={updating || !dirty}
                  onClick={() => void handleSave()}
                  className={`${btnPrimary} ${btnSmall}`}
                >
                  {updating ? "Aplicando..." : "Aplicar filtro"}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
