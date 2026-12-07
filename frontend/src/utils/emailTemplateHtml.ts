/**
 * Conversão entre o modelo salvo (HTML com {{variavel}}) e o editor visual.
 *
 * No banco o modelo continua sendo HTML com {{variavel}}: o envio, a prévia do lote e a
 * validação do backend não mudam. No editor, cada variável vira uma etiqueta
 * (<span data-variable>) que se move e apaga inteira, para ninguém quebrar uma chave
 * pela metade. A validação que vale é a do backend (email_template_security.py); as
 * regras daqui só evitam que o editor crie algo que o servidor vai recusar.
 */

export interface TemplateVariable {
  key: string;
  label: string;
  hint: string;
}

export const TEMPLATE_VARIABLES: ReadonlyArray<TemplateVariable> = [
  { key: "saudacao", label: "Saudação", hint: "Bom dia, Boa tarde ou Boa noite, pela hora do envio" },
  { key: "contato", label: "Nome do contato", hint: "Nome do contato no Salesforce" },
  { key: "cliente", label: "Nome do cliente", hint: "Razão social do cliente" },
  { key: "cnpj", label: "CNPJ", hint: "CNPJ formatado" },
  { key: "pedido", label: "Nº do pedido", hint: "Número do pedido" },
  { key: "produto", label: "Produto", hint: "Produto contratado" },
  { key: "tms", label: "TMS", hint: "TMS do cliente" },
  { key: "suporte_email", label: "E-mail do suporte", hint: "Preenchido em Canais do suporte" },
  { key: "suporte_telefone", label: "Telefone do suporte", hint: "Preenchido em Canais do suporte" },
  { key: "suporte_portal", label: "Link do portal", hint: "Portal de Suporte Integrado (Canais do suporte)" },
  { key: "suporte_central_ajuda", label: "Link da central de ajuda", hint: "Central de Ajuda (Canais do suporte)" },
];

const KNOWN_KEYS = new Set([...TEMPLATE_VARIABLES.map((v) => v.key), "suporte_horario"]);

export function variableLabel(key: string): string {
  return TEMPLATE_VARIABLES.find((v) => v.key === key)?.label ?? key;
}

function isKnownVariable(key: string): boolean {
  return KNOWN_KEYS.has(key);
}

/** Atalhos de link: o endereço vem dos Canais do suporte na hora do envio. */
export const SUPPORT_LINK_TARGETS: ReadonlyArray<{ href: string; label: string }> = [
  { href: "{{suporte_portal}}", label: "Portal de suporte" },
  { href: "{{suporte_central_ajuda}}", label: "Central de ajuda" },
  { href: "mailto:{{suporte_email}}", label: "E-mail do suporte" },
];

const SAFE_URL = /^https?:\/\/[^\s"'<>`\\]+$/i;
const SAFE_MAILTO = /^mailto:[^\s"'<>`\\]+$/i;
const SAFE_TEL = /^tel:[0-9+()\-. ]+$/i;
const PLACEHOLDER = /\{\{([a-z_]+)\}\}/g;
const URL_PLACEHOLDERS = new Set(["{{suporte_portal}}", "{{suporte_central_ajuda}}"]);

/** Mesmas regras do backend para href: http(s), mailto ou tel; ou o link inteiro de suporte. */
export function isAllowedEmailHref(raw: string): boolean {
  const href = raw.trim();
  if (URL_PLACEHOLDERS.has(href)) return true;
  const withValues = href.replace(PLACEHOLDER, "x");
  return SAFE_URL.test(withValues) || SAFE_MAILTO.test(withValues) || SAFE_TEL.test(withValues);
}

/** Completa o que a pessoa digitou: "site.com" vira https://site.com, um e-mail vira mailto:. */
export function normalizeLinkInput(raw: string): string {
  const value = raw.trim();
  if (!value) return "";
  if (/^(https?:|mailto:|tel:)/i.test(value) || value.startsWith("{{")) return value;
  // Outro esquema (javascript:, data:...): devolve como está para a validação recusar.
  if (/^[a-z][a-z0-9+.-]*:(?!\d)/i.test(value)) return value;
  if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return `mailto:${value}`;
  return `https://${value}`;
}

/** Modelo salvo → HTML do editor: {{x}} em texto vira etiqueta; dentro de href fica como está. */
export function toEditorHtml(stored: string): string {
  const doc = new DOMParser().parseFromString(`<body>${stored}</body>`, "text/html");
  const walker = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT);
  const textNodes: Text[] = [];
  while (walker.nextNode()) textNodes.push(walker.currentNode as Text);

  for (const node of textNodes) {
    const text = node.data;
    PLACEHOLDER.lastIndex = 0;
    if (!PLACEHOLDER.test(text)) continue;
    PLACEHOLDER.lastIndex = 0;

    const fragment = doc.createDocumentFragment();
    let cursor = 0;
    for (const match of text.matchAll(PLACEHOLDER)) {
      const [token, key] = match;
      const at = match.index ?? 0;
      if (!isKnownVariable(key)) continue;
      if (at > cursor) fragment.append(text.slice(cursor, at));
      const chip = doc.createElement("span");
      chip.setAttribute("data-variable", key);
      chip.textContent = token;
      fragment.append(chip);
      cursor = at + token.length;
    }
    if (cursor === 0) continue;
    if (cursor < text.length) fragment.append(text.slice(cursor));
    node.replaceWith(fragment);
  }
  return doc.body.innerHTML;
}

/**
 * HTML do editor → modelo salvo: cada etiqueta volta a ser {{x}}.
 *
 * Item de lista com um parágrafo só perde o <p>: no Outlook o parágrafo dentro do <li>
 * ganha margem e a lista fica espaçada demais.
 */
export function fromEditorHtml(editorHtml: string): string {
  return editorHtml
    .replace(/<span data-variable="([a-z_]+)"[^>]*>[^<]*<\/span>/g, (chip, key: string) =>
      isKnownVariable(key) ? `{{${key}}}` : chip
    )
    .replace(/<li><p>((?:(?!<\/?p>)[\s\S])*)<\/p><\/li>/g, "<li>$1</li>")
    .replace(/(<p><\/p>)+$/, "");
}
