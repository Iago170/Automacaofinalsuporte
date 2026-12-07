import { describe, expect, it } from "vitest";
import { greetingFor, renderEmailPreview } from "../utils/emailPreview";

const support = {
  email: "suportelog@ndd.tech",
  telefone: "+55 (49) 3251-8070 (opção 2)",
  portal: "https://suportelog.ellevo.com/attendant/home",
  central_ajuda: "https://helpcenter.ndd.tech",
};

describe("greetingFor", () => {
  it.each([
    [4, "Boa noite"],
    [5, "Bom dia"],
    [11, "Bom dia"],
    [12, "Boa tarde"],
    [17, "Boa tarde"],
    [18, "Boa noite"],
  ])("hora %i → %s", (hour, expected) => {
    expect(greetingFor(hour)).toBe(expected);
  });
});

describe("renderEmailPreview", () => {
  it("fills subject, greeting (Brasília time) and support links", () => {
    // 12:00 UTC = 09:00 em Brasília.
    const { subject, html } = renderEmailPreview(
      "Finalização Implantação - {{cliente}}",
      '<p>{{saudacao}},</p><a href="{{suporte_portal}}">Suporte Log - NDD</a>',
      support,
      new Date("2026-12-04T12:00:00Z")
    );
    expect(subject).toBe("Finalização Implantação - Transportadora Exemplo Ltda");
    expect(html).toContain("<p>Bom dia,</p>");
    expect(html).toContain('href="https://suportelog.ellevo.com/attendant/home"');
  });

  it("escapes values typed in the support fields", () => {
    const { html } = renderEmailPreview("", "<p>{{suporte_telefone}}</p>", {
      ...support,
      telefone: '<img src=x onerror="alert(1)">',
    });
    expect(html).not.toContain("<img");
    expect(html).toContain("&lt;img");
  });
});
