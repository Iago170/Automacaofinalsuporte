import type { TmsRegistryItem } from "../types/domain";
import { apiRequest } from "./apiClient";

export async function listTms(): Promise<TmsRegistryItem[]> {
  return apiRequest<TmsRegistryItem[]>("/api/tms");
}

export async function updateExcludedTms(excludedTmsNames: string[]): Promise<string[]> {
  return apiRequest<string[]>("/api/tms/exclusions", {
    method: "PATCH",
    body: JSON.stringify({ excluded_tms_names: excludedTmsNames }),
  });
}

export async function upsertTmsEntry(payload: {
  name: string;
  integration_mode: "INTEGRATED" | "MANUAL" | "PENDING_HOMOLOGATION";
  exclude_from_handoff: boolean;
  notes?: string;
}): Promise<TmsRegistryItem> {
  return apiRequest<TmsRegistryItem>("/api/tms", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
