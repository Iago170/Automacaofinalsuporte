import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TmsExclusionFilter } from "../components/TmsExclusionFilter";

describe("TmsExclusionFilter", () => {
  it("allows selecting TMSs to exclude from handoff and applies selection", async () => {
    const onApply = vi.fn().mockResolvedValue(undefined);
    render(
      <TmsExclusionFilter
        tmsList={[
          {
            id: "1",
            name: "NDD",
            integration_mode: "INTEGRATED",
            exclude_from_handoff: false,
            external_id: null,
            active: true,
            notes: null,
            item_count: 10,
            ready_before_filter_count: 5,
          },
          {
            id: "2",
            name: "SSW",
            integration_mode: "INTEGRATED",
            exclude_from_handoff: false,
            external_id: null,
            active: true,
            notes: null,
            item_count: 8,
            ready_before_filter_count: 3,
          },
        ]}
        excludedTms={[]}
        updating={false}
        canEdit={true}
        onApplyExclusions={onApply}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Filtro de TMS/i }));
    fireEvent.click(screen.getByLabelText(/SSW/i));
    fireEvent.click(screen.getByRole("button", { name: /Aplicar filtro/i }));

    await waitFor(() => {
      expect(onApply).toHaveBeenCalledWith(["SSW"]);
    });
  });
});
