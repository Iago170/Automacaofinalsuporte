import { useCallback, useEffect, useState } from "react";
import type {
  EnvironmentMode,
  SystemSettings,
  TmsRegistryItem,
  UserRead,
  UserRole,
} from "../types/domain";
import * as settingsService from "../services/settingsService";
import * as tmsService from "../services/tmsService";
import { useToast } from "../components/Toast";

export function useConfiguracoes(canManageUsers: boolean) {
  const toast = useToast();
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [users, setUsers] = useState<UserRead[]>([]);
  const [tmsList, setTmsList] = useState<TmsRegistryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cfg, tms] = await Promise.all([
        settingsService.fetchSettings(),
        tmsService.listTms(),
      ]);
      setSettings(cfg);
      setTmsList(tms);
      if (canManageUsers) {
        const usr = await settingsService.listUsers();
        setUsers(usr);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao carregar configurações.");
    } finally {
      setLoading(false);
    }
  }, [canManageUsers]);

  useEffect(() => {
    void load();
  }, [load]);

  const saveSettings = useCallback(async (patch: Partial<SystemSettings>) => {
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await settingsService.updateSettings(patch);
      setSettings(updated);
      setSuccessMsg("Configurações salvas e agendador atualizado.");
      toast.success("Configurações salvas. Os horários das rotinas já foram atualizados.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Não foi possível salvar as configurações.");
    } finally {
      setSaving(false);
    }
  }, [toast]);

  const switchEnvironment = useCallback(
    async (mode: EnvironmentMode, confirmationPhrase: string) => {
      setSaving(true);
      setError(null);
      setSuccessMsg(null);
      try {
        const updated = await settingsService.switchEnvironmentMode(mode, confirmationPhrase);
        setSettings(updated);
        setSuccessMsg(`Ambiente alterado para ${updated.environment_mode}.`);
        toast.success(
          updated.environment_mode === "PRODUCTION"
            ? "Ambiente alterado para PRODUÇÃO. Os próximos envios vão para os clientes."
            : "Ambiente alterado para TESTE. Os próximos envios vão para o endereço de homologação."
        );
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Não foi possível alterar o ambiente.");
      } finally {
        setSaving(false);
      }
    },
    [toast]
  );

  const saveUser = useCallback(
    async (payload: { email: string; name: string; role: UserRole; active: boolean }) => {
      setSaving(true);
      setError(null);
      try {
        await settingsService.upsertUser(payload);
        await load();
        toast.success(`${payload.name} foi cadastrado(a) ou atualizado(a).`);
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Não foi possível salvar o usuário.");
        throw err;
      } finally {
        setSaving(false);
      }
    },
    [load, toast]
  );

  const updateUser = useCallback(
    async (userId: string, patch: { role?: UserRole; active?: boolean }) => {
      setSaving(true);
      setError(null);
      try {
        await settingsService.updateUserRole(userId, patch);
        await load();
        toast.success("Acesso do usuário atualizado.");
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Não foi possível atualizar o usuário.");
      } finally {
        setSaving(false);
      }
    },
    [load, toast]
  );

  const saveTms = useCallback(
    async (payload: {
      name: string;
      integration_mode: "INTEGRATED" | "MANUAL" | "PENDING_HOMOLOGATION";
      exclude_from_handoff: boolean;
      notes?: string;
    }) => {
      setSaving(true);
      setError(null);
      try {
        await tmsService.upsertTmsEntry(payload);
        await load();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Erro ao salvar TMS.");
      } finally {
        setSaving(false);
      }
    },
    [load]
  );

  return {
    settings,
    users,
    tmsList,
    loading,
    saving,
    error,
    successMsg,
    load,
    saveSettings,
    switchEnvironment,
    saveUser,
    updateUser,
    saveTms,
  };
}
