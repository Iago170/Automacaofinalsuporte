import { useCallback, useEffect, useState } from "react";
import type {
  AuditLogItem,
  DailyReportItem,
  DispatchHistoryItem,
  WritebackFailureItem,
} from "../types/domain";
import * as auditService from "../services/auditService";
import { useToast } from "../components/Toast";

export function useAuditoria() {
  const toast = useToast();
  const [failures, setFailures] = useState<WritebackFailureItem[]>([]);
  const [dispatches, setDispatches] = useState<DispatchHistoryItem[]>([]);
  const [reports, setReports] = useState<DailyReportItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [wb, disp, rep, logs] = await Promise.all([
        auditService.listWritebackFailures(),
        auditService.listDispatchHistory(),
        auditService.listDailyReports(),
        auditService.listAuditLogs(),
      ]);
      setFailures(wb);
      setDispatches(disp);
      setReports(rep);
      setAuditLogs(logs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao carregar dados de auditoria.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const retryOne = useCallback(
    async (failureId: string) => {
      setBusyAction(true);
      try {
        await auditService.retryWritebackFailure(failureId);
        await loadAll();
        toast.success("Nova tentativa de gravação na planilha concluída.");
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "A nova tentativa de gravação falhou.");
      } finally {
        setBusyAction(false);
      }
    },
    [loadAll, toast]
  );

  const retryAllOpen = useCallback(async () => {
    const openIds = failures.filter((f) => f.status === "OPEN").map((f) => f.id);
    if (openIds.length === 0) return;
    setBusyAction(true);
    try {
      await auditService.retryWritebackFailuresBatch(openIds);
      await loadAll();
      toast.success(`Nova tentativa de gravação concluída para ${openIds.length} envio(s).`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "A nova tentativa de gravação em lote falhou.");
    } finally {
      setBusyAction(false);
    }
  }, [failures, loadAll, toast]);

  const sendReportNow = useCallback(async () => {
    setBusyAction(true);
    try {
      await auditService.sendDailyReportNow();
      await loadAll();
      toast.success("Relatório diário enviado ao coordenador.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Falha ao enviar o relatório diário.");
    } finally {
      setBusyAction(false);
    }
  }, [loadAll, toast]);

  return {
    failures,
    dispatches,
    reports,
    auditLogs,
    loading,
    busyAction,
    error,
    loadAll,
    retryOne,
    retryAllOpen,
    sendReportNow,
  };
}
