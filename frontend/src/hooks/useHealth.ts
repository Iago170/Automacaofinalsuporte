import { useCallback, useEffect, useState } from "react";
import type { HealthOverview } from "../types/domain";
import { fetchHealthOverview } from "../services/settingsService";

export function useHealth(enabled: boolean) {
  const [health, setHealth] = useState<HealthOverview | null>(null);

  const refreshHealth = useCallback(async () => {
    if (!enabled) return;
    try {
      const data = await fetchHealthOverview();
      setHealth(data);
    } catch {
      // saúde detalhada não deve travar navegação
    }
  }, [enabled]);

  useEffect(() => {
    void refreshHealth();
  }, [refreshHealth]);

  return { health, refreshHealth };
}
