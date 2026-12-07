import type { AuthSessionInfo, UserRole } from "../types/domain";
import { apiRequest, setCsrfToken } from "./apiClient";

export async function fetchSession(): Promise<AuthSessionInfo> {
  const data = await apiRequest<AuthSessionInfo>("/api/auth/me");
  setCsrfToken(data.csrf_token);
  return data;
}

export async function devLocalLogin(
  email: string,
  name: string,
  role: UserRole
): Promise<AuthSessionInfo> {
  const data = await apiRequest<AuthSessionInfo>("/api/auth/dev-login", {
    method: "POST",
    body: JSON.stringify({ email, name, role }),
  });
  setCsrfToken(data.csrf_token);
  return data;
}

export async function logout(): Promise<void> {
  await apiRequest<{ ok: boolean }>("/api/auth/logout", { method: "POST" });
  setCsrfToken(null);
}
