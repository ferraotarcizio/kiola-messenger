import { describe, expect, test } from "vitest";
import {
  chooseLocale,
  hasLocale,
  localePath,
  negotiateLocale,
  resolveLocaleRedirect,
  stripLocale,
} from "./config";

describe("hasLocale", () => {
  test("accepts the two locales only", () => {
    expect(hasLocale("pt")).toBe(true);
    expect(hasLocale("en")).toBe(true);
    expect(hasLocale("pt-PT")).toBe(false);
    expect(hasLocale("fr")).toBe(false);
    expect(hasLocale("")).toBe(false);
    expect(hasLocale(null)).toBe(false);
    expect(hasLocale(undefined)).toBe(false);
  });
});

describe("negotiateLocale", () => {
  test("falls back to English when there is no header", () => {
    expect(negotiateLocale(undefined)).toBe("en");
    expect(negotiateLocale(null)).toBe("en");
    expect(negotiateLocale("")).toBe("en");
  });

  test.each(["pt-PT", "pt-BR", "pt-AO", "pt-MZ", "pt", "PT-br"])(
    "any Portuguese variant (%s) gives pt",
    (tag) => {
      expect(negotiateLocale(tag)).toBe("pt");
    },
  );

  test.each(["en-GB", "en-US", "en", "EN-au"])("any English variant (%s) gives en", (tag) => {
    expect(negotiateLocale(tag)).toBe("en");
  });

  test("falls back to English when no language is supported", () => {
    expect(negotiateLocale("fr-FR,de;q=0.8,es;q=0.5")).toBe("en");
  });

  test("takes the first supported language in order of preference", () => {
    expect(negotiateLocale("fr-FR,pt-BR;q=0.9,en;q=0.8")).toBe("pt");
    expect(negotiateLocale("fr-FR,en;q=0.9,pt;q=0.8")).toBe("en");
  });

  test("respects the quality values, whatever the order", () => {
    expect(negotiateLocale("en;q=0.5,pt;q=0.9")).toBe("pt");
    expect(negotiateLocale("pt;q=0.2,en;q=0.7")).toBe("en");
  });

  test("keeps the written order when the quality values are equal", () => {
    expect(negotiateLocale("pt,en")).toBe("pt");
    expect(negotiateLocale("en,pt")).toBe("en");
  });

  test("ignores a language with quality 0 and the wildcard", () => {
    expect(negotiateLocale("pt;q=0,en;q=0.1")).toBe("en");
    expect(negotiateLocale("*,pt;q=0.1")).toBe("pt");
  });

  test("ignores malformed entries", () => {
    expect(negotiateLocale(";;;,,pt;q=abc,")).toBe("en");
    expect(negotiateLocale("pt;q=abc,en;q=0.3")).toBe("en");
  });
});

describe("chooseLocale", () => {
  test("a valid cookie wins over the header", () => {
    expect(chooseLocale("en", "pt-PT")).toBe("en");
    expect(chooseLocale("pt", "en-GB")).toBe("pt");
  });

  test("an invalid or missing cookie is ignored", () => {
    expect(chooseLocale("fr", "pt-PT")).toBe("pt");
    expect(chooseLocale("pt-PT", "en-GB")).toBe("en");
    expect(chooseLocale(undefined, "pt-PT")).toBe("pt");
    expect(chooseLocale(null, null)).toBe("en");
  });
});

describe("stripLocale", () => {
  test("removes the locale from a path", () => {
    expect(stripLocale("/pt/dashboard/contacts/list")).toEqual({
      locale: "pt",
      path: "/dashboard/contacts/list",
    });
    expect(stripLocale("/en/login")).toEqual({ locale: "en", path: "/login" });
  });

  test("a bare locale is the root path", () => {
    expect(stripLocale("/pt")).toEqual({ locale: "pt", path: "/" });
    expect(stripLocale("/en/")).toEqual({ locale: "en", path: "/" });
  });

  test("leaves a path with no locale alone", () => {
    expect(stripLocale("/login")).toEqual({ locale: null, path: "/login" });
    expect(stripLocale("/")).toEqual({ locale: null, path: "/" });
    expect(stripLocale("/fr/login")).toEqual({ locale: null, path: "/fr/login" });
    expect(stripLocale("/pt-PT/login")).toEqual({ locale: null, path: "/pt-PT/login" });
  });

  test("only the first segment is a locale", () => {
    expect(stripLocale("/dashboard/pt")).toEqual({ locale: null, path: "/dashboard/pt" });
  });
});

describe("localePath", () => {
  test("puts the locale in front of an internal path", () => {
    expect(localePath("pt", "/login")).toBe("/pt/login");
    expect(localePath("en", "/dashboard/contacts/list")).toBe("/en/dashboard/contacts/list");
  });

  test("the root path is the locale alone", () => {
    expect(localePath("pt", "/")).toBe("/pt");
  });

  test("keeps the query and the hash", () => {
    expect(localePath("en", "/dashboard/providers/list?action=add")).toBe(
      "/en/dashboard/providers/list?action=add",
    );
    expect(localePath("pt", "/register#form")).toBe("/pt/register#form");
    expect(localePath("pt", "/?a=1")).toBe("/pt?a=1");
  });

  test("replaces a locale that is already there", () => {
    expect(localePath("en", "/pt/dashboard?x=1")).toBe("/en/dashboard?x=1");
    expect(localePath("pt", "/pt/login")).toBe("/pt/login");
    expect(localePath("en", "/pt")).toBe("/en");
  });

  test("leaves anchors, absolute URLs and other schemes alone", () => {
    expect(localePath("pt", "#features")).toBe("#features");
    expect(localePath("pt", "https://example.org/x")).toBe("https://example.org/x");
    expect(localePath("pt", "//example.org/x")).toBe("//example.org/x");
    expect(localePath("pt", "mailto:a@b.org")).toBe("mailto:a@b.org");
  });

  test("is the inverse of stripLocale", () => {
    const path = "/dashboard/groups/42/messages";
    expect(stripLocale(localePath("pt", path)).path).toBe(path);
  });
});

describe("resolveLocaleRedirect", () => {
  test("does nothing when the path already has a locale", () => {
    expect(resolveLocaleRedirect("/pt/login", "", undefined, "en")).toBeNull();
    expect(resolveLocaleRedirect("/en", "?a=1", "pt", "pt")).toBeNull();
  });

  test("the root path opens the login page", () => {
    expect(resolveLocaleRedirect("/", "", undefined, "pt-PT")).toBe("/pt/login");
    expect(resolveLocaleRedirect("/", "", undefined, undefined)).toBe("/en/login");
  });

  test("puts the chosen locale in front of any other path and keeps the query", () => {
    expect(resolveLocaleRedirect("/dashboard", "?x=1&y=2", undefined, "pt-BR")).toBe(
      "/pt/dashboard?x=1&y=2",
    );
    expect(resolveLocaleRedirect("/register/operator", "?token=abc", undefined, "fr")).toBe(
      "/en/register/operator?token=abc",
    );
  });

  test("the cookie wins over the header", () => {
    expect(resolveLocaleRedirect("/login", "", "en", "pt-PT")).toBe("/en/login");
    expect(resolveLocaleRedirect("/", "", "pt", "en-GB")).toBe("/pt/login");
  });

  test("a first segment that is not a locale is a normal path", () => {
    expect(resolveLocaleRedirect("/fr/login", "", undefined, "pt")).toBe("/pt/fr/login");
  });
});
