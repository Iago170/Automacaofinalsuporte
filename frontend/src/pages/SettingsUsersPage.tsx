import { AlertTriangle } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { TMS_MODE_LABELS, labelFor } from "../config/constants";
import type { EnvironmentMode, UserRole } from "../types/domain";
import { useConfiguracoes } from "../hooks/useConfiguracoes";
import { useGravacaoPlanilha } from "../hooks/useGravacaoPlanilha";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmailTemplateEditor } from "../components/EmailTemplateEditor";
import { ErrorState, LoadingState } from "../components/StateFeedback";
import { UserManagementTable } from "../components/UserManagementTable";
import {
  btnDanger,
  btnPrimary,
  btnSecondary,
  hintBase,
  inputBase,
  labelBase,
  sectionCard,
  sectionTitle,
} from "../components/ui";

interface SettingsUsersPageProps {
  userRole: UserRole;
  currentUserId?: string;
  onSettingsChanged: () => Promise<void>;
}

export function SettingsUsersPage({ userRole, currentUserId, onSettingsChanged }: SettingsUsersPageProps) {
  const isAdmin = userRole === "ADMIN";
  const isCoordOrAdmin = userRole === "ADMIN" || userRole === "COORDENADOR";
  const cfg = useConfiguracoes(isCoordOrAdmin);
  const gravacao = useGravacaoPlanilha();
  const [confirmWriteback, setConfirmWriteback] = useState(false);
  const fid = useId();

  const [coordinatorEmail, setCoordinatorEmail] = useState("");
  const [ccEmails, setCcEmails] = useState("");
  const [testEmail, setTestEmail] = useState("");
  const [syncCron, setSyncCron] = useState("07:15");
  const [reportCron, setReportCron] = useState("18:00");
  const [writebackCron, setWritebackCron] = useState("19:00");
  const [fillDate, setFillDate] = useState(true);
  const [confirmPhrase, setConfirmPhrase] = useState("");

  useEffect(() => {
    if (!cfg.settings) return;
    setCoordinatorEmail(cfg.settings.coordinator_email);
    setCcEmails(cfg.settings.coordinator_cc_emails.join(", "));
    setTestEmail(cfg.settings.test_recipient_email);
    setSyncCron(cfg.settings.sync_cron_time);
    setReportCron(cfg.settings.daily_report_cron_time);
    setWritebackCron(cfg.settings.writeback_cron_time);
    setFillDate(cfg.settings.writeback_fill_handoff_date);
  }, [cfg.settings]);

  if (cfg.loading || !cfg.settings) {
    return <LoadingState message="Carregando configurações do sistema..." />;
  }

  const currentEnv = cfg.settings.environment_mode;
  const nextEnvMode: EnvironmentMode = currentEnv === "TEST" ? "PRODUCTION" : "TEST";
  const requiredPhrase = nextEnvMode === "PRODUCTION" ? "ATIVAR PRODUCAO" : "ATIVAR HOMOLOGACAO";
  const phraseMatches = confirmPhrase.trim() === requiredPhrase;

  const handleSaveOperational = async (e: React.FormEvent) => {
    e.preventDefault();
    await cfg.saveSettings({
      coordinator_email: coordinatorEmail,
      coordinator_cc_emails: ccEmails
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      test_recipient_email: testEmail,
      sync_cron_time: syncCron,
      daily_report_cron_time: reportCron,
      writeback_cron_time: writebackCron,
      writeback_fill_handoff_date: fillDate,
    });
    await onSettingsChanged();
    await gravacao.refresh();
  };

  const handleSwitchEnv = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!phraseMatches) return;
    await cfg.switchEnvironment(nextEnvMode, confirmPhrase.trim());
    setConfirmPhrase("");
    await onSettingsChanged();
  };

  const field = (suffix: string) => `${fid}-${suffix}`;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Configurações &amp; usuários</h1>
        <p className="mt-0.5 text-sm text-slate-600">
          Horários das rotinas, destinatários dos e-mails, modelo da mensagem ao cliente e quem tem acesso ao
          sistema.
          {!isCoordOrAdmin && " Somente Coordenação e Administração podem alterar estes dados."}
        </p>
      </div>

      {cfg.error && <ErrorState message={cfg.error} onRetry={() => void cfg.load()} />}

      <form onSubmit={(e) => void handleSaveOperational(e)} className={`${sectionCard} space-y-4 text-xs`}>
        <div>
          <h2 className={sectionTitle}>Rotinas e destinatários</h2>
          <p className="text-xs text-slate-600">Quando o sistema sincroniza e para quem vão os e-mails internos.</p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label htmlFor={field("coord")} className={labelBase}>
              E-mail do coordenador
            </label>
            <input
              id={field("coord")}
              type="email"
              disabled={!isCoordOrAdmin}
              value={coordinatorEmail}
              onChange={(e) => setCoordinatorEmail(e.target.value)}
              className={inputBase}
            />
            <p className={hintBase}>Recebe o relatório diário.</p>
          </div>
          <div>
            <label htmlFor={field("cc")} className={labelBase}>
              Cópias do relatório
            </label>
            <input
              id={field("cc")}
              type="text"
              disabled={!isCoordOrAdmin}
              value={ccEmails}
              onChange={(e) => setCcEmails(e.target.value)}
              className={inputBase}
            />
            <p className={hintBase}>Separe os e-mails por vírgula.</p>
          </div>
          <div>
            <label htmlFor={field("test")} className={labelBase}>
              E-mail de homologação (teste)
            </label>
            <input
              id={field("test")}
              type="email"
              disabled={!isCoordOrAdmin}
              value={testEmail}
              onChange={(e) => setTestEmail(e.target.value)}
              className={inputBase}
            />
            <p className={hintBase}>Em modo teste, todos os e-mails de clientes vão para este endereço.</p>
          </div>
          <div>
            <label htmlFor={field("sync")} className={labelBase}>
              Horário da sincronização diária
            </label>
            <input
              id={field("sync")}
              type="time"
              disabled={!isCoordOrAdmin}
              value={syncCron}
              onChange={(e) => setSyncCron(e.target.value)}
              className={inputBase}
            />
            <p className={hintBase}>Leitura das planilhas e do Salesforce.</p>
          </div>
          <div>
            <label htmlFor={field("report")} className={labelBase}>
              Horário do relatório diário
            </label>
            <input
              id={field("report")}
              type="time"
              disabled={!isCoordOrAdmin}
              value={reportCron}
              onChange={(e) => setReportCron(e.target.value)}
              className={inputBase}
            />
          </div>
          <div>
            <label htmlFor={field("writeback")} className={labelBase}>
              Horário da gravação na planilha
            </label>
            <input
              id={field("writeback")}
              type="time"
              disabled={!isCoordOrAdmin}
              value={writebackCron}
              onChange={(e) => setWritebackCron(e.target.value)}
              className={inputBase}
            />
            <p className={hintBase}>
              Grava de uma vez todos os tombamentos do dia. Escolha um horário em que ninguém esteja editando a
              planilha.
            </p>
          </div>
          <label className="flex items-start gap-2 pt-6">
            <input
              type="checkbox"
              disabled={!isCoordOrAdmin}
              checked={fillDate}
              onChange={(e) => setFillDate(e.target.checked)}
              className="mt-0.5 accent-ink"
            />
            <span>
              <span className="block font-semibold text-slate-700">Preencher a coluna &quot;Data Tombamento&quot;</span>
              <span className="text-slate-500">Ao gravar o status na planilha.</span>
            </span>
          </label>
        </div>

        <WritebackQueueStatus
          pendingCount={gravacao.status?.pending_count ?? null}
          scheduledTime={gravacao.status?.scheduled_time ?? writebackCron}
          error={gravacao.error}
          canRun={isCoordOrAdmin}
          running={gravacao.running}
          onRunNow={() => setConfirmWriteback(true)}
        />

        {isCoordOrAdmin && (
          <div className="flex justify-end">
            <button type="submit" disabled={cfg.saving} className={btnPrimary}>
              {cfg.saving ? "Salvando..." : "Salvar rotinas e destinatários"}
            </button>
          </div>
        )}
      </form>

      <ConfirmDialog
        open={confirmWriteback}
        title="Gravar na planilha agora?"
        confirmLabel="Gravar agora"
        busy={gravacao.running}
        onCancel={() => setConfirmWriteback(false)}
        onConfirm={() => {
          setConfirmWriteback(false);
          void gravacao.runNow();
        }}
      >
        <p>
          Os {gravacao.status?.pending_count ?? 0} tombamento(s) pendentes serão gravados na planilha de implantação
          agora, antes do horário programado. Se alguém estiver editando a planilha neste momento, a gravação pode
          falhar e os itens irão para a fila de novas tentativas.
        </p>
      </ConfirmDialog>

      <EmailTemplateEditor
        settings={cfg.settings}
        saving={cfg.saving}
        canEdit={isCoordOrAdmin}
        onSave={async (patch) => {
          await cfg.saveSettings(patch);
          await onSettingsChanged();
        }}
      />

      {isCoordOrAdmin && (
        <UserManagementTable
          users={cfg.users}
          canAdmin={isAdmin}
          saving={cfg.saving}
          currentUserId={currentUserId}
          onSaveUser={cfg.saveUser}
          onUpdateUser={cfg.updateUser}
        />
      )}

      <section className={`${sectionCard} space-y-2 text-xs`}>
        <div>
          <h2 className={sectionTitle}>Catálogo de TMS ({cfg.tmsList.length})</h2>
          <p className="text-xs text-slate-600">
            Os bloqueios são alterados pelo &quot;Filtro de TMS&quot; na Fila de tombamento.
          </p>
        </div>
        <div className="rounded-[var(--radius-ndd)] max-h-64 overflow-y-auto border border-[var(--border-crisp)]">
          <table className="w-full border-collapse text-left">
            <thead className="sticky top-0 bg-slate-50 text-xs font-bold text-slate-600 uppercase">
              <tr>
                <th className="px-3 py-2">TMS</th>
                <th className="px-3 py-2">Integração</th>
                <th className="px-3 py-2">Tombamento</th>
                <th className="px-3 py-2">Itens</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {cfg.tmsList.map((tms) => (
                <tr key={tms.id}>
                  <td className="px-3 py-1.5 font-semibold">{tms.name}</td>
                  <td className="px-3 py-1.5">{labelFor(TMS_MODE_LABELS, tms.integration_mode)}</td>
                  <td className="px-3 py-1.5">
                    {tms.exclude_from_handoff ? (
                      <span className="font-semibold text-rose-800">Bloqueado</span>
                    ) : (
                      <span className="text-slate-600">Liberado</span>
                    )}
                  </td>
                  <td className="px-3 py-1.5 tabular-nums">{tms.item_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {isAdmin && (
        <form
          onSubmit={(e) => void handleSwitchEnv(e)}
          className="rounded-[var(--radius-ndd)] space-y-3 border border-rose-300 bg-white p-4 text-xs"
          aria-labelledby={field("env-title")}
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" aria-hidden="true" />
            <div>
              <h2 id={field("env-title")} className="text-base font-bold text-rose-900">
                Zona de risco: ambiente do sistema
              </h2>
              <p className="mt-0.5 text-slate-700">
                Ambiente atual: <strong>{currentEnv === "PRODUCTION" ? "Produção" : "Teste (homologação)"}</strong>.{" "}
                {nextEnvMode === "PRODUCTION"
                  ? "Em produção, os e-mails vão para os clientes de verdade e a planilha é atualizada na gravação diária."
                  : "Em teste, os e-mails vão para o endereço de homologação e a planilha não é alterada."}
              </p>
            </div>
          </div>
          <div>
            <label htmlFor={field("phrase")} className={labelBase}>
              Para mudar para {nextEnvMode === "PRODUCTION" ? "Produção" : "Teste"}, digite{" "}
              <code className="rounded-[var(--radius-ndd)] border border-slate-200 bg-slate-50 px-1 font-mono text-slate-900">{requiredPhrase}</code>
            </label>
            <div className="flex flex-wrap gap-2">
              <input
                id={field("phrase")}
                type="text"
                autoComplete="off"
                spellCheck={false}
                value={confirmPhrase}
                onChange={(e) => setConfirmPhrase(e.target.value)}
                className={`${inputBase} max-w-xs font-mono`}
              />
              <button type="submit" disabled={cfg.saving || !phraseMatches} className={btnDanger}>
                Mudar para {nextEnvMode === "PRODUCTION" ? "Produção" : "Teste"}
              </button>
            </div>
          </div>
        </form>
      )}
    </div>
  );
}

interface WritebackQueueStatusProps {
  pendingCount: number | null;
  scheduledTime: string;
  error: string | null;
  canRun: boolean;
  running: boolean;
  onRunNow: () => void;
}

/** Quantos tombamentos aguardam a gravação diária e atalho para antecipá-la. */
function WritebackQueueStatus({ pendingCount, scheduledTime, error, canRun, running, onRunNow }: WritebackQueueStatusProps) {
  return (
    <div className="rounded-[var(--radius-ndd)] flex flex-wrap items-center justify-between gap-3 border border-[var(--border-crisp)] bg-slate-50 p-3">
      <p className="text-xs text-slate-700" aria-live="polite">
        {error ? (
          <span className="text-rose-800">{error}</span>
        ) : pendingCount === null ? (
          "Consultando a fila de gravação..."
        ) : (
          <>
            <strong>{pendingCount}</strong> tombamento(s) aguardando gravação na planilha · próxima gravação às{" "}
            <strong>{scheduledTime}</strong>
          </>
        )}
      </p>
      {canRun && (
        <button
          type="button"
          onClick={onRunNow}
          disabled={running || !pendingCount}
          className={btnSecondary}
        >
          {running ? "Gravando..." : "Gravar na planilha agora"}
        </button>
      )}
    </div>
  );
}
