import { describe, expect, test } from "vitest";
import {
  formatDate,
  formatDateTime,
  formatNumber,
  formatTime,
  interpolate,
  pluralise,
} from "./format";

/** Intl uses non-breaking spaces as group separators; tests compare with plain spaces. */
const plain = (value: string) => value.replace(/\s/g, " ");

describe("interpolate", () => {
  test("replaces named placeholders", () => {
    expect(interpolate("Hello {name}, you have {count} messages", { name: "Ana", count: 3 })).toBe(
      "Hello Ana, you have 3 messages",
    );
  });

  test("replaces every occurrence of a placeholder", () => {
    expect(interpolate("{a} and {a}", { a: "x" })).toBe("x and x");
  });

  test("leaves a placeholder with no value as written", () => {
    expect(interpolate("Hello {name}", {})).toBe("Hello {name}");
  });

  test("returns the template when there are no values", () => {
    expect(interpolate("Hello {name}")).toBe("Hello {name}");
  });

  test("keeps 0 as a value", () => {
    expect(interpolate("{n} items", { n: 0 })).toBe("0 items");
  });
});

describe("pluralise", () => {
  const entry = { one: "{count} contact", other: "{count} contacts" };
  const entryPt = { one: "{count} contacto", other: "{count} contactos" };

  test("picks the singular and the plural in English", () => {
    expect(pluralise("en-GB", entry, 1)).toBe("1 contact");
    expect(pluralise("en-GB", entry, 0)).toBe("0 contacts");
    expect(pluralise("en-GB", entry, 2)).toBe("2 contacts");
  });

  test("picks the singular and the plural in Portuguese", () => {
    expect(pluralise("pt-PT", entryPt, 1)).toBe("1 contacto");
    expect(pluralise("pt-PT", entryPt, 5)).toBe("5 contactos");
  });

  test("falls back to `other` when a form is missing", () => {
    expect(pluralise("en-GB", { other: "{count} things" }, 1)).toBe("1 things");
  });

  test("formats {count} for the locale", () => {
    expect(plain(pluralise("en-GB", entry, 1234567))).toBe("1,234,567 contacts");
    expect(plain(pluralise("pt-PT", entryPt, 1234567))).toBe("1 234 567 contactos");
  });

  test("passes extra values through", () => {
    expect(pluralise("en-GB", { one: "{count} in {place}", other: "{count} in {place}" }, 2, { place: "Luanda" })).toBe(
      "2 in Luanda",
    );
  });
});

describe("formatNumber", () => {
  test("uses the separators of each language", () => {
    expect(plain(formatNumber("pt-PT", 1234567))).toBe("1 234 567");
    expect(formatNumber("en-GB", 1234567)).toBe("1,234,567");
  });

  test("keeps small numbers as they are", () => {
    expect(formatNumber("pt-PT", 42)).toBe("42");
    expect(formatNumber("en-GB", 0)).toBe("0");
  });
});

describe("date and time", () => {
  // A local date: no assumption about the time zone of the machine that runs the test.
  const value = new Date(2026, 2, 5, 14, 30);

  test("formatDate follows the language", () => {
    expect(formatDate("pt-PT", value, { month: "long" })).toBe("março");
    expect(formatDate("en-GB", value, { month: "long" })).toBe("March");
  });

  test("formatDate with no options writes day, month and year", () => {
    expect(formatDate("en-GB", value)).toBe("05/03/2026");
    expect(formatDate("pt-PT", value)).toBe("05/03/2026");
  });

  test("formatTime writes hours and minutes", () => {
    expect(formatTime("pt-PT", value)).toBe("14:30");
    expect(formatTime("en-GB", value)).toBe("14:30");
  });

  test("formatDateTime writes both parts", () => {
    const text = formatDateTime("en-GB", value);
    expect(text).toContain("14:30");
    expect(text).toContain("2026");
  });

  test("accepts an ISO string and a timestamp", () => {
    expect(formatDate("en-GB", value.toISOString(), { month: "long" })).toBe("March");
    expect(formatDate("en-GB", value.getTime(), { month: "long" })).toBe("March");
  });
});
