import type {
  AuthorizationType,
  BatchPreviewResponse,
  BatchProgress,
} from "../types/domain";
import { apiRequest } from "./apiClient";

export async function previewBatch(payload: {
  itemIds: string[];
  authorizationType: AuthorizationType;
  reason?: string;
}): Promise<BatchPreviewResponse> {
  return apiRequest<BatchPreviewResponse>("/api/batches/preview", {
    method: "POST",
    body: JSON.stringify({
      item_ids: payload.itemIds,
      authorization_type: payload.authorizationType,
      reason: payload.reason || null,
    }),
  });
}

/** Registra o lote e volta na hora; o envio continua no servidor. Acompanhe com getBatchProgress. */
export async function executeBatch(payload: {
  itemIds: string[];
  authorizationType: AuthorizationType;
  reason?: string;
  notes?: string;
  allowAuthorizedResend?: boolean;
  performedByName?: string;
}): Promise<BatchProgress> {
  return apiRequest<BatchProgress>("/api/batches/execute", {
    method: "POST",
    body: JSON.stringify({
      item_ids: payload.itemIds,
      authorization_type: payload.authorizationType,
      reason: payload.reason || null,
      notes: payload.notes || null,
      allow_authorized_resend: Boolean(payload.allowAuthorizedResend),
      performed_by_name: payload.performedByName || null,
    }),
  });
}

export async function getBatchProgress(batchId: string): Promise<BatchProgress> {
  return apiRequest<BatchProgress>(`/api/batches/${encodeURIComponent(batchId)}`);
}

/** Lote em andamento no servidor, se houver (para retomar o acompanhamento ao recarregar a página). */
export async function getActiveBatch(): Promise<BatchProgress | null> {
  return apiRequest<BatchProgress | null>("/api/batches/active");
}
