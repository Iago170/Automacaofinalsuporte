import { describe, expect, it } from "vitest";
import { formatCnpj } from "../utils/cnpj";

describe("formatCnpj", () => {
  it("formats 14 digits into XX.XXX.XXX/XXXX-XX", () => {
    expect(formatCnpj("02606844000106")).toBe("02.606.844/0001-06");
  });

  it("returns original input when length is not 14", () => {
    expect(formatCnpj("123")).toBe("123");
  });
});
