import { useCallback, useEffect, useState } from "react";
import { useToast } from "../components/Toast";
import * as writebackService from "../services/spreadsheetWritebackService";
import type { SpreadsheetWritebackStatus } from "../types/domain";

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

/** Status da gravação diária na planilha e execução antecipada ("Gravar agora"). */
export function useGravacaoPlanilha() {
  const toast = useToast();
  const [status, setStatus] = useState<SpreadsheetWritebackStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setStatus(await writebackService.fetchWritebackStatus());
      setError(null);
    } catch (err) {
      setError(errorMessage(err, "Não foi possível consultar a gravação na planilha."));
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const runNow = useCallback(async () => {
    setRunning(true);
    try {
      const result = await writebackService.runWritebackNow();
      if (result.pending === 0) {
        toast.success("Nada a gravar: nenhum tombamento aguardando a planilha.");
      } else if (result.failed === 0) {
        toast.success(`${result.written} tombamento(s) gravado(s) na planilha.`);
      } else {
        toast.error(
          `${result.written} gravado(s), ${result.failed} com falha. As falhas estão em Auditoria & Problemas.`
        );
      }
    } catch (err) {
      toast.error(errorMessage(err, "Falha ao gravar na planilha."));
    } finally {
      setRunning(false);
      await refresh();
    }
  }, [refresh, toast]);

  return { status, error, running, refresh, runNow };
}
