import { describe, expect, it } from "vitest";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import { REPOSITORY_URL } from "@/lib/site";
import { getPublicMenuLinks } from "./publicMenuLinks";

const pt = testDictionary("pt");
const en = testDictionary("en");

describe("getPublicMenuLinks", () => {
  it("labels the login page links in Portuguese, with Register highlighted", () => {
    const links = getPublicMenuLinks(pt, "register");

    expect(links.map((link) => link.label)).toEqual([
      "Funcionalidades",
      "Como funciona",
      "Código-fonte",
      "Tutoriais",
      "Registar",
    ]);
    expect(links.at(-1)).toMatchObject({ href: "/register", highlight: true });
  });

  it("labels the register page links in English, with Sign in highlighted", () => {
    const links = getPublicMenuLinks(en, "login");

    expect(links.map((link) => link.label)).toEqual([
      "Features",
      "How it works",
      "Source code",
      "Tutorials",
      "Sign in",
    ]);
    expect(links.at(-1)).toMatchObject({ href: "/login", highlight: true });
  });

  it("has no highlighted link when there is no action", () => {
    const links = getPublicMenuLinks(en, null);

    expect(links).toHaveLength(4);
    expect(links.some((link) => link.highlight)).toBe(false);
  });

  it("points the two anchors at the sections of the home page", () => {
    const links = getPublicMenuLinks(en, null);
    expect(links[0].href).toBe("#features");
    expect(links[1].href).toBe("#how-it-works");
  });

  it("opens the source code of the project in another tab", () => {
    const source = getPublicMenuLinks(en, null).find(
      (link) => link.label === "Source code",
    );
    expect(source).toMatchObject({ href: REPOSITORY_URL, external: true });
  });

  it("marks Tutorials as Coming soon, because the page does not exist yet", () => {
    for (const dictionary of [pt, en]) {
      const tutorials = getPublicMenuLinks(dictionary, null).find(
        (link) => link.href === "/tutorials",
      );
      expect(tutorials?.comingSoon).toBe(true);
    }
  });

  it("marks nothing else as Coming soon", () => {
    const soon = getPublicMenuLinks(en, "login").filter(
      (link) => link.comingSoon,
    );
    expect(soon.map((link) => link.href)).toEqual(["/tutorials"]);
  });

  it("keeps every internal href free of a locale prefix", () => {
    for (const dictionary of [pt, en]) {
      for (const action of ["register", "login", null] as const) {
        for (const link of getPublicMenuLinks(dictionary, action)) {
          if (link.external) continue;
          expect(link.href).toMatch(/^(#|\/(?!pt\/|en\/))/);
        }
      }
    }
  });
});
