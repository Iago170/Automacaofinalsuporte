import type { OnboardingItem, OnboardingListResponse } from "../types/domain";
import { apiRequest } from "./apiClient";

export async function listOnboardingItems(params: {
  statusFilter: string;
  search: string;
  includeDeferredToday: boolean;
}): Promise<OnboardingListResponse> {
  const query = new URLSearchParams({
    status_filter: params.statusFilter,
    include_deferred_today: String(params.includeDeferredToday),
  });
  if (params.search.trim()) {
    query.set("search", params.search.trim());
  }
  return apiRequest<OnboardingListResponse>(`/api/onboarding-items?${query.toString()}`);
}

export async function triggerManualSync(): Promise<void> {
  await apiRequest("/api/onboarding-items/sync", { method: "POST" });
}

export async function deferOnboardingItem(itemId: string, reason: string): Promise<OnboardingItem> {
  return apiRequest<OnboardingItem>(`/api/onboarding-items/${itemId}/defer`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function restoreOnboardingItem(itemId: string): Promise<OnboardingItem> {
  return apiRequest<OnboardingItem>(`/api/onboarding-items/${itemId}/restore`, {
    method: "POST",
  });
}
