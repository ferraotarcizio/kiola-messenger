import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";

const footer = readFileSync("src/components/dashboard/Footer.tsx", "utf-8").replace(/\r\n/g, "\n");
const css = readFileSync("src/app/globals.css", "utf-8");

/** The Tailwind colours that the footer may use, as hex. A colour that is not here fails the test. */
const TAILWIND_HEX: Record<string, string> = {
  white: "#ffffff",
  "neutral-400": "#a3a3a3",
  "blue-700": "#1d4ed8",
  "blue-800": "#1e40af",
  "green-50": "#f0fdf4",
  "green-500": "#22c55e",
  "green-800": "#166534",
  "yellow-50": "#fefce8",
  "yellow-700": "#a16207",
  "yellow-800": "#854d0e",
};

/** The colours of the project, read from `globals.css`, so a change of the token is tested too. */
function token(name: string): string {
  const value = new RegExp(`${name}:\\s*(#[0-9a-fA-F]{6});`).exec(css)?.[1];
  if (!value) throw new Error(`No ${name} in globals.css`);
  return value;
}

function hexOf(colour: string): string {
  if (colour === "secondary") return token("--color-secondary");
  if (colour === "neutral-500") return token("--color-neutral-500");
  const hex = TAILWIND_HEX[colour];
  if (!hex) throw new Error(`Footer uses ${colour}: add its hex value to TAILWIND_HEX in this test.`);
  return hex;
}

function luminance(hex: string): number {
  const channel = (start: number) => {
    const value = parseInt(hex.slice(start, start + 2), 16) / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
}

/** The WCAG 2.x contrast ratio between two colours. */
function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

/** Every pair of text and background colour in the footer: the badge states, and the rest on white. */
function pairs(): { name: string; text: string; background: string }[] {
  const statusFunction = /function getStatusClasses[\s\S]*?\n}\n/.exec(footer)?.[0] ?? "";
  const found: { name: string; text: string; background: string }[] = [];

  for (const match of statusFunction.matchAll(/return "([^"]+)";/g)) {
    const classes = match[1];
    const text = /(?:^|\s)text-([a-z]+-\d+)/.exec(classes)?.[1];
    const background = /(?:^|\s)bg-([a-z]+-\d+)/.exec(classes)?.[1] ?? "white";
    if (text) found.push({ name: `badge "${classes}"`, text, background });
  }

  const rest = footer.replace(statusFunction, "");
  for (const match of rest.matchAll(/(?<![\w:-])text-(secondary|[a-z]+-\d+)(?![\w-])/g)) {
    found.push({ name: `text-${match[1]}`, text: match[1], background: "white" });
  }
  return found;
}

describe("the footer contrast", () => {
  const all = pairs();

  test("the test sees the badge states and the text of the footer", () => {
    expect(all.filter((pair) => pair.name.startsWith("badge")).length).toBeGreaterThanOrEqual(3);
    expect(all.some((pair) => pair.text === "neutral-500")).toBe(true);
    expect(all.some((pair) => pair.text === "secondary")).toBe(true);
  });

  test.each(all.map((pair) => [pair.name, pair] as const))(
    "%s has a contrast ratio of at least 4.5:1",
    (_name, pair) => {
      expect(contrast(hexOf(pair.text), hexOf(pair.background))).toBeGreaterThanOrEqual(4.5);
    },
  );

  test("the secondary text colour gives at least 7:1 on white", () => {
    expect(contrast(token("--color-neutral-500"), "#ffffff")).toBeGreaterThanOrEqual(7);
  });

  test("the footer uses no fixed text size", () => {
    expect(footer).not.toMatch(/(?<![\w-])text-(xs|sm|base|lg|xl)(?![\w-])/);
  });

  test("the contrast function agrees with known values", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 0);
    expect(contrast("#ffffff", "#ffffff")).toBeCloseTo(1, 5);
    expect(contrast("#22c55e", "#f0fdf4")).toBeLessThan(4.5);
  });
});
