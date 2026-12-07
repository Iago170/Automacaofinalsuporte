/**
 * Classes compartilhadas para que botões, campos e rótulos tenham a mesma
 * aparência e o mesmo foco visível em todas as telas.
 *
 * Mundo "Módulos ndd": raio único (--radius-ndd, 8px), ação primária em tinta
 * (o preto do wordmark ndd), foco em violeta. As cores de marca ficam reservadas
 * às situações da fila; por isso nenhum botão é ciano, violeta ou magenta.
 */
const focusRing =
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ndd-violet";

const btnBase = `inline-flex items-center justify-center gap-1.5 rounded-[var(--radius-ndd)] border px-3.5 py-2 text-xs font-semibold transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50 ${focusRing}`;

export const btnPrimary = `${btnBase} border-ink bg-ink text-white hover:bg-ink-soft`;
export const btnSecondary = `${btnBase} border-line bg-white text-ink hover:border-[#c3c8d0] hover:bg-ground`;
export const btnDanger = `${btnBase} border-rose-700 bg-rose-700 text-white hover:bg-rose-800`;
export const btnWarning = `${btnBase} border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100`;
export const btnSmall = "px-2.5 py-1";

export const inputBase = `w-full rounded-[var(--radius-ndd)] border border-line bg-white px-3 py-2 text-xs text-ink placeholder:text-[#636a78] focus:border-ndd-violet focus:outline-none focus-visible:ring-2 focus-visible:ring-ndd-violet/25 disabled:bg-ground disabled:text-muted`;

export const labelBase = "mb-1 block text-xs font-semibold text-ink";
export const hintBase = "mt-1 text-xs text-muted";

export const sectionCard = "rounded-[var(--radius-ndd)] border border-line bg-white p-5";
export const sectionTitle = "text-base font-bold text-ink";

export { focusRing };
