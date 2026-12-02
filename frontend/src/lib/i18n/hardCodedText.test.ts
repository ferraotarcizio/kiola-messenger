import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { describe, expect, test } from "vitest";

/**
 * Guards Requirement 5: no text is written in a component, page, helper or hook. Every text comes
 * from the dictionaries (`lib/i18n/dictionaries/*.json`). The scan is a heuristic, so each rule is
 * narrow and the allow-lists below are the only way out.
 */

const SRC = join(process.cwd(), "src");

/** Files that may contain text on purpose. Paths are relative to `src`, with `/` as separator. */
const SKIPPED_FILES = [
  // Not product text.
  /\.test\.tsx?$/,
  /\/renderWithI18n\.tsx$/,
  // The comments of the rules of the guard itself.
  /^lib\/i18n\/hardCodedText\.test\.ts$/,
  // Names of people for the login test panel: data, not product text.
  /^helpers\/testUsers\.ts$/,
];

/** Literal values that are not translated: brand names and similar. */
const ALLOWED_LITERALS = new Set(["Kiola Messenger", "Messenger", "Kiola"]);

function listSourceFiles(directory: string): string[] {
  const files: string[] = [];
  for (const name of readdirSync(directory)) {
    const path = join(directory, name);
    if (statSync(path).isDirectory()) {
      files.push(...listSourceFiles(path));
    } else if (/\.(ts|tsx)$/.test(name)) {
      files.push(path);
    }
  }
  return files;
}

function sourceFiles(): { path: string; code: string }[] {
  return listSourceFiles(SRC)
    .map((file) => ({ path: relative(SRC, file).split(sep).join("/"), file }))
    .filter(({ path }) => !SKIPPED_FILES.some((pattern) => pattern.test(path)))
    .map(({ path, file }) => ({ path, code: readFileSync(file, "utf-8") }));
}

/** Removes comments, so that a comment may name a label in any language. */
function withoutComments(code: string): string {
  return code
    .replace(/\/\*[\s\S]*?\*\//g, (match) => match.replace(/[^\n]/g, " "))
    .replace(/(^|[^:"'`\\])\/\/.*$/gm, "$1");
}

function lineOf(code: string, index: number): number {
  return code.slice(0, index).split("\n").length;
}

function report(found: string[]): string {
  return found.length === 0 ? "" : `\n${found.join("\n")}\n`;
}

describe("no text is written in the source", () => {
  const files = sourceFiles();

  test("the scan reads the product source", () => {
    expect(files.length).toBeGreaterThan(50);
    expect(
      files.some(
        (file) => file.path === "components/common/LanguageButton.tsx",
      ),
    ).toBe(true);
  });

  test("no accented Latin letter outside the dictionaries, the tests and the comments", () => {
    const found: string[] = [];
    for (const { path, code } of files) {
      const clean = withoutComments(code);
      for (const match of clean.matchAll(/[À-ÖØ-öø-ÿ]/g)) {
        found.push(
          `${path}:${lineOf(clean, match.index)}  ${clean.split("\n")[lineOf(clean, match.index) - 1].trim()}`,
        );
        break;
      }
    }
    expect(report(found)).toBe("");
  });

  test("no component attribute holds a literal text", () => {
    const attribute =
      /\b(label|hint|placeholder|aria-label|aria-description|title|alt|description|helperText|emptyText|loadingText|confirmLabel|cancelLabel)=("([^"{}]*)"|'([^'{}]*)')/g;
    const found: string[] = [];
    for (const { path, code } of files.filter((file) =>
      file.path.endsWith(".tsx"),
    )) {
      const clean = withoutComments(code);
      for (const match of clean.matchAll(attribute)) {
        const value = (match[3] ?? match[4] ?? "").trim();
        if (!/[A-Za-z]{2,}/.test(value) || ALLOWED_LITERALS.has(value))
          continue;
        found.push(`${path}:${lineOf(clean, match.index)}  ${match[0]}`);
      }
    }
    expect(report(found)).toBe("");
  });

  test("no JSX element holds a literal text", () => {
    // Text between a closing `>` and the next `<`, with no expression and no operator in it.
    // A `>` that closes an arrow (`=>`) is not the end of a tag.
    const text = /(?<!=)>([^<>{}=;()&|?`"'\n][^<>{}=;()&|?`]*)</g;
    const found: string[] = [];
    for (const { path, code } of files.filter((file) =>
      file.path.endsWith(".tsx"),
    )) {
      const clean = withoutComments(code);
      for (const match of clean.matchAll(text)) {
        const value = match[1].replace(/\s+/g, " ").trim();
        if (!/[A-Za-z]{2,}/.test(value) || ALLOWED_LITERALS.has(value))
          continue;
        found.push(`${path}:${lineOf(clean, match.index)}  ${value}`);
      }
    }
    expect(report(found)).toBe("");
  });

  test("no text is the fixed fallback of an error", () => {
    const found: string[] = [];
    for (const { path, code } of files) {
      const clean = withoutComments(code);
      for (const match of clean.matchAll(
        /"Unexpected error"|"Something went wrong[^"]*"/g,
      )) {
        found.push(`${path}:${lineOf(clean, match.index)}  ${match[0]}`);
      }
    }
    expect(report(found)).toBe("");
  });
});
