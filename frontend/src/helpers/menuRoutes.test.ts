import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { describe, expect, test } from "vitest";
import { getMenuItemsForRole } from "@/helpers/menuItems";
import { getPublicMenuLinks } from "@/helpers/publicMenuLinks";
import { testDictionary } from "@/lib/i18n/renderWithI18n";

/**
 * No link of the interface leads to a page that does not exist. An entry that has no page yet is
 * a Coming soon item: shown, marked, and never a link. This test is the list of that promise.
 */

const SRC = join(process.cwd(), "src");
const PAGES = join(SRC, "app", "[lang]");

/** True when `app/[lang]` has a page for the path (a path without a locale, query or hash). */
function hasPage(path: string): boolean {
  const clean = path.split(/[?#]/)[0].replace(/\/$/, "");
  return existsSync(join(PAGES, ...clean.split("/").filter(Boolean), "page.tsx"));
}

interface Entry {
  where: string;
  path: string;
  comingSoon: boolean;
}

function menuEntries(): Entry[] {
  const entries: Entry[] = [];
  const dictionary = testDictionary("en");

  for (const role of ["admin", "operator", "admin_major"]) {
    for (const item of getMenuItemsForRole(role, dictionary)) {
      if (item.type === "simple") {
        entries.push({ where: `${role}: ${item.label}`, path: item.href, comingSoon: false });
      } else {
        for (const sub of item.subLinks) {
          entries.push({
            where: `${role}: ${item.label} > ${sub.label}`,
            path: sub.href,
            comingSoon: Boolean(sub.comingSoon),
          });
        }
      }
    }
  }

  for (const action of ["login", "register", null] as const) {
    for (const link of getPublicMenuLinks(dictionary, action)) {
      if (link.external) continue;
      // An anchor belongs to the home page, which exists.
      const path = link.href.startsWith("#") ? "/" : link.href;
      entries.push({ where: `public menu: ${link.label}`, path, comingSoon: Boolean(link.comingSoon) });
    }
  }
  return entries;
}

describe("the menus and the pages", () => {
  const entries = menuEntries();

  test("the test sees the entries of every menu", () => {
    expect(entries.length).toBeGreaterThan(25);
    expect(entries.some((entry) => entry.comingSoon)).toBe(true);
  });

  test("every entry that is not Coming soon has a page", () => {
    const missing = entries
      .filter((entry) => !entry.comingSoon && !hasPage(entry.path))
      .map((entry) => `${entry.where} -> ${entry.path}`);
    expect(missing).toEqual([]);
  });

  test("every Coming soon entry really has no page (otherwise remove the mark)", () => {
    const built = entries
      .filter((entry) => entry.comingSoon && hasPage(entry.path))
      .map((entry) => `${entry.where} -> ${entry.path}`);
    expect(built).toEqual([]);
  });

  test("the Coming soon list is the one that is promised", () => {
    const soon = [...new Set(entries.filter((entry) => entry.comingSoon).map((entry) => entry.path))].sort();
    expect(soon).toEqual([
      "/dashboard/billing/coupons",
      "/dashboard/billing/revenue",
      "/dashboard/institutions/search",
      "/tutorials",
    ]);
  });
});

describe("the links written in the code", () => {
  function sourceFiles(directory: string): string[] {
    return readdirSync(directory).flatMap((name) => {
      const path = join(directory, name);
      if (statSync(path).isDirectory()) return sourceFiles(path);
      return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
    });
  }

  test("every path given to localePath() with a fixed string has a page", () => {
    const missing: string[] = [];
    // `localePath("/path")` (the hook) and `localePath(locale, "/path")` or `localePath("pt", "/path")`.
    const pattern = /localePath\(\s*(?:(?:[A-Za-z_]\w*|"(?:pt|en)"),\s*)?"(\/[A-Za-z0-9\-/]*)"/g;

    for (const file of sourceFiles(SRC)) {
      const code = readFileSync(file, "utf-8");
      for (const match of code.matchAll(pattern)) {
        if (!hasPage(match[1])) missing.push(`${relative(SRC, file).split(sep).join("/")}: ${match[1]}`);
      }
    }
    expect(missing).toEqual([]);
  });
});
