import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";

const css = readFileSync("src/app/globals.css", "utf-8");
const layout = readFileSync("src/app/[lang]/layout.tsx", "utf-8");

/** The value of a custom property in the `:root` block, for example `--text-body`. */
function rootToken(name: string): string | undefined {
  return new RegExp(`^\\s*${name}:\\s*([^;]+);`, "m").exec(css)?.[1].trim();
}

describe("the font size tokens", () => {
  // 25% larger than the first set (1.25, 1.0625, 1.0625, 2.75, 0.9375 rem).
  test.each([
    ["--text-title", "1.5625rem", "2.1875rem"],
    ["--text-body", "1.328rem", "1.875rem"],
    ["--text-button", "1.328rem", "1.875rem"],
    ["--text-metric", "3.4375rem", "3.75rem"],
    ["--text-caption", "1.172rem", "1.5625rem"],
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

  test("every line height is larger than its size", () => {
    for (const name of ["title", "body", "button", "metric", "caption"]) {
      expect(
        parseFloat(rootToken(`--text-${name}--line-height`)!),
      ).toBeGreaterThan(parseFloat(rootToken(`--text-${name}`)!));
    }
  });
});

describe("the typefaces and weights", () => {
  test("each job has a family token that reads the variable of its typeface, with a fallback", () => {
    expect(rootToken("--family-title")).toMatch(
      /^var\(--font-space-grotesk\),.*sans-serif$/,
    );
    expect(rootToken("--family-button")).toMatch(
      /^var\(--font-roboto-slab\),.*serif$/,
    );
    expect(rootToken("--family-body")).toMatch(
      /^var\(--font-gentium-plus\),.*serif$/,
    );
  });

  test("the weights are 600 for titles, 500 for buttons and 400 for the body", () => {
    expect(rootToken("--weight-title")).toBe("600");
    expect(rootToken("--weight-button")).toBe("500");
    expect(rootToken("--weight-body")).toBe("400");
  });

  test("the body text and Tailwind's sans family use the body job", () => {
    expect(css).toMatch(/body\s*\{[^}]*font-family:\s*var\(--family-body\)/);
    expect(css).toMatch(/body\s*\{[^}]*font-weight:\s*var\(--weight-body\)/);
    expect(css).toContain("--font-sans: var(--family-body);");
  });

  test("every heading takes the title family and weight from the base layer", () => {
    expect(css).toMatch(
      /@layer base\s*\{\s*h1,\s*h2,\s*h3,\s*h4\s*\{\s*font-family:\s*var\(--family-title\);\s*font-weight:\s*var\(--weight-title\);/,
    );
    expect(css).toContain("--font-display: var(--family-title);");
  });

  test("every button takes the button family and weight from the base layer", () => {
    expect(css).toMatch(
      /\bbutton\s*\{\s*font-family:\s*var\(--family-button\);\s*font-weight:\s*var\(--weight-button\);/,
    );
  });

  test("font-title and font-button set a family and its weight together", () => {
    expect(css).toMatch(
      /@utility font-title\s*\{\s*font-family:\s*var\(--family-title\);\s*font-weight:\s*var\(--weight-title\);/,
    );
    expect(css).toMatch(
      /@utility font-button\s*\{\s*font-family:\s*var\(--family-button\);\s*font-weight:\s*var\(--weight-button\);/,
    );
  });

  test("the old typefaces are not used any more", () => {
    expect(css).not.toContain("--font-inter");
    expect(css).not.toContain("--font-noto-serif-display");
    expect(css).not.toContain("--font-geist-sans");
  });
});

describe("the root layout", () => {
  test("gets the font variables from the central module and loads no font itself", () => {
    expect(layout).toContain('import { fontVariables } from "@/lib/fonts";');
    expect(layout).toContain("${fontVariables}");
    expect(layout).not.toContain("next/font");
  });
});
