import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { describe, expect, test } from "vitest";

/**
 * Guards the typography spec: typefaces, weights and sizes are defined in `lib/fonts.ts` and
 * `globals.css`, and a component only says what its text is. The scan is a heuristic, so each rule
 * is narrow.
 */

const SRC = join(process.cwd(), "src");

/** Where a typeface may be named: the module that loads them. Paths are relative to `src`. */
const SKIPPED_FILES = [/\.test\.tsx?$/, /^lib\/fonts\.ts$/];

function listSourceFiles(directory: string): string[] {
  const files: string[] = [];
  for (const name of readdirSync(directory)) {
    const path = join(directory, name);
    if (statSync(path).isDirectory()) files.push(...listSourceFiles(path));
    else if (/\.(ts|tsx)$/.test(name)) files.push(path);
  }
  return files;
}

function sourceFiles(): { path: string; code: string }[] {
  return listSourceFiles(SRC)
    .map((file) => ({ path: relative(SRC, file).split(sep).join("/"), file }))
    .filter(({ path }) => !SKIPPED_FILES.some((pattern) => pattern.test(path)))
    .map(({ path, file }) => ({ path, code: readFileSync(file, "utf-8").replace(/\r\n/g, "\n") }));
}

function lineOf(code: string, index: number): number {
  return code.slice(0, index).split("\n").length;
}

function find(files: { path: string; code: string }[], pattern: RegExp): string[] {
  const found: string[] = [];
  for (const { path, code } of files) {
    for (const match of code.matchAll(pattern)) {
      found.push(`${path}:${lineOf(code, match.index)}  ${match[0].trim().slice(0, 100)}`);
    }
  }
  return found;
}

const report = (found: string[]) => (found.length === 0 ? "" : `\n${found.join("\n")}\n`);

describe("typography rules", () => {
  const files = sourceFiles();

  test("the scan reads the product source", () => {
    expect(files.length).toBeGreaterThan(50);
    expect(files.some((file) => file.path === "components/common/Button.tsx")).toBe(true);
    expect(files.some((file) => file.path === "lib/fonts.ts")).toBe(false);
  });

  test("no component names a typeface", () => {
    const found = find(
      files,
      /(?<![\w-])font-(?:sans|serif|mono|display)(?![\w-])|font-?[Ff]amily|\b(?:Gentium|Roboto|Space Grotesk|Noto Serif|Geist|Inter|Arial|Helvetica|Georgia)\b/g,
    );
    expect(report(found)).toBe("");
  });

  test("no component uses a fixed text size: sizes come from the tokens", () => {
    const found = find(files, /(?<![\w-])text-(?:xs|sm|base|lg|xl|[2-9]xl)(?![\w-])/g);
    expect(report(found)).toBe("");
  });

  test("no component uses a weight that the body typeface does not have", () => {
    const found = find(
      files,
      /(?<![\w-])font-(?:thin|extralight|light|medium|semibold|extrabold|black)(?![\w-])/g,
    );
    expect(report(found)).toBe("");
  });

  test("no title or button text sets its own weight, because the weight comes from the tokens", () => {
    // An opening <h1> to <h4> or <button> tag, with the braces of its props kept inside.
    const tag = /<(?:h[1-4]|button)\b(?:[^<>{}]|\{[^{}]*\})*>/g;
    const found = find(files, tag).filter((line) => /(?<![\w-])font-(?:bold|normal)(?![\w-])/.test(line));
    expect(report(found)).toBe("");
  });

  test("a class list does not mix a token utility with a weight of its own", () => {
    const found = find(
      files,
      /["'`][^"'`\n]*(?<![\w-])font-(?:title|button)(?![\w-])[^"'`\n]*(?<![\w-])font-(?:bold|normal)(?![\w-])[^"'`\n]*["'`]|["'`][^"'`\n]*(?<![\w-])font-(?:bold|normal)(?![\w-])[^"'`\n]*(?<![\w-])font-(?:title|button)(?![\w-])[^"'`\n]*["'`]/g,
    );
    expect(report(found)).toBe("");
  });
});
