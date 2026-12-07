import type {
  AuditLogItem,
  DailyReportItem,
  DispatchHistoryItem,
  WritebackFailureItem,
} from "../types/domain";
import { apiRequest } from "./apiClient";

export async function listWritebackFailures(status?: "OPEN" | "RESOLVED"): Promise<WritebackFailureItem[]> {
  const qs = status ? `?status=${status}` : "";
  return apiRequest<WritebackFailureItem[]>(`/api/writeback-failures${qs}`);
}

export async function retryWritebackFailure(failureId: string): Promise<WritebackFailureItem> {
  return apiRequest<WritebackFailureItem>(`/api/writeback-failures/${failureId}/retry`, {
    method: "POST",
  });
}

export async function retryWritebackFailuresBatch(failureIds: string[]): Promise<WritebackFailureItem[]> {
  return apiRequest<WritebackFailureItem[]>("/api/writeback-failures/retry-batch", {
    method: "POST",
    body: JSON.stringify({ failure_ids: failureIds }),
  });
}

export async function listDispatchHistory(): Promise<DispatchHistoryItem[]> {
  return apiRequest<DispatchHistoryItem[]>("/api/batches/dispatches");
}

export async function listDailyReports(): Promise<DailyReportItem[]> {
  return apiRequest<DailyReportItem[]>("/api/daily-reports");
}

export async function sendDailyReportNow(): Promise<DailyReportItem> {
  return apiRequest<DailyReportItem>("/api/daily-reports/send-now", { method: "POST" });
}

export async function listAuditLogs(): Promise<AuditLogItem[]> {
  return apiRequest<AuditLogItem[]>("/api/audit-logs");
}
