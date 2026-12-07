import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { BatchProgress, OnboardingItem, OnboardingSummaryCounts } from "../types/domain";

const listOnboardingItems = vi.fn();
vi.mock("../services/onboardingService", () => ({
  listOnboardingItems: (...args: unknown[]) => listOnboardingItems(...args),
  triggerManualSync: vi.fn(),
  deferOnboardingItem: vi.fn(),
  restoreOnboardingItem: vi.fn(),
}));
vi.mock("../services/tmsService", () => ({
  listTms: vi.fn().mockResolvedValue([]),
  updateExcludedTms: vi.fn(),
}));
const executeBatch = vi.fn();
const getBatchProgress = vi.fn();
const getActiveBatch = vi.fn();
vi.mock("../services/batchService", () => ({
  previewBatch: vi.fn(),
  executeBatch: (...args: unknown[]) => executeBatch(...args),
  getBatchProgress: (...args: unknown[]) => getBatchProgress(...args),
  getActiveBatch: (...args: unknown[]) => getActiveBatch(...args),
}));

import { useLoteTombamento } from "../hooks/useLoteTombamento";

function makeProgress(overrides: Partial<BatchProgress> = {}): BatchProgress {
  return {
    batch_id: "lote-1",
    status: "RUNNING",
    environment_mode: "PRODUCTION",
    triggered_by_name: "Operador",
    total_items: 2,
    processed_count: 0,
    success_count: 0,
    partial_failure_count: 0,
    skipped_idempotent: 0,
    error_count: 0,
    failure_message: null,
    started_at: new Date().toISOString(),
    finished_at: null,
    results: [],
    ...overrides,
  };
}

function makeItem(id: string, status: OnboardingItem["operational_status"]): OnboardingItem {
  return {
    id,
    cnpj_normalized: "12345678000190",
    order_number: `PED-${id}`,
    product: "CIOT",
    client_name: `Cliente ${id}`,
    partner_name: null,
    tms_name: "NDD",
    responsible_name: null,
    spreadsheet_status: "Pendente tombar para suporte",
    salesforce_account_id: null,
    salesforce_contact_name: null,
    salesforce_contact_email: "contato@cliente.com.br",
    verdict: status,
    operational_status: status,
    applied_rule_code: "X",
    verdict_reason: "",
    evidences: {},
    eligible_since: null,
    deferred_for_date: null,
    deferred_reason: null,
    last_synced_at: new Date().toISOString(),
  };
}

const COUNTS: OnboardingSummaryCounts = {
  ready_for_handoff: 2,
  standby: 0,
  manual_required: 0,
  blocked: 1,
  protected: 0,
  finalized: 0,
  dispatched: 0,
  skipped: 0,
  deferred_today: 0,
  total: 3,
};

const READY = [makeItem("a", "READY_FOR_HANDOFF"), makeItem("b", "READY_FOR_HANDOFF")];
const BLOCKED = makeItem("c", "BLOCKED");

describe("useLoteTombamento", () => {
  beforeEach(() => {
    executeBatch.mockReset();
    getBatchProgress.mockReset();
    getActiveBatch.mockReset().mockResolvedValue(null);
    listOnboardingItems.mockReset();
    listOnboardingItems.mockImplementation(async ({ statusFilter }: { statusFilter: string }) => ({
      items: statusFilter === "BLOCKED" ? [BLOCKED] : [...READY, BLOCKED],
      counts: COUNTS,
      excluded_tms: [],
    }));
  });

  it("'Selecionar todos' pega só os prontos quando há prontos na lista", async () => {
    const { result } = renderHook(() => useLoteTombamento());
    await waitFor(() => expect(result.current.loading).toBe(false));

    act(() => result.current.toggleSelectAllVisible());
    expect([...result.current.selectedIds].sort()).toEqual(["a", "b"]);
    expect(result.current.selectedExceptionCount).toBe(0);
  });

  it("'Limpar seleção' esvazia a seleção em vez de selecionar tudo", async () => {
    const { result } = renderHook(() => useLoteTombamento());
    await waitFor(() => expect(result.current.loading).toBe(false));

    act(() => result.current.toggleItemSelection(READY[0]));
    expect(result.current.selectedIds.size).toBe(1);

    act(() => result.current.clearSelection());
    expect(result.current.selectedIds.size).toBe(0);
  });

  it("mantém a seleção ao trocar de aba", async () => {
    const { result } = renderHook(() => useLoteTombamento());
    await waitFor(() => expect(result.current.loading).toBe(false));

    act(() => result.current.toggleItemSelection(READY[0]));
    act(() => result.current.setStatusFilter("BLOCKED"));
    await waitFor(() => expect(result.current.items).toEqual([BLOCKED]));

    expect(result.current.selectedIds.has("a")).toBe(true);
    act(() => result.current.toggleItemSelection(BLOCKED));
    expect(result.current.selectedIds.size).toBe(2);
    expect(result.current.selectedExceptionCount).toBe(1);
  });

  it("acompanha o lote enviando no servidor e mostra o resultado quando termina", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      executeBatch.mockResolvedValue(makeProgress());
      getBatchProgress
        .mockResolvedValueOnce(makeProgress({ processed_count: 1, success_count: 1 }))
        .mockResolvedValueOnce(
          makeProgress({ status: "COMPLETED", processed_count: 2, success_count: 2, finished_at: "x" })
        );
      const { result } = renderHook(() => useLoteTombamento());
      await waitFor(() => expect(result.current.loading).toBe(false));

      act(() => result.current.toggleSelectAllVisible());
      await act(() => result.current.confirmAndExecuteBatch({ authorizationType: "STANDARD" }));
      expect(result.current.runningBatch?.processed_count).toBe(0);
      expect(result.current.selectedIds.size).toBe(0);

      await act(() => vi.advanceTimersByTimeAsync(1500));
      expect(result.current.runningBatch?.processed_count).toBe(1);

      await act(() => vi.advanceTimersByTimeAsync(1500));
      expect(result.current.runningBatch).toBeNull();
      expect(result.current.batchResult?.status).toBe("COMPLETED");
    } finally {
      vi.useRealTimers();
    }
  });

  it("retoma o acompanhamento de um lote já em andamento ao abrir a tela", async () => {
    getActiveBatch.mockResolvedValue(makeProgress({ processed_count: 5, total_items: 40 }));
    const { result } = renderHook(() => useLoteTombamento());

    await waitFor(() => expect(result.current.runningBatch?.processed_count).toBe(5));
  });
});
