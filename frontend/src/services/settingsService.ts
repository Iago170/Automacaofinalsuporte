import type {
  EnvironmentMode,
  HealthOverview,
  SystemSettings,
  UserRead,
  UserRole,
} from "../types/domain";
import { apiRequest } from "./apiClient";

export async function fetchHealthOverview(): Promise<HealthOverview> {
  return apiRequest<HealthOverview>("/api/health");
}

export async function fetchSettings(): Promise<SystemSettings> {
  return apiRequest<SystemSettings>("/api/settings");
}

export async function updateSettings(payload: Partial<SystemSettings>): Promise<SystemSettings> {
  return apiRequest<SystemSettings>("/api/settings", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function switchEnvironmentMode(
  environmentMode: EnvironmentMode,
  confirmationPhrase: string
): Promise<SystemSettings> {
  return apiRequest<SystemSettings>("/api/settings/switch-environment", {
    method: "POST",
    body: JSON.stringify({
      environment_mode: environmentMode,
      confirmation_phrase: confirmationPhrase,
    }),
  });
}

export async function listUsers(): Promise<UserRead[]> {
  return apiRequest<UserRead[]>("/api/users");
}

export async function upsertUser(payload: {
  email: string;
  name: string;
  role: UserRole;
  active: boolean;
}): Promise<UserRead> {
  return apiRequest<UserRead>("/api/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateUserRole(
  userId: string,
  payload: { role?: UserRole; active?: boolean }
): Promise<UserRead> {
  return apiRequest<UserRead>(`/api/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
