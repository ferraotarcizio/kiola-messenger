import { screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { NumberCard } from "@/components/dashboard/DashboardCards/NumberCard";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";

/** The text of an element with every kind of space turned into a plain one. */
function textOf(element: HTMLElement): string {
  return (element.textContent ?? "").replace(/\s/g, " ");
}

describe("NumberCard", () => {
  test("shows the title above and the number below", () => {
    const { container } = renderWithI18n(<NumberCard title="Mensagens enviadas" value={42} />);
    const title = screen.getByRole("heading", { name: "Mensagens enviadas" });
    const number = screen.getByText("42");
    expect(
      title.compareDocumentPosition(number) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(container.firstElementChild?.className).toContain("items-center");
  });

  test("formats the number for pt-PT", () => {
    const { container } = renderWithI18n(<NumberCard title="Total" value={12345} />);
    expect(textOf(container as HTMLElement)).toContain("12 345");
  });

  test("formats the number for en-GB in the English interface", () => {
    const { container } = renderWithI18n(<NumberCard title="Total" value={12345} />, "en");
    expect(textOf(container as HTMLElement)).toContain("12,345");
    expect(textOf(container as HTMLElement)).not.toContain("12 345");
  });

  test("shows a negative number as it is and a bad value as 0", () => {
    const { container, rerender } = renderWithI18n(<NumberCard title="Variação" value={-5} />);
    expect(textOf(container as HTMLElement)).toContain("-5");
    rerender(<NumberCard title="Variação" value={Number.NaN} />);
    expect(screen.getByText("0")).not.toBeNull();
  });

  test("lets a long number wrap instead of overflowing", () => {
    renderWithI18n(<NumberCard title="Grande" value={123456789012} />);
    const number = screen.getByText((content) => content.replace(/\s/g, "").includes("123456789012"));
    expect(number.className).toContain("break-words");
    expect(number.className).toContain("min-w-0");
  });

  test("puts the number in the middle of the room under the title, both ways", () => {
    const { container } = renderWithI18n(<NumberCard title="Contactos" value={16} />);
    const number = screen.getByText("16");
    const room = number.parentElement as HTMLElement;
    // The room takes all the height that the card has left, and centres the number in it.
    for (const name of ["flex", "flex-1", "items-center", "justify-center", "w-full"]) {
      expect(room.className.split(" ")).toContain(name);
    }
    // The card is a column, so `flex-1` is a share of its height, and its title stays on top.
    const frame = container.firstElementChild as HTMLElement;
    expect(frame.className.split(" ")).toContain("flex-col");
    expect(frame.firstElementChild?.tagName).toBe("H2");
    expect(frame.children[1]).toBe(room);
  });

  test("uses the metric font token", () => {
    renderWithI18n(<NumberCard title="Total" value={1} />);
    expect(screen.getByText("1").className).toContain("text-metric");
  });

  test("adds the class name it receives, for example to widen the card", () => {
    const { container } = renderWithI18n(<NumberCard title="Total" value={1} className="md:col-span-2" />);
    expect((container.firstElementChild as HTMLElement).className).toContain("md:col-span-2");
  });
});
