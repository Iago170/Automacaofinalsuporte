import { ShieldCheck } from "lucide-react";
import { useId, useState } from "react";
import { NddLogo } from "../components/NddLogo";
import { btnPrimary, btnSecondary, inputBase, labelBase } from "../components/ui";
import { ROLE_LABELS } from "../config/constants";
import type { UserRole } from "../types/domain";

interface LoginPageProps {
  devLocalAuthEnabled: boolean;
  error: string | null;
  onDevLogin: (email: string, name: string, role: UserRole) => Promise<void>;
}

const ROLES: UserRole[] = ["ADMIN", "COORDENADOR", "OPERADOR", "VISUALIZADOR"];

export function LoginPage({ devLocalAuthEnabled, error, onDevLogin }: LoginPageProps) {
  const [email, setEmail] = useState("operador.local@empresa.com.br");
  const [name, setName] = useState("Operador Local");
  const [role, setRole] = useState<UserRole>("ADMIN");
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const fid = useId();

  const handleDevSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setLocalError(null);
    try {
      await onDevLogin(email, name, role);
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : "Erro ao autenticar.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="grid min-h-screen grid-cols-[minmax(0,1fr)] bg-ground lg:grid-cols-[minmax(360px,0.9fr)_minmax(0,1.1fr)]">
      <section className="flex flex-col justify-between gap-10 bg-ink px-8 py-10 text-white lg:px-14 lg:py-14">
        <NddLogo className="h-10 self-start text-white" />
        <div className="max-w-sm">
          <h1 className="text-3xl leading-tight font-bold tracking-tight">Tombamento</h1>
          <p className="mt-3 text-sm leading-relaxed text-[#c9ccd3]">
            Passagem de clientes da implantação para o suporte. Nenhum e-mail sai sem a confirmação de uma pessoa.
          </p>
        </div>
      </section>

      <div className="flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-[var(--radius-ndd)] border border-line bg-white p-7">
        <div className="mb-5 flex items-center gap-2.5 border-b border-line pb-5">
          <ShieldCheck className="h-5 w-5 text-ink" aria-hidden="true" />
          <div>
            <h2 className="text-base font-bold text-ink">Entrar</h2>
            <p className="text-xs text-muted">Acesso restrito a colaboradores autorizados</p>
          </div>
        </div>

        {(error || localError) && (
          <div role="alert" className="rounded-[var(--radius-ndd)] mb-4 border border-rose-300 bg-rose-50 p-3 text-xs text-rose-900">
            {localError || error}
          </div>
        )}

        <a
          href="/api/auth/login"
          className={`${btnPrimary} w-full py-2.5`}
        >
          Entrar com Microsoft (Entra ID)
        </a>

        {devLocalAuthEnabled && (
          <form
            onSubmit={(e) => void handleDevSubmit(e)}
            className="mt-6 space-y-3 border-t border-line pt-5 text-xs"
          >
            <div className="font-bold text-amber-900">
              Modo desenvolvimento local (bloqueado em produção)
            </div>
            <div>
              <label htmlFor={`${fid}-email`} className={labelBase}>E-mail corporativo</label>
              <input
                id={`${fid}-email`}
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className={inputBase}
              />
            </div>
            <div>
              <label htmlFor={`${fid}-name`} className={labelBase}>Nome</label>
              <input
                id={`${fid}-name`}
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className={inputBase}
              />
            </div>
            <div>
              <label htmlFor={`${fid}-role`} className={labelBase}>Perfil de acesso</label>
              <select
                id={`${fid}-role`}
                value={role}
                onChange={(e) => setRole(e.target.value as UserRole)}
                className={inputBase}
              >
                {ROLES.map((r) => (
                  <option key={r} value={r}>
                    {ROLE_LABELS[r]}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className={`${btnSecondary} w-full`}
            >
              {submitting ? "Entrando..." : "Entrar em Modo Local"}
            </button>
          </form>
        )}
      </div>
      </div>
    </main>
  );
}
