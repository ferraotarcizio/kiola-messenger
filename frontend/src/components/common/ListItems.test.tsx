import { cleanup, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";
import { ListItems, type ListItemColumn } from "./ListItems";

afterEach(cleanup);

interface Row {
  id: string;
  name: string;
  description: string;
}

const ROWS: Row[] = [
  { id: "1", name: "Group A", description: "A very long description that would take three lines of the card" },
];

function renderList(columns: ListItemColumn<Row>[]) {
  return renderWithI18n(
    <ListItems items={ROWS} getKey={(row) => row.id} columns={columns} getActions={() => []} />,
    "en",
  );
}

describe("ListItems columns", () => {
  test("a value wraps by default", () => {
    renderList([{ label: "Description", render: (row) => row.description }]);
    const value = screen.getByText(ROWS[0].description);
    expect(value.className).toContain("break-words");
    expect(value.className).not.toContain("truncate");
    expect(value.getAttribute("title")).toBeNull();
  });

  test("a `truncate` column stays on one line and the whole text is its tooltip", () => {
    renderList([{ label: "Description", render: (row) => row.description, truncate: true }]);
    const value = screen.getByText(ROWS[0].description);
    expect(value.className).toContain("truncate");
    expect(value.className).not.toContain("break-words");
    expect(value.getAttribute("title")).toBe(ROWS[0].description);
  });

  test("a `truncate` column that renders an element has no tooltip, because there is no text to show", () => {
    renderList([
      { label: "Description", render: (row) => <strong>{row.description}</strong>, truncate: true },
    ]);
    const value = screen.getByText(ROWS[0].description).parentElement!;
    expect(value.className).toContain("truncate");
    expect(value.getAttribute("title")).toBeNull();
  });

  test("only the column that asks for it is cut", () => {
    renderList([
      { label: "Name", render: (row) => row.name },
      { label: "Description", render: (row) => row.description, truncate: true },
    ]);
    expect(screen.getByText("Group A").className).toContain("break-words");
    expect(screen.getByText(ROWS[0].description).className).toContain("truncate");
  });

  test("the actions sit to the side by default and below the fields when asked", () => {
    const { container, unmount } = renderWithI18n(
      <ListItems
        items={ROWS}
        getKey={(row) => row.id}
        columns={[{ label: "Name", render: (row) => row.name }]}
        getActions={() => [{ label: "Edit", onClick: () => {} }]}
      />,
      "en",
    );
    expect(container.querySelector("dl")!.parentElement!.className).toContain("md:flex-row");
    unmount();

    const below = renderWithI18n(
      <ListItems
        actionsPlacement="below"
        items={ROWS}
        getKey={(row) => row.id}
        columns={[{ label: "Name", render: (row) => row.name }]}
        getActions={() => [{ label: "Edit", onClick: () => {} }]}
      />,
      "en",
    );
    const card = below.container.querySelector("dl")!.parentElement!;
    expect(card.className).not.toContain("md:flex-row");
    expect(screen.getByRole("button", { name: "Edit" }).parentElement!.className).toContain("md:justify-end");
  });
});