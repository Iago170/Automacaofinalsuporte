import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { VerdictBadge } from "../components/VerdictBadge";

describe("VerdictBadge", () => {
  it("renders TMS exclusion label when ruleCode is EXCLUDED_BY_TMS_FILTER", () => {
    render(<VerdictBadge status="BLOCKED" ruleCode="EXCLUDED_BY_TMS_FILTER" />);
    expect(screen.getByText("Excluído por Filtro TMS")).toBeInTheDocument();
  });

  it("renders ready label for READY_FOR_HANDOFF", () => {
    render(<VerdictBadge status="READY_FOR_HANDOFF" />);
    expect(screen.getByText("Pronto para tombar")).toBeInTheDocument();
  });
});
