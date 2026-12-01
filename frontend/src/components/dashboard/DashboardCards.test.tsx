import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { DashboardCards } from "@/components/dashboard/DashboardCards";

describe("DashboardCards", () => {
  test("renders its children", () => {
    render(
      <DashboardCards>
        <p>one</p>
        <p>two</p>
      </DashboardCards>,
    );
    expect(screen.getByText("one")).not.toBeNull();
    expect(screen.getByText("two")).not.toBeNull();
  });

  test("is 60% wide from 1024 px, 85% from 768 px, and 99.6% below with 0.2% margins", () => {
    const { container } = render(
      <DashboardCards>
        <p>card</p>
      </DashboardCards>,
    );
    const classes = (container.firstElementChild as HTMLElement).className.split(" ");
    expect(classes).toContain("w-[99.6%]");
    expect(classes).toContain("mx-[0.2%]");
    expect(classes).toContain("md:w-[85%]");
    expect(classes).toContain("md:mx-auto");
    expect(classes).toContain("lg:w-[60%]");
    // The old widths are gone.
    expect(classes).not.toContain("md:w-[95%]");
    expect(classes).not.toContain("lg:w-[80%]");
    expect(classes).not.toContain("lg:w-[70%]");
  });

  test("has 1 column, then 2 from 768 px and 4 from 1024 px", () => {
    const { container } = render(
      <DashboardCards>
        <p>card</p>
      </DashboardCards>,
    );
    const classes = (container.firstElementChild as HTMLElement).className.split(" ");
    expect(classes).toContain("grid");
    expect(classes).toContain("grid-cols-1");
    expect(classes).toContain("md:grid-cols-2");
    expect(classes).toContain("lg:grid-cols-4");
  });

  test("with an aria label it is a named section", () => {
    render(
      <DashboardCards ariaLabel="Resumo">
        <p>card</p>
      </DashboardCards>,
    );
    expect(screen.getByRole("region", { name: "Resumo" })).not.toBeNull();
  });

  test("without an aria label it is not a landmark", () => {
    render(
      <DashboardCards>
        <p>card</p>
      </DashboardCards>,
    );
    expect(screen.queryByRole("region")).toBeNull();
  });

  test("adds the class name it receives", () => {
    const { container } = render(
      <DashboardCards className="mt-8">
        <p>card</p>
      </DashboardCards>,
    );
    expect((container.firstElementChild as HTMLElement).className).toContain("mt-8");
  });
});
