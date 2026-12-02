import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";

// `next/font/google` only works inside the Next.js compiler, so the module is read as text.
const source = readFileSync("src/lib/fonts.ts", "utf-8");

/** The options object of one loader call, for example `Space_Grotesk({ ... })`. */
function options(loader: string): string {
  const match = new RegExp(`${loader}\\(\\{([\\s\\S]*?)\\}\\)`).exec(source);
  if (!match) throw new Error(`No call to ${loader} in lib/fonts.ts`);
  return match[1];
}

describe("lib/fonts.ts", () => {
  test("loads exactly the three typefaces of the design, plus the mono face that was already there", () => {
    const loaded = [...source.matchAll(/\b([A-Z][A-Za-z]*(?:_[A-Z][A-Za-z]*)*)\(\{/g)].map((m) => m[1]);
    expect(loaded.sort()).toEqual(["Geist_Mono", "Gentium_Plus", "Roboto_Slab", "Space_Grotesk"]);
  });

  test("titles: Space Grotesk 600", () => {
    const o = options("Space_Grotesk");
    expect(o).toContain('weight: "600"');
    expect(o).toContain('variable: "--font-space-grotesk"');
  });

  test("buttons: Roboto Slab 500", () => {
    const o = options("Roboto_Slab");
    expect(o).toContain('weight: "500"');
    expect(o).toContain('variable: "--font-roboto-slab"');
  });

  test("body: Gentium Plus 400, with 700 for emphasis", () => {
    const o = options("Gentium_Plus");
    expect(o).toContain('weight: ["400", "700"]');
    expect(o).toContain('variable: "--font-gentium-plus"');
  });

  test("the three typefaces cover the accents of Portuguese and show text while they load", () => {
    for (const loader of ["Space_Grotesk", "Roboto_Slab", "Gentium_Plus"]) {
      const o = options(loader);
      expect(o).toContain('subsets: ["latin", "latin-ext"]');
      expect(o).toContain('display: "swap"');
    }
  });

  test("exports one class string with the variable of every typeface", () => {
    expect(source).toContain("export const fontVariables = [titleFont, buttonFont, bodyFont, monoFont]");
  });
});
