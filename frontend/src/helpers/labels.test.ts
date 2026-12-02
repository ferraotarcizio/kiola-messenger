import { describe, expect, it } from "vitest";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import { labelFor } from "./labels";

describe("labelFor", () => {
  it("names a known API value in each language", () => {
    expect(labelFor(testDictionary("pt").institutions.status, "approved")).toBe("Aprovada");
    expect(labelFor(testDictionary("en").institutions.status, "approved")).toBe("Approved");
  });

  it("shows an unknown value as received", () => {
    expect(labelFor(testDictionary("pt").institutions.status, "archived")).toBe("archived");
  });

  it("does not read inherited properties", () => {
    expect(labelFor({ active: "Activo" }, "constructor")).toBe("constructor");
  });
});
