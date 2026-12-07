import { useCallback, useEffect, useState } from "react";
import { useAuth } from "./hooks/useAuth";
import { useHealth } from "./hooks/useHealth";
import { AppRail, type AppPageId } from "./components/AppRail";
import { LoadingState } from "./components/StateFeedback";
import { AuditProblemsPage } from "./pages/AuditProblemsPage";
import { LoginPage } from "./pages/LoginPage";
import { SettingsUsersPage } from "./pages/SettingsUsersPage";
import { TombamentoQueuePage } from "./pages/TombamentoQueuePage";

const PAGE_IDS: AppPageId[] = ["queue", "audit", "settings"];

function readPageFromUrl(): AppPageId {
  const view = new URLSearchParams(window.location.search).get("view");
  return PAGE_IDS.includes(view as AppPageId) ? (view as AppPageId) : "queue";
}

export function App() {
  const { session, loading, error, refresh, loginLocal, logout } = useAuth();
  const [activePage, setActivePageState] = useState<AppPageId>(readPageFromUrl);

  // A tela ativa fica na URL: Voltar/Avançar do navegador e F5 mantêm o lugar.
  const setActivePage = useCallback((page: AppPageId) => {
    setActivePageState(page);
    const url = new URL(window.location.href);
    if (url.searchParams.get("view") === page) return;
    url.searchParams.set("view", page);
    if (page !== "queue") url.searchParams.delete("tab");
    window.history.pushState({ view: page }, "", url);
    window.scrollTo({ top: 0 });
  }, []);

  useEffect(() => {
    const onPop = () => setActivePageState(readPageFromUrl());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const isAuthenticated = Boolean(session?.authenticated && session.user);
  const { health, refreshHealth } = useHealth(isAuthenticated);

  if (loading) {
    return (
      <div className="min-h-screen bg-ground p-8">
        <LoadingState message="Validando sessão corporativa..." />
      </div>
    );
  }

  if (!isAuthenticated || !session?.user) {
    return (
      <LoginPage
        devLocalAuthEnabled={Boolean(session?.dev_local_auth_enabled)}
        error={error}
        onDevLogin={loginLocal}
      />
    );
  }

  return (
    <div className="min-h-screen bg-ground lg:flex">
      <AppRail
        user={session.user}
        environmentMode={session.environment_mode}
        salesforceMode={session.salesforce_mode}
        activePage={activePage}
        onNavigate={setActivePage}
        onLogout={() => void logout()}
      />

      <main id="conteudo" className="mx-auto w-full max-w-[1480px] min-w-0 flex-1 px-5 py-6 lg:px-8">
        {/* A fila continua montada nas outras telas para não perder a seleção do lote. */}
        <div hidden={activePage !== "queue"}>
          <TombamentoQueuePage
            userRole={session.user.role}
            userName={session.user.name}
            health={health}
            onRefreshHealth={refreshHealth}
            onOpenHistory={() => setActivePage("audit")}
          />
        </div>
        {activePage === "audit" && <AuditProblemsPage userRole={session.user.role} />}
        {activePage === "settings" && (
          <SettingsUsersPage
            userRole={session.user.role}
            currentUserId={session.user.id}
            onSettingsChanged={async () => {
              await refresh();
              await refreshHealth();
            }}
          />
        )}
      </main>
    </div>
  );
}

export default App;
