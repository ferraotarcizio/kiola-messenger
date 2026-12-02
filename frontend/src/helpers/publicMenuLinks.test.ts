import { describe, expect, it } from "vitest";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import { getPublicMenuLinks } from "./publicMenuLinks";

const pt = testDictionary("pt");
const en = testDictionary("en");

describe("getPublicMenuLinks", () => {
  it("labels the login page links in Portuguese, with Register highlighted", () => {
    const links = getPublicMenuLinks(pt, "register");

    expect(links.map((link) => link.label)).toEqual([
      "Funcionalidades",
      "Tutoriais",
      "Contacto",
      "Registar",
    ]);
    expect(links.at(-1)).toMatchObject({ href: "/register", highlight: true });
  });

  it("labels the register page links in English, with Sign in highlighted", () => {
    const links = getPublicMenuLinks(en, "login");

    expect(links.map((link) => link.label)).toEqual([
      "Features",
      "Tutorials",
      "Contact",
      "Sign in",
    ]);
    expect(links.at(-1)).toMatchObject({ href: "/login", highlight: true });
  });

  it("has no highlighted link when there is no action", () => {
    const links = getPublicMenuLinks(en, null);

    expect(links).toHaveLength(3);
    expect(links.some((link) => link.highlight)).toBe(false);
  });

  it("keeps every href free of a locale prefix", () => {
    for (const dictionary of [pt, en]) {
      for (const action of ["register", "login", null] as const) {
        for (const link of getPublicMenuLinks(dictionary, action)) {
          expect(link.href).toMatch(/^(#|\/(?!pt\/|en\/))/);
        }
      }
    }
  });
});
