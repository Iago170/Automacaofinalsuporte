import { FlaskConical, History, ListChecks, LogOut, Settings2, ShieldAlert, type LucideIcon } from "lucide-react";
import { ROLE_LABELS } from "../config/constants";
import type { EnvironmentMode, UserRead } from "../types/domain";
import { NddLogo } from "./NddLogo";

export type AppPageId = "queue" | "audit" | "settings";

const NAV_ITEMS: ReadonlyArray<{ id: AppPageId; label: string; icon: LucideIcon }> = [
  { id: "queue", label: "Fila de Tombamento", icon: ListChecks },
  { id: "audit", label: "Auditoria & Problemas", icon: History },
  { id: "settings", label: "Configurações & Usuários", icon: Settings2 },
];

const onDarkFocus =
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ndd-cyan";

interface AppRailProps {
  user: UserRead;
  environmentMode: EnvironmentMode;
  salesforceMode: string;
  activePage: AppPageId;
  onNavigate: (page: AppPageId) => void;
  onLogout: () => void;
}

/**
 * Trilho lateral escuro (tinta do wordmark ndd). Em telas estreitas vira uma barra no topo.
 * O bloco de ambiente fica sempre visível: é o que diz se o envio vai para clientes reais.
 */
export function AppRail({ user, environmentMode, salesforceMode, activePage, onNavigate, onLogout }: AppRailProps) {
  return (
    <aside className="z-30 flex flex-wrap items-center gap-3 bg-ink px-4 py-3 text-white lg:sticky lg:top-0 lg:h-screen lg:w-[232px] lg:shrink-0 lg:flex-col lg:flex-nowrap lg:items-stretch lg:gap-0 lg:px-4 lg:py-5">
      <div className="flex items-center gap-3 lg:mb-7 lg:flex-col lg:items-start">
        <NddLogo className="h-7 text-white lg:ml-1 lg:h-8" />
        <p className="hidden text-sm font-bold tracking-tight sm:block lg:px-1 lg:text-base">Tombamento</p>
      </div>

      <nav aria-label="Navegação principal" className="order-last flex w-full flex-wrap gap-1 lg:order-none lg:w-auto lg:flex-col">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
          const active = activePage === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => onNavigate(id)}
              aria-current={active ? "page" : undefined}
              className={`flex shrink-0 items-center gap-2 rounded-[var(--radius-ndd)] px-2.5 py-2 text-left text-xs font-semibold whitespace-nowrap lg:gap-2.5 lg:px-3 lg:py-2.5 transition-colors duration-150 ${onDarkFocus} ${
                active ? "bg-white text-ink" : "text-[#c9ccd3] hover:bg-ink-soft hover:text-white"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {label}
            </button>
          );
        })}
      </nav>

      <div className="ml-auto flex flex-wrap items-center gap-2 lg:mt-auto lg:ml-0 lg:flex-col lg:items-stretch lg:gap-3">
        <EnvironmentBlock environmentMode={environmentMode} />
        {salesforceMode !== "live" && (
          <p
            title="O Salesforce está em modo simulado: nenhum e-mail real sai pelo Salesforce."
            className="hidden items-center gap-1.5 text-xs text-[#c9ccd3] lg:flex lg:px-1"
          >
            <FlaskConical className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Salesforce simulado
          </p>
        )}
        <div className="flex items-center gap-2 border-[#2c2e33] lg:border-t lg:pt-3">
          <div className="hidden min-w-0 flex-1 text-xs sm:block lg:px-1">
            <p className="truncate font-semibold">{user.name}</p>
            <p className="text-[#a9adb6]">{ROLE_LABELS[user.role]}</p>
          </div>
          <button
            type="button"
            onClick={onLogout}
            aria-label="Sair"
            title="Sair"
            className={`rounded-[var(--radius-ndd)] p-2 text-[#c9ccd3] transition-colors hover:bg-ink-soft hover:text-white ${onDarkFocus}`}
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </aside>
  );
}

function EnvironmentBlock({ environmentMode }: { environmentMode: EnvironmentMode }) {
  const isProd = environmentMode === "PRODUCTION";
  return (
    <div
      data-testid="environment-badge"
      title={
        isProd
          ? "Produção: e-mails vão para os clientes e a planilha é atualizada na gravação diária."
          : "Teste: e-mails vão para o endereço de homologação e a planilha não é alterada."
      }
      className={`flex items-start gap-2 rounded-[var(--radius-ndd)] px-3 py-2.5 text-xs ${
        isProd ? "bg-rose-600 text-white" : "bg-amber-300 text-ink"
      }`}
    >
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>
        <span className="block font-bold tracking-wide uppercase">{isProd ? "Produção" : "Teste"}</span>
        <span className="hidden lg:block">{isProd ? "E-mails vão para clientes reais" : "Homologação: nada sai para clientes"}</span>
      </span>
    </div>
  );
}
