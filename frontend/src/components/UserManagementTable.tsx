import { UserPlus } from "lucide-react";
import { useId, useState } from "react";
import { ROLE_LABELS } from "../config/constants";
import type { UserRead, UserRole } from "../types/domain";
import { formatDateTimeBr } from "../utils/formatters";
import { ConfirmDialog } from "./ConfirmDialog";
import { btnPrimary, btnSecondary, btnSmall, inputBase, labelBase, sectionCard, sectionTitle } from "./ui";

interface UserManagementTableProps {
  users: UserRead[];
  canAdmin: boolean;
  saving: boolean;
  currentUserId?: string;
  onSaveUser: (payload: {
    email: string;
    name: string;
    role: UserRole;
    active: boolean;
  }) => Promise<void>;
  onUpdateUser: (userId: string, patch: { role?: UserRole; active?: boolean }) => Promise<void>;
}

const ROLES: UserRole[] = ["ADMIN", "COORDENADOR", "OPERADOR", "VISUALIZADOR"];

const ROLE_HINTS: Record<UserRole, string> = {
  ADMIN: "tudo, inclusive usuários e ambiente",
  COORDENADOR: "envia lotes, autoriza exceções e edita configurações",
  OPERADOR: "envia lotes e adia itens",
  VISUALIZADOR: "só consulta",
};

type PendingChange =
  | { kind: "role"; user: UserRead; role: UserRole }
  | { kind: "active"; user: UserRead; active: boolean };

export function UserManagementTable({
  users,
  canAdmin,
  saving,
  currentUserId,
  onSaveUser,
  onUpdateUser,
}: UserManagementTableProps) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState<UserRole>("OPERADOR");
  const [pending, setPending] = useState<PendingChange | null>(null);
  const fid = useId();

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !name.trim()) return;
    try {
      await onSaveUser({ email: email.trim(), name: name.trim(), role, active: true });
      setEmail("");
      setName("");
    } catch {
      // Mantém o formulário preenchido; o erro já aparece como aviso.
    }
  };

  const confirmPending = async () => {
    if (!pending) return;
    if (pending.kind === "role") await onUpdateUser(pending.user.id, { role: pending.role });
    else await onUpdateUser(pending.user.id, { active: pending.active });
    setPending(null);
  };

  return (
    <section className={`${sectionCard} space-y-3 text-xs`}>
      <div>
        <h2 className={sectionTitle}>Usuários e perfis de acesso</h2>
        <p className="text-xs text-slate-600">
          O login é feito com a conta Microsoft corporativa. Cadastre o e-mail antes do primeiro acesso.
        </p>
      </div>

      {canAdmin && (
        <form
          onSubmit={(e) => void handleAdd(e)}
          className="rounded-[var(--radius-ndd)] grid items-end gap-3 border border-slate-200 bg-slate-50 p-3 sm:grid-cols-[1fr_1fr_12rem_auto]"
        >
          <div>
            <label htmlFor={`${fid}-email`} className={labelBase}>
              E-mail Microsoft
            </label>
            <input
              id={`${fid}-email`}
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="nome.sobrenome@empresa.com.br"
              className={inputBase}
            />
          </div>
          <div>
            <label htmlFor={`${fid}-name`} className={labelBase}>
              Nome completo
            </label>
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
            <label htmlFor={`${fid}-role`} className={labelBase}>
              Perfil
            </label>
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
          <button type="submit" disabled={saving} className={btnPrimary}>
            <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
            Cadastrar ou atualizar
          </button>
          <p className="text-xs text-slate-600 sm:col-span-4">
            {ROLE_LABELS[role]}: {ROLE_HINTS[role]}.
          </p>
        </form>
      )}

      <div className="rounded-[var(--radius-ndd)] overflow-x-auto border border-[var(--border-crisp)]">
        <table className="w-full border-collapse text-left">
          <thead className="bg-slate-50 text-xs font-bold text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Nome</th>
              <th className="px-3 py-2">E-mail</th>
              <th className="px-3 py-2">Perfil</th>
              <th className="px-3 py-2">Último login</th>
              <th className="px-3 py-2">Acesso</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {users.map((u) => {
              const isSelf = u.id === currentUserId;
              const locked = !canAdmin || saving || isSelf;
              return (
                <tr key={u.id}>
                  <td className="px-3 py-2 font-semibold">
                    {u.name}
                    {isSelf && <span className="ml-1.5 font-normal text-slate-500">(você)</span>}
                  </td>
                  <td className="px-3 py-2">{u.email}</td>
                  <td className="px-3 py-2">
                    <label htmlFor={`${fid}-role-${u.id}`} className="sr-only">
                      Perfil de {u.name}
                    </label>
                    <select
                      id={`${fid}-role-${u.id}`}
                      disabled={locked}
                      title={isSelf ? "Você não pode alterar o próprio perfil." : undefined}
                      value={u.role}
                      onChange={(e) => setPending({ kind: "role", user: u, role: e.target.value as UserRole })}
                      className={`${inputBase} w-auto py-1`}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {ROLE_LABELS[r]}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-3 py-2 text-slate-600 tabular-nums">{formatDateTimeBr(u.last_login_at)}</td>
                  <td className="px-3 py-2">
                    <span className="inline-flex items-center gap-2">
                      <span className={`font-semibold ${u.active ? "text-emerald-800" : "text-rose-800"}`}>
                        {u.active ? "Ativo" : "Inativo"}
                      </span>
                      {canAdmin && !isSelf && (
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => setPending({ kind: "active", user: u, active: !u.active })}
                          className={`${btnSecondary} ${btnSmall}`}
                        >
                          {u.active ? "Desativar" : "Reativar"}
                        </button>
                      )}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <ConfirmDialog
        open={pending !== null}
        title={
          pending?.kind === "role"
            ? "Alterar perfil de acesso?"
            : pending?.kind === "active" && !pending.active
              ? "Desativar usuário?"
              : "Reativar usuário?"
        }
        confirmLabel={
          pending?.kind === "role" ? "Alterar perfil" : pending?.kind === "active" && !pending.active ? "Desativar" : "Reativar"
        }
        tone={pending?.kind === "active" && !pending.active ? "danger" : "primary"}
        busy={saving}
        onCancel={() => setPending(null)}
        onConfirm={() => void confirmPending()}
      >
        {pending?.kind === "role" && (
          <p>
            <strong>{pending.user.name}</strong> passa de {ROLE_LABELS[pending.user.role]} para{" "}
            <strong>{ROLE_LABELS[pending.role]}</strong> ({ROLE_HINTS[pending.role]}).
          </p>
        )}
        {pending?.kind === "active" && (
          <p>
            {pending.active ? (
              <>
                <strong>{pending.user.name}</strong> volta a conseguir entrar no sistema.
              </>
            ) : (
              <>
                <strong>{pending.user.name}</strong> não vai mais conseguir entrar no sistema. O histórico de ações
                continua na auditoria.
              </>
            )}
          </p>
        )}
        <p className="text-xs text-slate-500">A alteração fica registrada na auditoria.</p>
      </ConfirmDialog>
    </section>
  );
}
