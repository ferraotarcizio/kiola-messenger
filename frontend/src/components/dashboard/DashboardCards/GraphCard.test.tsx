import { screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { GraphCard } from "@/components/dashboard/DashboardCards/GraphCard";
import { renderWithI18n, testDictionary } from "@/lib/i18n/renderWithI18n";
import type { GraphSeries } from "@/types/dashboard-cards";

/**
 * jsdom has no layout and no ResizeObserver. This one reports the width that a test chooses as
 * soon as an element is observed, or never when the width is `null` (an element not yet measured).
 */
let reportedWidth: number | null = 600;

class FakeResizeObserver {
  constructor(private readonly callback: ResizeObserverCallback) {}
  observe(target: Element) {
    if (reportedWidth === null) return;
    this.callback(
      [{ target, contentRect: { width: reportedWidth } } as unknown as ResizeObserverEntry],
      this as unknown as ResizeObserver,
    );
  }
  unobserve() {}
  disconnect() {}
}

beforeEach(() => {
  reportedWidth = 600;
  vi.stubGlobal("ResizeObserver", FakeResizeObserver);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const MONTHS = { pt: testDictionary("pt").common.months, en: testDictionary("en").common.months };

const SENT: GraphSeries = {
  legend: "Enviadas",
  color: "#0f766e",
  values: [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120],
};
const RECEIVED: GraphSeries = { legend: "Recebidas", color: "#dc2626", values: [5, 15, 25] };

function renderGraph(series: GraphSeries[] = [SENT, RECEIVED]) {
  return renderWithI18n(
    <GraphCard title="Mensagens por mês" series={series} xLegend="Mês" yLegend="Mensagens" />,
  );
}

function monthLabels(container: HTMLElement, months: readonly string[] = MONTHS.pt): string[] {
  return Array.from(container.querySelectorAll("svg text"))
    .map((node) => node.textContent ?? "")
    .filter((text) => months.includes(text));
}

describe("GraphCard", () => {
  test("shows the title, both legends and a legend entry for every series", () => {
    renderGraph();
    expect(screen.getByRole("heading", { name: "Mensagens por mês" })).not.toBeNull();
    expect(screen.getByText("Mês")).not.toBeNull();
    expect(screen.getByText("Mensagens")).not.toBeNull();
    expect(screen.getByText("Enviadas")).not.toBeNull();
    expect(screen.getByText("Recebidas")).not.toBeNull();
  });

  test("names the twelve months, January to December, in Portuguese", () => {
    const { container } = renderGraph();
    expect(monthLabels(container)).toEqual([...MONTHS.pt]);
  });

  test("names the twelve months in English in the English interface", () => {
    const { container } = renderWithI18n(
      <GraphCard title="Messages per month" series={[SENT]} xLegend="Months" yLegend="Messages" />,
      "en",
    );
    expect(monthLabels(container, MONTHS.en)).toEqual([
      "Jan",
      "Feb",
      "Mar",
      "Apr",
      "May",
      "Jun",
      "Jul",
      "Aug",
      "Sep",
      "Oct",
      "Nov",
      "Dec",
    ]);
  });

  test("in English the tooltips, the text alternative and the empty text are in English", () => {
    const series = [{ legend: "Sent", color: "#000", values: [1234, null, 3] }];
    const { container, rerender } = renderWithI18n(
      <GraphCard title="Messages per month" series={series} xLegend="Months" yLegend="Messages" />,
      "en",
    );
    const tooltips = Array.from(container.querySelectorAll("svg circle title")).map(
      (title) => title.textContent,
    );
    expect(tooltips).toEqual(["Sent - Jan: 1,234", "Sent - Mar: 3"]);
    expect(screen.getByRole("img").getAttribute("aria-label")).toBe(
      "Messages per month: Sent (Jan 1,234, Mar 3)",
    );
    rerender(
      <GraphCard title="Messages per month" series={[]} xLegend="Months" yLegend="Messages" />,
    );
    expect(screen.getByText("No data.")).not.toBeNull();
  });

  test("on a narrow card it names every second month and keeps every point", () => {
    reportedWidth = 300;
    const { container } = renderGraph([SENT]);
    expect(monthLabels(container)).toEqual(["Jan", "Mar", "Mai", "Jul", "Set", "Nov"]);
    expect(container.querySelectorAll("svg circle")).toHaveLength(12);
  });

  test("draws a line of its colour and a point on each month that has a value", () => {
    const { container } = renderGraph();
    const paths = Array.from(container.querySelectorAll("svg path"));
    expect(paths.map((path) => path.getAttribute("stroke"))).toEqual(["#0f766e", "#dc2626"]);
    // 12 points for the first series and 3 for the second.
    expect(container.querySelectorAll("svg circle")).toHaveLength(15);
  });

  test("a month without a value leaves a gap in the line and has no point", () => {
    const { container } = renderGraph([
      { legend: "Com falhas", color: "#000", values: [1, 2, null, undefined, 5, 6] },
    ]);
    const paths = Array.from(container.querySelectorAll("svg path"));
    // Two runs: Jan-Fev and Mai-Jun.
    expect(paths).toHaveLength(2);
    expect((paths[0].getAttribute("d")!.match(/M/g) ?? []).length).toBe(1);
    expect((paths[0].getAttribute("d")!.match(/L/g) ?? []).length).toBe(1);
    expect(container.querySelectorAll("svg circle")).toHaveLength(4);
  });

  test("a value is placed at the height of its share of the scale", () => {
    const { container } = renderGraph([{ legend: "S", color: "#000", values: [0, 50, 100] }]);
    const ys = Array.from(container.querySelectorAll("svg circle")).map((point) =>
      parseFloat(point.getAttribute("cy")!),
    );
    const [zero, half, top] = ys;
    // The scale of 100 ends at 100: the top value is the highest point and 0 the lowest.
    expect(top).toBeLessThan(half);
    expect(half).toBeLessThan(zero);
    expect(zero - half).toBeCloseTo(half - top, 6);
  });

  test("a point has a tooltip with the series, the month and the value", () => {
    const { container } = renderGraph();
    const tooltips = Array.from(container.querySelectorAll("svg circle title")).map(
      (title) => title.textContent,
    );
    expect(tooltips).toContain("Enviadas - Jan: 10");
    expect(tooltips).toContain("Recebidas - Mar: 25");
  });

  test("the months after the twelfth are ignored", () => {
    const { container } = renderGraph([{ legend: "S", color: "#000", values: new Array(20).fill(1) }]);
    expect(container.querySelectorAll("svg circle")).toHaveLength(12);
  });

  test("shows at most 8 series and ignores the rest", () => {
    const many = Array.from({ length: 12 }, (_, index) => ({
      legend: `Série ${index + 1}`,
      color: "#000",
      values: [index + 1],
    }));
    renderGraph(many);
    expect(screen.getByText("Série 8")).not.toBeNull();
    expect(screen.queryByText("Série 9")).toBeNull();
  });

  test("a negative value counts as 0", () => {
    const { container } = renderGraph([{ legend: "S", color: "#000", values: [-5, 10] }]);
    const tooltips = Array.from(container.querySelectorAll("svg circle title")).map(
      (title) => title.textContent,
    );
    expect(tooltips).toEqual(["S - Jan: 0", "S - Fev: 10"]);
  });

  test("has a text alternative that lists every series with its months", () => {
    renderGraph([{ legend: "S", color: "#000", values: [1, null, 3] }]);
    expect(screen.getByRole("img").getAttribute("aria-label")).toBe(
      "Mensagens por mês: S (Jan 1, Mar 3)",
    );
  });

  test("draws nothing until the width is known", () => {
    reportedWidth = null;
    const { container } = renderGraph();
    expect(container.querySelector("svg:not([data-glow-border])")).toBeNull();
    expect(screen.getByText("Enviadas")).not.toBeNull();
  });

  test("shows 'Sem dados.' with no series, or when no month has a value", () => {
    const { rerender } = renderGraph([]);
    expect(screen.getByText("Sem dados.")).not.toBeNull();
    rerender(
      <GraphCard
        title="Mensagens por mês"
        series={[{ legend: "Vazia", color: "#000", values: [null, undefined] }]}
        xLegend="Mês"
        yLegend="Mensagens"
      />,
    );
    expect(screen.getByText("Sem dados.")).not.toBeNull();
    expect(screen.queryByRole("img")).toBeNull();
  });

  test("measures again when the data arrives after an empty first render", () => {
    const { container, rerender } = renderGraph([]);
    expect(container.querySelector("svg:not([data-glow-border])")).toBeNull();
    rerender(
      <GraphCard title="Mensagens por mês" series={[SENT]} xLegend="Mês" yLegend="Mensagens" />,
    );
    expect(container.querySelector("svg:not([data-glow-border])")).not.toBeNull();
    expect(container.querySelectorAll("svg circle")).toHaveLength(12);
  });

  test("the height follows the width between 200 and 320 pixels", () => {
    reportedWidth = 200;
    const small = renderGraph([SENT]);
    expect(small.container.querySelector("svg:not([data-glow-border])")?.getAttribute("height")).toBe("200");
    small.unmount();
    reportedWidth = 900;
    const large = renderGraph([SENT]);
    expect(large.container.querySelector("svg:not([data-glow-border])")?.getAttribute("height")).toBe("320");
  });
});
