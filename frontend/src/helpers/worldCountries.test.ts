import { describe, expect, test } from "vitest";
import {
  findWorldCountryByCode,
  getWorldCountryOptions,
} from "./worldCountries";

describe("world country options", () => {
  test("the Portuguese list shows Portuguese names and the English list English names", () => {
    const pt = getWorldCountryOptions("pt").find((option) => option.code === "DE");
    const en = getWorldCountryOptions("en").find((option) => option.code === "DE");
    expect(pt?.names.pt).toBe("Alemanha");
    expect(en?.names.en).toBe("Germany");
  });

  test("the saved name is always the English one", () => {
    expect(findWorldCountryByCode("DE")?.name).toBe("Germany");
    expect(findWorldCountryByCode("PT")?.name).toBe("Portugal");
    expect(findWorldCountryByCode("MZ")?.name).toBe("Mozambique");
    expect(findWorldCountryByCode("MZ")?.names.pt).toBe("Moçambique");
  });

  test("each list is sorted by the name shown in its own language", () => {
    for (const locale of ["pt", "en"] as const) {
      const names = getWorldCountryOptions(locale).map((option) => option.names[locale]);
      const sorted = [...names].sort((a, b) => a.localeCompare(b, locale === "pt" ? "pt-PT" : "en-GB"));
      expect(names).toEqual(sorted);
    }
  });

  test("every option has a name in both languages, a code and a currency", () => {
    for (const option of getWorldCountryOptions("pt")) {
      expect(option.names.pt.length).toBeGreaterThan(0);
      expect(option.names.en.length).toBeGreaterThan(0);
      expect(option.code).toHaveLength(2);
      expect(option.currencyCode.length).toBeGreaterThan(0);
    }
  });

  test("the sorted list is built once per language", () => {
    expect(getWorldCountryOptions("pt")).toBe(getWorldCountryOptions("pt"));
  });

  test("an unknown code finds nothing", () => {
    expect(findWorldCountryByCode("XX")).toBeUndefined();
  });
});
