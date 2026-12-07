import type { SpreadsheetWritebackRunResult, SpreadsheetWritebackStatus } from "../types/domain";
import { apiRequest } from "./apiClient";

export async function fetchWritebackStatus(): Promise<SpreadsheetWritebackStatus> {
  return apiRequest<SpreadsheetWritebackStatus>("/api/spreadsheet-writeback/status");
}

/** Antecipa a gravação do dia. Só coordenação/admin (validado no backend). */
export async function runWritebackNow(): Promise<SpreadsheetWritebackRunResult> {
  return apiRequest<SpreadsheetWritebackRunResult>("/api/spreadsheet-writeback/run", { method: "POST" });
}
