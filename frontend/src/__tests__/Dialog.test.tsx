import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Dialog } from "../components/Dialog";

describe("Dialog", () => {
  it("é anunciado como diálogo e fecha com Esc", () => {
    const onClose = vi.fn();
    render(
      <Dialog open onClose={onClose} title="Confirmar envio">
        <p>conteúdo</p>
      </Dialog>
    );

    expect(screen.getByRole("dialog", { name: "Confirmar envio" })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("não fecha com Esc enquanto está travado (lote em execução)", () => {
    const onClose = vi.fn();
    render(
      <Dialog open locked onClose={onClose} title="Enviando">
        <p>conteúdo</p>
      </Dialog>
    );

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).not.toHaveBeenCalled();
  });
});
