import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RichEmailEditor } from "../components/RichEmailEditor";

describe("RichEmailEditor", () => {
  it("mostra cada dado do cliente como etiqueta com nome amigável", () => {
    render(
      <RichEmailEditor value="<p>Olá {{contato}}, pedido {{pedido}}</p>" onChange={() => {}} editable labelId="x" />
    );

    expect(screen.getByText("Nome do contato")).toHaveClass("email-var");
    expect(screen.getByText("Nº do pedido")).toHaveClass("email-var");
    expect(screen.queryByText(/\{\{contato\}\}/)).not.toBeInTheDocument();
  });

  it("sem permissão de edição não mostra a barra nem o modo HTML", () => {
    render(<RichEmailEditor value="<p>Texto</p>" onChange={() => {}} editable={false} labelId="x" />);

    expect(screen.queryByRole("toolbar")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Ver HTML/i })).not.toBeInTheDocument();
    expect(screen.getByRole("textbox")).toHaveAttribute("contenteditable", "false");
  });

  it("modo HTML mostra o modelo salvo, com as variáveis no formato {{nome}}", () => {
    const onChange = vi.fn();
    render(<RichEmailEditor value="<p>Oi {{cliente}}</p>" onChange={onChange} editable labelId="x" />);

    fireEvent.click(screen.getByRole("button", { name: /Ver HTML/i }));
    const textarea = screen.getByRole("textbox") as HTMLTextAreaElement;

    expect(textarea.value).toBe("<p>Oi {{cliente}}</p>");
    fireEvent.change(textarea, { target: { value: "<p>Oi {{contato}}</p>" } });
    expect(onChange).toHaveBeenCalledWith("<p>Oi {{contato}}</p>");
  });

  it("recusa link javascript: no painel de link", () => {
    render(<RichEmailEditor value="<p>Texto</p>" onChange={() => {}} editable labelId="x" />);

    fireEvent.click(screen.getByRole("button", { name: "Inserir ou editar link" }));
    fireEvent.change(screen.getByLabelText("Endereço do link"), { target: { value: "javascript:alert(1)" } });
    fireEvent.click(screen.getByRole("button", { name: "Aplicar" }));

    expect(screen.getByText(/Use um endereço completo/)).toBeInTheDocument();
  });
});
