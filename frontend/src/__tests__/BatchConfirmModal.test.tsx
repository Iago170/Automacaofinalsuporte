import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { BatchConfirmModal } from "../components/BatchConfirmModal";
import type { BatchPreviewResponse, EnvironmentMode } from "../types/domain";

function buildPreview(environment_mode: EnvironmentMode): BatchPreviewResponse {
  return {
    environment_mode,
    salesforce_mode: "stub",
    total_selected: 1,
    valid_email_count: 1,
    missing_email_count: 0,
    exception_count: 0,
    already_dispatched_count: 0,
    items: [
      {
        item_id: "item-1",
        cnpj_normalized: "12345678000190",
        order_number: "PED-1",
        product: "CIOT",
        client_name: "Transportadora Alfa",
        tms_name: "NDD",
        spreadsheet_status: "Pendente tombar para suporte",
        operational_status: "READY_FOR_HANDOFF",
        effective_recipient: "teste@empresa.com.br",
        original_client_email: "contato@alfa.com.br",
        email_subject: "Bem-vindo",
        email_html_preview: "<p>Olá</p>",
        warnings: [],
        already_dispatched_in_prod: false,
        is_exception_item: false,
      },
    ],
  };
}

function renderModal(environment_mode: EnvironmentMode) {
  const onConfirm = vi.fn().mockResolvedValue(undefined);
  render(
    <BatchConfirmModal
      preview={buildPreview(environment_mode)}
      userRole="OPERADOR"
      userName="Operador Logado"
      executing={false}
      onClose={vi.fn()}
      onConfirm={onConfirm}
    />
  );
  return onConfirm;
}

const confirmButton = () => screen.getByRole("button", { name: /enviar|confirmar/i });

describe("BatchConfirmModal — quem tombou", () => {
  it("homologação exige o nome e o envia na confirmação", () => {
    const onConfirm = renderModal("TEST");

    expect(confirmButton()).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Quem está tombando"), { target: { value: "  Maria Teste " } });
    expect(confirmButton()).toBeEnabled();

    fireEvent.click(confirmButton());
    expect(onConfirm).toHaveBeenCalledWith(expect.objectContaining({ performedByName: "Maria Teste" }));
  });

  it("produção usa o usuário logado, sem campo de nome", () => {
    const onConfirm = renderModal("PRODUCTION");

    expect(screen.queryByLabelText("Quem está tombando")).toBeNull();
    expect(screen.getByText("Operador Logado")).toBeInTheDocument();

    fireEvent.click(confirmButton());
    expect(onConfirm).toHaveBeenCalledWith(expect.objectContaining({ performedByName: undefined }));
  });
});
