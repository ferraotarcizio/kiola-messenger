import { describe, expect, test } from "vitest";
import en from "./dictionaries/en.json";
import pt from "./dictionaries/pt.json";

/** Every leaf of a dictionary as `path -> value`. Arrays use the index in the path. */
function leaves(value: unknown, path = ""): Map<string, string> {
  const result = new Map<string, string>();
  if (typeof value === "string") {
    result.set(path, value);
  } else if (Array.isArray(value)) {
    value.forEach((item, index) => {
      for (const [key, text] of leaves(item, `${path}[${index}]`))
        result.set(key, text);
    });
  } else if (value && typeof value === "object") {
    for (const [name, item] of Object.entries(value)) {
      for (const [key, text] of leaves(item, path ? `${path}.${name}` : name))
        result.set(key, text);
    }
  } else {
    throw new Error(
      `Unexpected value at ${path || "the root"}: ${String(value)}`,
    );
  }
  return result;
}

const english = leaves(en);
const portuguese = leaves(pt);

function placeholders(text: string): string[] {
  return [...text.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort();
}

describe("the dictionaries", () => {
  test("have the same keys in both languages", () => {
    const onlyEnglish = [...english.keys()].filter(
      (key) => !portuguese.has(key),
    );
    const onlyPortuguese = [...portuguese.keys()].filter(
      (key) => !english.has(key),
    );
    expect({ onlyEnglish, onlyPortuguese }).toEqual({
      onlyEnglish: [],
      onlyPortuguese: [],
    });
  });

  test("use the same placeholders for the same key", () => {
    const different: string[] = [];
    for (const [key, text] of english) {
      const other = portuguese.get(key);
      if (other === undefined) continue;
      if (placeholders(text).join(",") !== placeholders(other).join(",")) {
        different.push(
          `${key}: ${placeholders(text)} / ${placeholders(other)}`,
        );
      }
    }
    expect(different).toEqual([]);
  });

  test("have no empty text", () => {
    const empty = [...english, ...portuguese]
      .filter(([, text]) => text.trim() === "")
      .map(([key]) => key);
    expect(empty).toEqual([]);
  });

  test("have the twelve months, short and different from each other", () => {
    for (const dictionary of [en, pt]) {
      expect(dictionary.common.months).toHaveLength(12);
      expect(new Set(dictionary.common.months).size).toBe(12);
    }
  });

  test("write each language name in its own language in both files", () => {
    expect(en.language.pt).toBe("Português");
    expect(en.language.en).toBe("English");
    expect(pt.language.pt).toBe(en.language.pt);
    expect(pt.language.en).toBe(en.language.en);
  });

  test("give every plural entry an `other` form in both languages", () => {
    const lacking: string[] = [];
    for (const [name, dictionary] of [
      ["en", english],
      ["pt", portuguese],
    ] as const) {
      for (const key of dictionary.keys()) {
        const match = /^(.*)\.(one|many|few|two|zero)$/.exec(key);
        if (match && !dictionary.has(`${match[1]}.other`))
          lacking.push(`${name}: ${match[1]}`);
      }
    }
    expect(lacking).toEqual([]);
  });
});

describe("the wording", () => {
  // Requirement 8.1 and 8.2: pt-PT, with the spelling that the project already uses.
  const FORBIDDEN_PORTUGUESE = [
    /\bsenha\b/i,
    /\bregistrar\b/i,
    /\busu[aá]rio/i,
    /\barquivo/i,
    /\bcadastro/i,
    /\bativ[oa]s?\b/i,
    /\binativ[oa]s?\b/i,
    /\bdesativ/i,
    /\bselecionar\b/i,
    /\btela\b/i,
  ];

  test("the Portuguese is pt-PT with the spelling of the project", () => {
    const found: string[] = [];
    for (const [key, text] of portuguese) {
      for (const pattern of FORBIDDEN_PORTUGUESE) {
        if (pattern.test(text)) found.push(`${key}: ${text}`);
      }
    }
    expect(found).toEqual([]);
  });

  // Requirement 8.3: British English.
  const FORBIDDEN_ENGLISH = [
    /organization/i,
    /authoriz/i,
    /\bcolor\b/i,
    /\bcanceled\b/i,
    /\bbehavior\b/i,
    /\blicense\b/i,
    /\bcenter\b/i,
  ];

  test("the English is British", () => {
    const found: string[] = [];
    for (const [key, text] of english) {
      for (const pattern of FORBIDDEN_ENGLISH) {
        if (pattern.test(text)) found.push(`${key}: ${text}`);
      }
    }
    expect(found).toEqual([]);
  });
});
