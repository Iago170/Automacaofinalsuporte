import { Loader2, Send, X } from "lucide-react";
import { useState } from "react";
import { AUTHORIZATION_REASONS } from "../config/constants";
import type { HealthOverview, OnboardingItem, UserRole } from "../types/domain";
import { isSelectable, useLoteTombamento } from "../hooks/useLoteTombamento";
import { BatchConfirmModal } from "../components/BatchConfirmModal";
import { BatchProgressBanner } from "../components/BatchProgressBanner";
import { BatchResultModal } from "../components/BatchResultModal";
import { DeferDialog } from "../components/DeferDialog";
import { FilterBar } from "../components/FilterBar";
import { IntegrationHealthStrip } from "../components/IntegrationHealthStrip";
import { ItemDetailDrawer } from "../components/ItemDetailDrawer";
import { OnboardingTable } from "../components/OnboardingTable";
import { EmptyState, ErrorState, LoadingState } from "../components/StateFeedback";
import { btnPrimary, btnSecondary } from "../components/ui";

interface TombamentoQueuePageProps {
  userRole: UserRole;
  userName: string;
  health: HealthOverview | null;
  onRefreshHealth: () => Promise<void>;
  onOpenHistory?: () => void;
}

export function TombamentoQueuePage({
  userRole,
  userName,
  health,
  onRefreshHealth,
  onOpenHistory,
}: TombamentoQueuePageProps) {
  const lote = useLoteTombamento();
  const canOperate = userRole !== "VISUALIZADOR";
  const isCoordOrAdmin = userRole === "ADMIN" || userRole === "COORDENADOR";
  const [deferTarget, setDeferTarget] = useState<OnboardingItem | null>(null);

  const handleSync = async () => {
    await lote.syncNow();
    await onRefreshHealth();
  };

  const handleDeferConfirm = async (item: OnboardingItem, reason: string) => {
    await lote.deferItem(item, reason);
    setDeferTarget(null);
    if (lote.activeDetailItem?.id === item.id) lote.setActiveDetailItem(null);
  };

  const selectedCount = lote.selectedIds.size;
  const visibleIds = new Set(lote.items.map((i) => i.id));
  const hiddenSelected = lote.selectedItems.filter((i) => !visibleIds.has(i.id)).length;
  const hasExceptions = lote.selectedExceptionCount > 0;
  // O servidor envia um lote por vez; o próximo só pode começar quando este terminar.
  const batchRunning = lote.runningBatch !== null;

  const openPreview = () =>
    void lote.openBatchPreview(
      hasExceptions ? (isCoordOrAdmin ? "COORDINATOR_AUTHORIZED" : "OPERATOR_AUTHORIZED") : "STANDARD",
      hasExceptions ? AUTHORIZATION_REASONS[0] : undefined
    );

  const renderEmpty = () => {
    if (lote.debouncedSearch) {
      return (
        <EmptyState
          title={`Nenhum resultado para "${lote.debouncedSearch}" nesta aba`}
          description="Confira o número digitado ou procure em outra aba, como Todos em aberto."
          action={{ label: "Limpar busca", onClick: () => lote.setSearch("") }}
        />
      );
    }
    if (lote.statusFilter === "READY_FOR_HANDOFF") {
      return (
        <EmptyState
          title="Nenhum cliente pronto para tombar agora"
          description="Os clientes aparecem aqui quando a volumetria comprova a emissão de todos os produtos contratados. Use Sincronizar agora para buscar dados novos."
          action={canOperate ? { label: "Sincronizar agora", onClick: () => void handleSync() } : undefined}
        />
      );
    }
    return <EmptyState title="Nenhum item nesta lista" description="Não há itens com esta situação no momento." />;
  };

  return (
    <div className={`space-y-4 ${selectedCount > 0 ? "pb-24" : "pb-6"}`}>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Fila de tombamento</h1>
          <p className="mt-1 max-w-[70ch] text-sm text-muted">
            Revise os clientes prontos, adie o que precisar e envie o lote do dia. Nada é enviado sem a sua
            confirmação.
          </p>
        </div>
      </div>

      {lote.runningBatch && <BatchProgressBanner batch={lote.runningBatch} />}

      <IntegrationHealthStrip
        health={health}
        syncing={lote.syncing}
        canSync={canOperate}
        onSyncNow={() => void handleSync()}
      />

      <FilterBar
        statusFilter={lote.statusFilter}
        onStatusFilterChange={lote.setStatusFilter}
        search={lote.search}
        onSearchChange={lote.setSearch}
        refreshing={lote.refreshing}
        includeDeferredToday={lote.includeDeferredToday}
        onToggleDeferredToday={lote.setIncludeDeferredToday}
        counts={lote.counts}
        tmsList={lote.tmsList}
        excludedTms={lote.excludedTms}
        updatingTms={lote.updatingTms}
        canEditTms={canOperate}
        onApplyTmsExclusions={lote.updateTmsExclusions}
      />

      {lote.error && <ErrorState message={lote.error} onRetry={() => void lote.loadQueue()} />}

      {lote.loading ? (
        <LoadingState message="Carregando fila de tombamento..." />
      ) : lote.items.length === 0 ? (
        renderEmpty()
      ) : (
        <OnboardingTable
          items={lote.items}
          selectedIds={lote.selectedIds}
          canOperate={canOperate}
          onToggleSelect={lote.toggleItemSelection}
          onSelectRange={lote.setItemsSelected}
          onToggleSelectAll={lote.toggleSelectAllVisible}
          selectAllTargets={lote.selectAllTargets}
          onOpenDetail={lote.setActiveDetailItem}
          onDeferItem={setDeferTarget}
          onRestoreItem={(item) => void lote.restoreItem(item)}
          busyItemId={lote.busyItemId}
          dimmed={lote.refreshing}
          resetKey={`${lote.statusFilter}|${lote.debouncedSearch}|${lote.includeDeferredToday}`}
          labelledBy={`status-tab-${lote.statusFilter}`}
        />
      )}

      {canOperate && selectedCount > 0 && (
        <div
          role="region"
          aria-label="Lote selecionado"
          className="fixed right-4 bottom-4 left-4 z-30 rounded-[var(--radius-ndd)] border border-ink bg-white px-5 py-3 shadow-[0_12px_32px_-12px_rgba(11,11,12,0.35)] lg:left-[248px]"
        >
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm" aria-live="polite">
              <strong className="flex items-center gap-2 text-ink tabular-nums"><span className="ndd-module bg-ndd-cyan" aria-hidden="true" />{selectedCount} item(ns) no lote</strong>
              {hiddenSelected > 0 && (
                <span className="text-xs text-muted">({hiddenSelected} em outras abas ou fora da busca)</span>
              )}
              {hasExceptions && (
                <span className="rounded-[var(--radius-ndd)] border border-amber-300 bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-900">
                  {lote.selectedExceptionCount} exceção(ões): você informa o motivo na confirmação
                </span>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={lote.clearSelection} className={btnSecondary}>
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Limpar seleção
              </button>
              <button
                type="button"
                onClick={openPreview}
                disabled={lote.openingPreview || batchRunning}
                title={batchRunning ? "Aguarde o lote em andamento terminar para enviar outro." : undefined}
                className={`${btnPrimary} px-4 py-2`}
              >
                {lote.openingPreview ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>
                  {lote.openingPreview
                    ? "Montando prévia..."
                    : batchRunning
                      ? "Aguarde o lote em andamento"
                      : `Revisar e tombar ${selectedCount}`}
                </span>
              </button>
            </div>
          </div>
        </div>
      )}

      <ItemDetailDrawer
        item={lote.activeDetailItem}
        onClose={() => lote.setActiveDetailItem(null)}
        selected={lote.activeDetailItem ? lote.selectedIds.has(lote.activeDetailItem.id) : false}
        canSelect={canOperate && Boolean(lote.activeDetailItem && isSelectable(lote.activeDetailItem))}
        onToggleSelect={lote.toggleItemSelection}
        onDefer={
          canOperate
            ? (item) => {
                lote.setActiveDetailItem(null);
                setDeferTarget(item);
              }
            : undefined
        }
      />

      <DeferDialog
        item={deferTarget}
        busy={Boolean(deferTarget && lote.busyItemId === deferTarget.id)}
        onCancel={() => setDeferTarget(null)}
        onConfirm={handleDeferConfirm}
      />

      {lote.previewData && (
        <BatchConfirmModal
          key={lote.previewData.items.map((i) => i.item_id).join(",")}
          preview={lote.previewData}
          userRole={userRole}
          userName={userName}
          executing={lote.executingBatch}
          onClose={() => lote.setPreviewData(null)}
          onConfirm={lote.confirmAndExecuteBatch}
        />
      )}

      <BatchResultModal
        result={lote.batchResult}
        onClose={() => lote.setBatchResult(null)}
        onOpenHistory={
          onOpenHistory
            ? () => {
                lote.setBatchResult(null);
                onOpenHistory();
              }
            : undefined
        }
      />
    </div>
  );
}
