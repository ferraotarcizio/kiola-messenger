import { screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { CircularCard } from "@/components/dashboard/DashboardCards/CircularCard";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";
import type { ChartItem } from "@/types/dashboard-cards";

const CIRCUMFERENCE = 2 * Math.PI * 40;

const ITEMS: ChartItem[] = [
  { name: "Respondidas", value: 50, color: "#0f766e" },
  { name: "Escaladas", value: 25, color: "#dc2626" },
  { name: "Silêncio", value: 25, color: "#64748b" },
];

function renderRing(items: ChartItem[] = ITEMS, totalNumber = 100) {
  return renderWithI18n(<CircularCard title="Respostas da IA" totalNumber={totalNumber} items={items} />);
}

function circles(container: HTMLElement): SVGCircleElement[] {
  return Array.from(container.querySelectorAll("svg circle"));
}

describe("CircularCard", () => {
  test("shows the title, the total in the centre, and a legend with name, value and percentage", () => {
    renderRing();
    expect(screen.getByRole("heading", { name: "Respostas da IA" })).not.toBeNull();
    expect(screen.getByText("100", { selector: "span" })).not.toBeNull();
    expect(screen.getByText("Total")).not.toBeNull();
    const rows = screen.getAllByRole("listitem").map((row) => row.textContent);
    expect(rows).toEqual(["Respondidas5050%", "Escaladas2525%", "Silêncio2525%"]);
  });

  test("draws one slice per item, each with its colour", () => {
    const { container } = renderRing();
    const slices = circles(container);
    expect(slices.map((slice) => slice.getAttribute("stroke"))).toEqual([
      "#0f766e",
      "#dc2626",
      "#64748b",
    ]);
  });

  test("each slice is value / sum of the ring, and starts where the previous one ended", () => {
    const { container } = renderRing();
    const [first, second, third] = circles(container).map((slice) => ({
      length: parseFloat(slice.getAttribute("stroke-dasharray")!.split(" ")[0]),
      offset: parseFloat(slice.getAttribute("stroke-dashoffset")!),
    }));
    expect(first.length).toBeCloseTo(0.5 * CIRCUMFERENCE, 6);
    expect(second.length).toBeCloseTo(0.25 * CIRCUMFERENCE, 6);
    expect(third.length).toBeCloseTo(0.25 * CIRCUMFERENCE, 6);
    expect(Math.abs(first.offset)).toBeCloseTo(0, 6);
    expect(-second.offset).toBeCloseTo(0.5 * CIRCUMFERENCE, 6);
    expect(-third.offset).toBeCloseTo(0.75 * CIRCUMFERENCE, 6);
  });

  test("the first slice starts at the top and goes clockwise", () => {
    const { container } = renderRing();
    // A circle starts at 3 o'clock, so the whole drawing is turned a quarter back.
    expect(container.querySelector("svg:not([data-glow-border])")?.getAttribute("class")).toContain("-rotate-90");
  });

  test("the slices follow the sum of the values, and the centre shows the total as received", () => {
    const { container } = renderRing(
      [
        { name: "A", value: 30, color: "#000" },
        { name: "B", value: 10, color: "#111" },
      ],
      1000,
    );
    expect(screen.getByText("1000", { selector: "span" })).not.toBeNull();
    const [first] = circles(container);
    expect(parseFloat(first.getAttribute("stroke-dasharray")!)).toBeCloseTo(0.75 * CIRCUMFERENCE, 6);
    expect(screen.getAllByRole("listitem").map((row) => row.textContent)).toEqual(["A3075%", "B1025%"]);
  });

  test("the percentages add up to 100", () => {
    renderRing(
      [
        { name: "A", value: 1, color: "#000" },
        { name: "B", value: 1, color: "#111" },
        { name: "C", value: 1, color: "#222" },
      ],
      3,
    );
    // The percentage is the last text of each row of the legend (after the name and the value).
    const shares = screen
      .getAllByRole("listitem")
      .map((row) => parseInt(row.lastElementChild!.lastElementChild!.textContent!, 10));
    expect(shares).toEqual([34, 33, 33]);
    expect(shares.reduce((sum, share) => sum + share, 0)).toBe(100);
  });

  test("shows at most 8 items and ignores the rest", () => {
    const many = Array.from({ length: 12 }, (_, index) => ({
      name: `Item ${index + 1}`,
      value: 1,
      color: "#000",
    }));
    const { container } = renderRing(many, 12);
    expect(circles(container)).toHaveLength(8);
    expect(screen.getAllByRole("listitem")).toHaveLength(8);
    expect(screen.queryByText("Item 9")).toBeNull();
  });

  test("when the sum is 0 the ring is neutral and the legend lists the items with 0%", () => {
    const { container } = renderRing(
      [
        { name: "A", value: 0, color: "#dc2626" },
        { name: "B", value: 0, color: "#16a34a" },
      ],
      0,
    );
    const slices = circles(container);
    expect(slices).toHaveLength(1);
    expect(slices[0].getAttribute("class")).toContain("stroke-neutral-100");
    expect(screen.getAllByRole("listitem").map((row) => row.textContent)).toEqual(["A00%", "B00%"]);
  });

  test("a negative or invalid value counts as 0 and takes no part of the ring", () => {
    const { container } = renderRing([
      { name: "A", value: -4, color: "#000" },
      { name: "B", value: Number.NaN, color: "#111" },
      { name: "C", value: 8, color: "#222" },
    ]);
    const slices = circles(container);
    expect(slices).toHaveLength(1);
    expect(slices[0].getAttribute("stroke")).toBe("#222");
  });

  test("has a text alternative with every name, its value and the total", () => {
    renderRing();
    expect(screen.getByRole("img").getAttribute("aria-label")).toBe(
      "Respostas da IA: Respondidas 50; Escaladas 25; Silêncio 25. Total 100",
    );
  });

  test("shows 'Sem dados.' when there is nothing to draw", () => {
    renderRing([], 0);
    expect(screen.getByText("Sem dados.")).not.toBeNull();
    expect(screen.queryByRole("img")).toBeNull();
  });

  test("in English it says 'Total', 'No data.' and groups the thousands with a comma", () => {
    const { unmount } = renderWithI18n(
      <CircularCard title="AI answers" totalNumber={0} items={[]} />,
      "en",
    );
    expect(screen.getByText("No data.")).not.toBeNull();
    unmount();
    renderWithI18n(
      <CircularCard
        title="AI answers"
        totalNumber={12345}
        items={[{ name: "Answered", value: 12345, color: "#0f766e" }]}
      />,
      "en",
    );
    expect(screen.getByText("Total")).not.toBeNull();
    // Once in the centre and once in the legend.
    expect(screen.getAllByText("12,345", { selector: "span" })).toHaveLength(2);
    expect(screen.getByRole("img").getAttribute("aria-label")).toBe(
      "AI answers: Answered 12,345. Total 12,345",
    );
  });

  test("the total uses the metric font token and may wrap when it is long", () => {
    renderRing(ITEMS, 123456789);
    const total = screen.getByText((content) => content.replace(/\s/g, "") === "123456789");
    expect(total.className).toContain("text-metric");
    expect(total.className).toContain("break-words");
  });
});
