import type { OnboardingItem } from "../types/domain";

/**
 * Itens que podem entrar num lote. Só Hypercare/VIP (PROTECTED) ficam travados.
 * "Só manual" (- nddPay) e bloqueados entram como exceção, com motivo obrigatório;
 * o backend valida a mesma regra.
 */
export function isSelectable(item: OnboardingItem): boolean {
  return item.operational_status !== "PROTECTED";
}

/** Itens fora da fila padrão: exigem autorização e motivo na confirmação do lote. */
export function isException(item: OnboardingItem): boolean {
  return item.operational_status !== "READY_FOR_HANDOFF";
}
