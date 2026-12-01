import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";

const css = readFileSync("src/app/globals.css", "utf-8");
const layout = readFileSync("src/app/layout.tsx", "utf-8");

/** The value of a custom property in the `:root` block, for example `--text-body`. */
function rootToken(name: string): string | undefined {
  return new RegExp(`^\\s*${name}:\\s*([^;]+);`, "m").exec(css)?.[1].trim();
}

describe("the font size tokens", () => {
  test.each([
    ["--text-title", "1.25rem", "1.75rem"],
    ["--text-body", "1.0625rem", "1.5rem"],
    ["--text-button", "1.0625rem", "1.5rem"],
    ["--text-metric", "2.75rem", "3rem"],
    ["--text-caption", "0.9375rem", "1.25rem"],
  ])("%s is %s with a line height of %s", (name, size, lineHeight) => {
    expect(rootToken(name)).toBe(size);
    expect(rootToken(`${name}--line-height`)).toBe(lineHeight);
  });

  test("every token is exposed to Tailwind", () => {
    for (const name of ["title", "body", "button", "metric", "caption"]) {
      expect(css).toContain(`--text-${name}: var(--text-${name});`);
      expect(css).toContain(
        `--text-${name}--line-height: var(--text-${name}--line-height);`,
      );
    }
  });

  test("the sizes keep their order, so a title is never smaller than the text under it", () => {
    const rem = (name: string) => parseFloat(rootToken(name)!);
    expect(rem("--text-caption")).toBeLessThan(rem("--text-body"));
    expect(rem("--text-body")).toBeLessThan(rem("--text-title"));
    expect(rem("--text-title")).toBeLessThan(rem("--text-metric"));
  });
});

describe("the typefaces", () => {
  test("the body text is Inter, and Tailwind's sans family is Inter too", () => {
    expect(css).toMatch(/body\s*\{[^}]*font-family:\s*var\(--font-inter\)/);
    expect(css).toContain("--font-sans: var(--font-inter);");
  });

  test("every heading is the display serif, with a serif to fall back to", () => {
    expect(css).toMatch(
      /@layer base\s*\{\s*h1,\s*h2,\s*h3,\s*h4\s*\{\s*font-family:\s*var\(--font-noto-serif-display\),[^;]*serif;/,
    );
    expect(css).toContain("--font-display: var(--font-noto-serif-display);");
  });

  test("the layout loads both fonts as next/font variables with the names that the CSS uses", () => {
    expect(layout).toMatch(
      /import \{[^}]*\bInter\b[^}]*\bNoto_Serif_Display\b[^}]*\} from "next\/font\/google"/,
    );
    expect(layout).toContain('variable: "--font-inter"');
    expect(layout).toContain('variable: "--font-noto-serif-display"');
    expect(layout).toContain("${inter.variable}");
    expect(layout).toContain("${notoSerifDisplay.variable}");
  });

  test("the accents of Portuguese are covered and the text shows while the font loads", () => {
    expect(layout.match(/subsets: \["latin", "latin-ext"\]/g)).toHaveLength(2);
    expect(layout.match(/display: "swap"/g)).toHaveLength(2);
  });

  test("Geist, the old family, is not used for text any more", () => {
    expect(css).not.toContain("--font-geist-sans");
    expect(layout).not.toMatch(/\bGeist\b(?!_Mono)/);
  });
});
