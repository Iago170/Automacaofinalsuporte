import { useCallback, useEffect, useState } from "react";
import type { AuthSessionInfo, UserRole } from "../types/domain";
import * as authService from "../services/authService";

export function useAuth() {
  const [session, setSession] = useState<AuthSessionInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await authService.fetchSession();
      setSession(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao verificar sessão.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const loginLocal = useCallback(async (email: string, name: string, role: UserRole) => {
    setError(null);
    const data = await authService.devLocalLogin(email, name, role);
    setSession(data);
  }, []);

  const logout = useCallback(async () => {
    await authService.logout();
    await refresh();
  }, [refresh]);

  return { session, loading, error, refresh, loginLocal, logout };
}
