import { Editor } from "@tiptap/core";
import { describe, expect, it } from "vitest";
import { emailEditorExtensions } from "../components/emailEditorExtensions";
import {
  fromEditorHtml,
  isAllowedEmailHref,
  normalizeLinkInput,
  toEditorHtml,
} from "../utils/emailTemplateHtml";

// Trecho do modelo padrão (backend/app/config/constants.py) com os casos que importam:
// variáveis em texto, em href e em mailto:, listas, negrito, itálico e <br>.
const STORED = [
  "<p>{{saudacao}},</p>",
  "<p><strong>Portais de apoio</strong></p>",
  '<ol><li><strong>Portal de Suporte Integrado</strong><br>Acesse: <a target="_blank" rel="noopener noreferrer nofollow" href="{{suporte_portal}}">Suporte Log - NDD</a></li>',
  '<li>Acesse: <a target="_blank" rel="noopener noreferrer nofollow" href="{{suporte_central_ajuda}}">{{suporte_central_ajuda}}</a><br><em>Dica</em></li></ol>',
  '<p>E-mail: <a target="_blank" rel="noopener noreferrer nofollow" href="mailto:{{suporte_email}}">{{suporte_email}}</a></p>',
  "<ul><li>CNPJ da empresa;</li><li>Nome completo;</li></ul>",
].join("");

function roundTrip(stored: string): string {
  const editor = new Editor({ extensions: emailEditorExtensions(), content: toEditorHtml(stored) });
  const out = fromEditorHtml(editor.getHTML());
  editor.destroy();
  return out;
}

describe("conversão modelo ⇄ editor", () => {
  it("variável em texto vira etiqueta; em href continua como está", () => {
    const html = toEditorHtml('<p>Olá {{contato}}, <a href="{{suporte_portal}}">portal</a></p>');

    expect(html).toBe(
      '<p>Olá <span data-variable="contato">{{contato}}</span>, <a href="{{suporte_portal}}">portal</a></p>'
    );
  });

  it("variável desconhecida não vira etiqueta", () => {
    expect(toEditorHtml("<p>{{senha}} {{cliente}}</p>")).toBe(
      '<p>{{senha}} <span data-variable="cliente">{{cliente}}</span></p>'
    );
  });

  it("etiqueta volta a ser {{variavel}}", () => {
    expect(fromEditorHtml('<p>Oi <span data-variable="cliente">{{cliente}}</span></p><p></p>')).toBe(
      "<p>Oi {{cliente}}</p>"
    );
  });

  it("modelo passa pelo editor sem perder variáveis, links nem formatação", () => {
    expect(roundTrip(STORED)).toBe(STORED);
  });

  it("o editor descarta script, imagem, atributos de evento e links javascript:", () => {
    const out = roundTrip(
      '<p onclick="x()">Oi</p><script>alert(1)</script><img src=x onerror=alert(1)>' +
        '<p><a href="javascript:alert(1)">clique</a></p>'
    );

    expect(out).toBe("<p>Oi</p><p>clique</p>");
  });
});

describe("links", () => {
  it.each([
    "https://helpcenter.ndd.tech",
    "http://site.example/a?b=1",
    "mailto:suporte@ndd.tech",
    "mailto:{{suporte_email}}",
    "tel:+55 (49) 3251-8070",
    "{{suporte_portal}}",
    "https://site.example/?c={{cliente}}",
  ])("aceita %s", (href) => {
    expect(isAllowedEmailHref(href)).toBe(true);
  });

  it.each([
    "javascript:alert(1)",
    " JavaScript:alert(1)",
    "data:text/html,<script>",
    "vbscript:x",
    "{{cliente}}",
    "https://a b.example",
    'https://a.example" onmouseover="x',
    "ftp://a.example",
  ])("recusa %s", (href) => {
    expect(isAllowedEmailHref(href)).toBe(false);
  });

  it("completa endereço digitado sem protocolo", () => {
    expect(normalizeLinkInput("helpcenter.ndd.tech")).toBe("https://helpcenter.ndd.tech");
    expect(normalizeLinkInput("suporte@ndd.tech")).toBe("mailto:suporte@ndd.tech");
    expect(normalizeLinkInput("javascript:alert(1)")).toBe("javascript:alert(1)");
    expect(normalizeLinkInput("site.example:8080/a")).toBe("https://site.example:8080/a");
  });
});
