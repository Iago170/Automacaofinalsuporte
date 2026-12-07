import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { OnboardingTable } from "../components/OnboardingTable";
import type { OnboardingItem } from "../types/domain";

const SAMPLE_ITEMS: OnboardingItem[] = [
  {
    id: "item-1",
    cnpj_normalized: "12345678000190",
    order_number: "PED-1",
    product: "CIOT",
    client_name: "Transportadora Alfa",
    partner_name: "NDD",
    tms_name: "NDD",
    responsible_name: "Operador",
    spreadsheet_status: "Pendente tombar para suporte",
    salesforce_account_id: "001",
    salesforce_contact_name: "Contato",
    salesforce_contact_email: "contato@alfa.com.br",
    verdict: "READY_FOR_HANDOFF",
    operational_status: "READY_FOR_HANDOFF",
    applied_rule_code: "READY_PENDING_HANDOFF_CONFIRMED",
    verdict_reason: "OK",
    evidences: {},
    eligible_since: new Date().toISOString(),
    deferred_for_date: null,
    deferred_reason: null,
    last_synced_at: new Date().toISOString(),
  },
  {
    id: "item-2",
    cnpj_normalized: "98765432000110",
    order_number: "PED-2",
    product: "VPO",
    client_name: "Cliente nddPay",
    partner_name: "NDD",
    tms_name: "NDD",
    responsible_name: "Operador",
    spreadsheet_status: "Pendente preencher KYC - nddPay",
    salesforce_account_id: "002",
    salesforce_contact_name: "Contato 2",
    salesforce_contact_email: "kyc@cliente.com.br",
    verdict: "MANUAL_REQUIRED",
    operational_status: "MANUAL_REQUIRED",
    applied_rule_code: "PROTECTED_NDDPAY",
    verdict_reason: "Manual",
    evidences: {},
    eligible_since: null,
    deferred_for_date: null,
    deferred_reason: null,
    last_synced_at: new Date().toISOString(),
  },
  {
    id: "item-3",
    cnpj_normalized: "11222333000181",
    order_number: "PED-3",
    product: "CIOT",
    client_name: "Cliente VIP",
    partner_name: "NDD",
    tms_name: "NDD",
    responsible_name: "Operador",
    spreadsheet_status: "Suporte Premium VIP",
    salesforce_account_id: "003",
    salesforce_contact_name: "Contato 3",
    salesforce_contact_email: "vip@cliente.com.br",
    verdict: "PROTECTED",
    operational_status: "PROTECTED",
    applied_rule_code: "PROTECTED_VIP_OR_HYPERCARE",
    verdict_reason: "Protegido",
    evidences: {},
    eligible_since: null,
    deferred_for_date: null,
    deferred_reason: null,
    last_synced_at: new Date().toISOString(),
  },
];

describe("OnboardingTable", () => {
  it("permite selecionar nddPay (exceção), trava Hypercare/VIP e aciona selecionar todos", () => {
    const onToggleAll = vi.fn();
    render(
      <OnboardingTable
        items={SAMPLE_ITEMS}
        selectedIds={new Set()}
        canOperate={true}
        onToggleSelect={vi.fn()}
        onToggleSelectAll={onToggleAll}
        onOpenDetail={vi.fn()}
        onDeferItem={vi.fn()}
        onRestoreItem={vi.fn()}
      />
    );

    expect(screen.getByLabelText(/Selecionar Cliente nddPay pedido PED-2/i)).toBeEnabled();
    expect(screen.getByLabelText(/Selecionar Cliente VIP pedido PED-3/i)).toBeDisabled();

    fireEvent.click(screen.getByLabelText("Selecionar todos"));
    expect(onToggleAll).toHaveBeenCalledTimes(1);
  });
});
