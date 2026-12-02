import { screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { BarCard } from "@/components/dashboard/DashboardCards/BarCard";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";
import type { ChartItem } from "@/types/dashboard-cards";

const ITEMS: ChartItem[] = [
  { name: "Enviadas", value: 10, color: "#0f766e" },
  { name: "Recebidas", value: 20, color: "#dc2626" },
  { name: "Falhadas", value: 5, color: "#64748b" },
];

function renderBars(items: ChartItem[] = ITEMS) {
  return renderWithI18n(<BarCard title="Mensagens" items={items} xLegend="Estado" yLegend="Quantidade" />);
}

describe("BarCard", () => {
  test("shows the title, the legends and the name of every bar", () => {
    renderBars();
    expect(screen.getByRole("heading", { name: "Mensagens" })).not.toBeNull();
    expect(screen.getByText("Estado")).not.toBeNull();
    expect(screen.getByText("Quantidade")).not.toBeNull();
    for (const name of ["Enviadas", "Recebidas", "Falhadas"]) {
      expect(screen.getByText(name)).not.toBeNull();
    }
  });

  test("a bar has its own colour and a height that is its value over the top of the scale", () => {
    renderBars();
    // The largest value is 20 and the scale ends at 20, so that bar is the full height.
    const heights = Object.fromEntries(
      ITEMS.map((item) => {
        const bar = screen.getByTitle(`${item.name}: ${item.value}`);
        return [item.name, [bar.style.height, bar.style.backgroundColor]];
      }),
    );
    expect(heights["Recebidas"][0]).toBe("100%");
    expect(heights["Enviadas"][0]).toBe("50%");
    expect(heights["Falhadas"][0]).toBe("25%");
    expect(heights["Enviadas"][1]).toBe("rgb(15, 118, 110)");
    expect(heights["Recebidas"][1]).toBe("rgb(220, 38, 38)");
  });

  test("the scale ends at a round number above the largest value", () => {
    renderBars([{ name: "A", value: 47, color: "#000" }]);
    expect(screen.getByTitle("A: 47").style.height).toBe(`${(47 / 60) * 100}%`);
    // Guide values 0, 20, 40 and 60 are drawn.
    for (const tick of ["0", "20", "40", "60"]) {
      expect(screen.getAllByText(tick).length).toBeGreaterThan(0);
    }
  });

  test("the value is written above each bar", () => {
    renderBars();
    const bar = screen.getByTitle("Enviadas: 10");
    expect(bar.textContent).toBe("10");
  });

  test("shows at most 8 bars and ignores the rest", () => {
    const many = Array.from({ length: 12 }, (_, index) => ({
      name: `Item ${index + 1}`,
      value: index + 1,
      color: "#000",
    }));
    renderBars(many);
    expect(screen.getByText("Item 8")).not.toBeNull();
    expect(screen.queryByText("Item 9")).toBeNull();
  });

  test("a negative, missing or invalid value is a bar of height 0", () => {
    renderBars([
      { name: "Negativo", value: -3, color: "#000" },
      { name: "Invalido", value: Number.NaN, color: "#000" },
      { name: "Normal", value: 4, color: "#000" },
    ]);
    expect(screen.getByTitle("Negativo: 0").style.height).toBe("0%");
    expect(screen.getByTitle("Invalido: 0").style.height).toBe("0%");
    expect(screen.getByTitle("Normal: 4").style.height).toBe("100%");
  });

  test("when every value is 0 the bars have no height and the axis is still drawn", () => {
    renderBars([
      { name: "A", value: 0, color: "#000" },
      { name: "B", value: 0, color: "#000" },
    ]);
    expect(screen.getByTitle("A: 0").style.height).toBe("0%");
    expect(screen.getAllByText("1").length).toBeGreaterThan(0);
  });

  test("a long name wraps onto more lines instead of being cut, and the whole name is a tooltip", () => {
    const name = "Uma instituição com um nome extremamente comprido";
    renderBars([{ name, value: 3, color: "#000" }]);
    const label = screen.getByText(name, { selector: "p" });
    expect(label.className).toContain("break-words");
    expect(label.className).not.toContain("truncate");
    expect(label.getAttribute("title")).toBe(name);
  });

  test("has a text alternative that lists every name with its value", () => {
    renderBars();
    const chart = screen.getByRole("img");
    expect(chart.getAttribute("aria-label")).toBe("Mensagens: Enviadas 10; Recebidas 20; Falhadas 5");
  });

  test("shows 'Sem dados.' when there is nothing to draw", () => {
    renderBars([]);
    expect(screen.getByText("Sem dados.")).not.toBeNull();
    expect(screen.queryByRole("img")).toBeNull();
  });

  test("in English it shows 'No data.' and writes the text alternative with en-GB numbers", () => {
    const { unmount } = renderWithI18n(
      <BarCard title="Messages" items={[]} xLegend="State" yLegend="Amount" />,
      "en",
    );
    expect(screen.getByText("No data.")).not.toBeNull();
    expect(screen.queryByText("Sem dados.")).toBeNull();
    unmount();
    renderWithI18n(
      <BarCard
        title="Messages"
        items={[{ name: "Sent", value: 12345, color: "#000" }]}
        xLegend="State"
        yLegend="Amount"
      />,
      "en",
    );
    expect(screen.getByRole("img").getAttribute("aria-label")).toBe("Messages: Sent 12,345");
    expect(screen.getByTitle("Sent: 12,345")).not.toBeNull();
  });

  test("uses font tokens for its texts", () => {
    renderBars();
    expect(screen.getByText("Estado").className).toContain("text-caption");
  });
});
