import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type {
  AuthorizationType,
  BatchPreviewResponse,
  BatchProgress,
  OnboardingItem,
  OnboardingSummaryCounts,
  TmsRegistryItem,
} from "../types/domain";
import { STATUS_FILTER_TABS } from "../config/constants";
import { useToast } from "../components/Toast";
import * as batchService from "../services/batchService";
import * as onboardingService from "../services/onboardingService";
import * as tmsService from "../services/tmsService";
import { isException, isSelectable } from "../utils/onboardingRules";

const SEARCH_DEBOUNCE_MS = 300;
/** Intervalo da consulta de progresso enquanto um lote roda no servidor. */
export const BATCH_POLL_INTERVAL_MS = 1500;

function readTabFromUrl(): string {
  const tab = new URLSearchParams(window.location.search).get("tab");
  return tab && STATUS_FILTER_TABS.some((t) => t.id === tab) ? tab : "READY_FOR_HANDOFF";
}

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

// Reexportados para quem já importava daqui; a regra vive em utils/onboardingRules.
export { isException, isSelectable };

export function useLoteTombamento() {
  const toast = useToast();

  const [items, setItems] = useState<OnboardingItem[]>([]);
  const [counts, setCounts] = useState<OnboardingSummaryCounts | null>(null);
  const [excludedTms, setExcludedTms] = useState<string[]>([]);
  const [tmsList, setTmsList] = useState<TmsRegistryItem[]>([]);

  const [statusFilter, setStatusFilterState] = useState<string>(readTabFromUrl);
  const [search, setSearch] = useState<string>("");
  const [debouncedSearch, setDebouncedSearch] = useState<string>("");
  const [includeDeferredToday, setIncludeDeferredToday] = useState<boolean>(false);

  // A seleção guarda o item inteiro para continuar válida ao trocar de aba ou buscar.
  const [selected, setSelected] = useState<Map<string, OnboardingItem>>(new Map());
  const [activeDetailItem, setActiveDetailItem] = useState<OnboardingItem | null>(null);
  const [previewData, setPreviewData] = useState<BatchPreviewResponse | null>(null);
  const [batchResult, setBatchResult] = useState<BatchProgress | null>(null);
  // Lote enviando no servidor (iniciado aqui, em outra aba ou por outra pessoa).
  const [runningBatch, setRunningBatch] = useState<BatchProgress | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [updatingTms, setUpdatingTms] = useState<boolean>(false);
  const [openingPreview, setOpeningPreview] = useState<boolean>(false);
  const [executingBatch, setExecutingBatch] = useState<boolean>(false);
  const [busyItemId, setBusyItemId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const hasLoadedOnce = useRef(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedSearch(search.trim()), SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(t);
  }, [search]);

  const setStatusFilter = useCallback((next: string) => {
    setStatusFilterState(next);
    const url = new URL(window.location.href);
    url.searchParams.set("tab", next);
    window.history.replaceState(window.history.state, "", url);
  }, []);

  useEffect(() => {
    const onPop = () => setStatusFilterState(readTabFromUrl());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const loadQueue = useCallback(async () => {
    if (hasLoadedOnce.current) setRefreshing(true);
    else setLoading(true);
    setError(null);
    try {
      const [queueRes, tmsRes] = await Promise.all([
        onboardingService.listOnboardingItems({
          statusFilter,
          search: debouncedSearch,
          includeDeferredToday,
        }),
        tmsService.listTms(),
      ]);
      setItems(queueRes.items);
      setCounts(queueRes.counts);
      setExcludedTms(queueRes.excluded_tms);
      setTmsList(tmsRes);
      // Atualiza os dados dos itens selecionados que vieram na resposta, sem descartar os demais.
      setSelected((prev) => {
        if (prev.size === 0) return prev;
        const next = new Map(prev);
        queueRes.items.forEach((item) => {
          if (!next.has(item.id)) return;
          if (isSelectable(item)) next.set(item.id, item);
          else next.delete(item.id);
        });
        return next;
      });
      hasLoadedOnce.current = true;
    } catch (err) {
      setError(errorMessage(err, "Não foi possível carregar a fila de tombamento."));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [statusFilter, debouncedSearch, includeDeferredToday]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  // Ao abrir a tela, retoma o acompanhamento de um lote que já esteja enviando.
  useEffect(() => {
    let cancelled = false;
    batchService
      .getActiveBatch()
      .then((active) => {
        if (!cancelled && active) setRunningBatch(active);
      })
      .catch(() => {
        // Sem o progresso a fila continua utilizável; o servidor recusa um segundo lote.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Consulta o progresso até o lote terminar; cada atualização agenda a próxima consulta.
  useEffect(() => {
    if (!runningBatch) return;
    const batchId = runningBatch.batch_id;
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const next = await batchService.getBatchProgress(batchId);
        if (cancelled) return;
        if (next.status === "RUNNING") {
          setRunningBatch(next);
          return;
        }
        setRunningBatch(null);
        setBatchResult(next);
        void loadQueue();
      } catch {
        // Falha de rede momentânea: o lote segue no servidor; tenta de novo no próximo intervalo.
        if (!cancelled) setRunningBatch((prev) => (prev ? { ...prev } : prev));
      }
    }, BATCH_POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [runningBatch, loadQueue]);

  const selectedIds = useMemo(() => new Set(selected.keys()), [selected]);
  const selectedItems = useMemo(() => Array.from(selected.values()), [selected]);
  const selectedExceptionCount = useMemo(
    () => selectedItems.filter(isException).length,
    [selectedItems]
  );

  const toggleItemSelection = useCallback((item: OnboardingItem) => {
    if (!isSelectable(item)) return;
    setSelected((prev) => {
      const next = new Map(prev);
      if (next.has(item.id)) next.delete(item.id);
      else next.set(item.id, item);
      return next;
    });
  }, []);

  const setItemsSelected = useCallback((targets: OnboardingItem[], checked: boolean) => {
    setSelected((prev) => {
      const next = new Map(prev);
      targets.filter(isSelectable).forEach((item) => {
        if (checked) next.set(item.id, item);
        else next.delete(item.id);
      });
      return next;
    });
  }, []);

  /**
   * "Selecionar todos" pega os prontos visíveis. Exceções (bloqueados, stand-by etc.)
   * só entram em massa quando não há nenhum item pronto na lista.
   */
  const selectAllTargets = useMemo(() => {
    const selectable = items.filter(isSelectable);
    const ready = selectable.filter((i) => !isException(i));
    return ready.length > 0 ? ready : selectable;
  }, [items]);

  const toggleSelectAllVisible = useCallback(() => {
    const allSelected =
      selectAllTargets.length > 0 && selectAllTargets.every((i) => selected.has(i.id));
    setItemsSelected(selectAllTargets, !allSelected);
  }, [selectAllTargets, selected, setItemsSelected]);

  const clearSelection = useCallback(() => setSelected(new Map()), []);

  const syncNow = useCallback(async () => {
    setSyncing(true);
    setError(null);
    try {
      await onboardingService.triggerManualSync();
      await loadQueue();
      toast.success("Planilhas e Salesforce sincronizados. A fila foi atualizada.");
    } catch (err) {
      toast.error(errorMessage(err, "Falha ao sincronizar planilhas e Salesforce."));
    } finally {
      setSyncing(false);
    }
  }, [loadQueue, toast]);

  const updateTmsExclusions = useCallback(
    async (nextExcludedNames: string[]) => {
      setUpdatingTms(true);
      try {
        await tmsService.updateExcludedTms(nextExcludedNames);
        await loadQueue();
        toast.success(
          nextExcludedNames.length > 0
            ? `Regra global atualizada: ${nextExcludedNames.length} TMS bloqueado(s) do tombamento.`
            : "Regra global atualizada: nenhum TMS bloqueado."
        );
      } catch (err) {
        toast.error(errorMessage(err, "Falha ao atualizar os TMS bloqueados."));
        throw err;
      } finally {
        setUpdatingTms(false);
      }
    },
    [loadQueue, toast]
  );

  const deferItem = useCallback(
    async (item: OnboardingItem, reason: string) => {
      setBusyItemId(item.id);
      try {
        await onboardingService.deferOnboardingItem(item.id, reason);
        setSelected((prev) => {
          if (!prev.has(item.id)) return prev;
          const next = new Map(prev);
          next.delete(item.id);
          return next;
        });
        await loadQueue();
        toast.success(
          `${item.client_name} (Pedido ${item.order_number}) foi adiado. Volta para a fila amanhã.`
        );
      } catch (err) {
        toast.error(errorMessage(err, `Não foi possível adiar o pedido ${item.order_number}.`));
        throw err;
      } finally {
        setBusyItemId(null);
      }
    },
    [loadQueue, toast]
  );

  const restoreItem = useCallback(
    async (item: OnboardingItem) => {
      setBusyItemId(item.id);
      try {
        await onboardingService.restoreOnboardingItem(item.id);
        await loadQueue();
        toast.success(`${item.client_name} (Pedido ${item.order_number}) voltou para a fila de hoje.`);
      } catch (err) {
        toast.error(errorMessage(err, `Não foi possível restaurar o pedido ${item.order_number}.`));
      } finally {
        setBusyItemId(null);
      }
    },
    [loadQueue, toast]
  );

  const openBatchPreview = useCallback(
    async (authorizationType: AuthorizationType, reason?: string) => {
      if (selected.size === 0) return;
      setOpeningPreview(true);
      try {
        const preview = await batchService.previewBatch({
          itemIds: Array.from(selected.keys()),
          authorizationType,
          reason,
        });
        setPreviewData(preview);
      } catch (err) {
        toast.error(errorMessage(err, "Não foi possível montar a prévia do lote."));
      } finally {
        setOpeningPreview(false);
      }
    },
    [selected, toast]
  );

  const confirmAndExecuteBatch = useCallback(
    async (payload: {
      authorizationType: AuthorizationType;
      reason?: string;
      notes?: string;
      allowAuthorizedResend?: boolean;
      performedByName?: string;
    }) => {
      if (selected.size === 0) return;
      setExecutingBatch(true);
      try {
        // O servidor só registra o lote e responde; o envio segue em segundo plano.
        const started = await batchService.executeBatch({
          itemIds: Array.from(selected.keys()),
          ...payload,
        });
        setPreviewData(null);
        setSelected(new Map());
        if (started.status === "RUNNING") {
          setRunningBatch(started);
        } else {
          setBatchResult(started);
          await loadQueue();
        }
      } catch (err) {
        // O modal continua aberto: o operador vê o erro e pode tentar de novo ou cancelar.
        toast.error(errorMessage(err, "Não foi possível iniciar o lote. Nenhum e-mail foi enviado."));
      } finally {
        setExecutingBatch(false);
      }
    },
    [selected, loadQueue, toast]
  );

  return {
    items,
    counts,
    excludedTms,
    tmsList,
    statusFilter,
    setStatusFilter,
    search,
    setSearch,
    debouncedSearch,
    includeDeferredToday,
    setIncludeDeferredToday,
    selectedIds,
    selectedItems,
    selectedExceptionCount,
    activeDetailItem,
    setActiveDetailItem,
    previewData,
    setPreviewData,
    batchResult,
    setBatchResult,
    runningBatch,
    loading,
    refreshing,
    syncing,
    updatingTms,
    openingPreview,
    executingBatch,
    busyItemId,
    error,
    loadQueue,
    toggleItemSelection,
    setItemsSelected,
    toggleSelectAllVisible,
    selectAllTargets,
    clearSelection,
    syncNow,
    updateTmsExclusions,
    deferItem,
    restoreItem,
    openBatchPreview,
    confirmAndExecuteBatch,
  };
}
