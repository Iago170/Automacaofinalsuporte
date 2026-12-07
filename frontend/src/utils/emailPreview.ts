/**
 * Prévia local do e-mail ao cliente, com um cliente fictício.
 *
 * Espelha backend/app/services/email_renderer.py: os valores são escapados antes de entrar
 * no HTML e a saudação segue a hora de Brasília. A prévia do lote continua sendo a fonte da
 * verdade (renderizada pela API com os dados reais); esta serve para editar o modelo vendo o
 * resultado enquanto se digita.
 */

export interface SupportContactPreview {
  email: string;
  telefone: string;
  portal: string;
  central_ajuda: string;
}

const EXAMPLE_CLIENT = {
  cliente: "Transportadora Exemplo Ltda",
  contato: "Maria Exemplo",
  cnpj: "11.222.333/0001-81",
  pedido: "PED-000123",
  produto: "nddCargo",
  tms: "TMS Exemplo",
} as const;

const APP_TIMEZONE = "America/Sao_Paulo";

export function greetingFor(hour: number): string {
  if (hour >= 5 && hour < 12) return "Bom dia";
  if (hour >= 12 && hour < 18) return "Boa tarde";
  return "Boa noite";
}

function currentHourInAppTimezone(now: Date): number {
  const hour = new Intl.DateTimeFormat("pt-BR", { hour: "numeric", hourCycle: "h23", timeZone: APP_TIMEZONE }).format(now);
  return Number.parseInt(hour, 10);
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#x27;");
}

// Uma passada só, como no backend: um valor que contenha "{{...}}" não é expandido de novo.
function applyPlaceholders(template: string, variables: Record<string, string>, escapeValues: boolean): string {
  return template.replace(/\{\{([a-z_]+)\}\}/g, (token, key: string) => {
    if (!Object.hasOwn(variables, key)) return token;
    return escapeValues ? escapeHtml(variables[key]) : variables[key];
  });
}

export function renderEmailPreview(
  subjectTemplate: string,
  bodyTemplate: string,
  support: SupportContactPreview,
  now: Date = new Date()
): { subject: string; html: string } {
  const variables: Record<string, string> = {
    saudacao: greetingFor(currentHourInAppTimezone(now)),
    ...EXAMPLE_CLIENT,
    suporte_email: support.email,
    suporte_telefone: support.telefone,
    suporte_portal: support.portal,
    suporte_central_ajuda: support.central_ajuda,
  };
  const subject = applyPlaceholders(subjectTemplate, variables, false).replace(/[\r\n]+/g, " ").trim();
  const body = applyPlaceholders(bodyTemplate, variables, true);
  // Fonte e tamanho próximos do que o Outlook usa por padrão, só para a prévia.
  const html = `<div style="font-family:Calibri,Arial,sans-serif;font-size:14px;line-height:1.45;color:#111;padding:4px 8px">${body}</div>`;
  return { subject, html };
}
