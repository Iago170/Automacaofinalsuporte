import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SandboxedHtmlPreview } from "../components/SandboxedHtmlPreview";

const MALICIOUS_TEMPLATE = `<p>Olá</p><img src="x" onerror="window.__xss = true">`;

describe("SandboxedHtmlPreview", () => {
  it("isola o HTML num iframe sandbox sem permissões", () => {
    render(<SandboxedHtmlPreview html={MALICIOUS_TEMPLATE} title="Prévia do e-mail" />);

    const frame = screen.getByTitle("Prévia do e-mail");
    expect(frame.tagName).toBe("IFRAME");
    // Atributo vazio = sem scripts, sem same-origin, sem formulários e sem navegação.
    expect(frame.getAttribute("sandbox")).toBe("");
    expect(frame.getAttribute("srcdoc")).toBe(MALICIOUS_TEMPLATE);
  });

  it("não insere o HTML no DOM da aplicação", () => {
    const { container } = render(
      <SandboxedHtmlPreview html={MALICIOUS_TEMPLATE} title="Prévia do e-mail" />
    );

    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("p")).toBeNull();
  });
});
