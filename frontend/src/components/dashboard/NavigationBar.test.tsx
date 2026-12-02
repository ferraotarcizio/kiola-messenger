import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";
import { NavigationBar } from "./NavigationBar";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

afterEach(cleanup);

describe("Coming soon entries of the dashboard menu", () => {
  test("Billing shows Revenue and Coupons as disabled entries with the word Soon", () => {
    renderWithI18n(<NavigationBar role="admin_major" />, "en");
    fireEvent.click(screen.getByRole("button", { name: "Billing" }));

    for (const name of ["Revenue", "Coupons"]) {
      const entry = screen.getByRole("link", { name: `${name} (coming soon)` });
      expect(entry.tagName).toBe("SPAN");
      expect(entry.getAttribute("href")).toBeNull();
      expect(entry.getAttribute("aria-disabled")).toBe("true");
      expect(entry.textContent).toContain("Soon");
    }
  });

  test("Institutions keeps its List link and disables Search", () => {
    renderWithI18n(<NavigationBar role="admin_major" />, "en");
    fireEvent.click(screen.getByRole("button", { name: "Institutions" }));

    expect(screen.getByRole("link", { name: "List" }).getAttribute("href")).toBe(
      "/en/dashboard/institutions/list",
    );
    const search = screen.getByRole("link", { name: "Search (coming soon)" });
    expect(search.getAttribute("href")).toBeNull();
    expect(search.getAttribute("aria-disabled")).toBe("true");
  });

  test("speaks Portuguese in Portuguese", () => {
    renderWithI18n(<NavigationBar role="admin_major" />, "pt");
    fireEvent.click(screen.getByRole("button", { name: "Facturação" }));

    const entry = screen.getByRole("link", { name: "Receita (em breve)" });
    expect(entry.textContent).toContain("Em breve");
  });

  test("an item that has a page is not marked", () => {
    renderWithI18n(<NavigationBar role="admin" />, "en");
    fireEvent.click(screen.getByRole("button", { name: "Contacts" }));

    const disabled = screen.queryAllByRole("link").filter((el) => el.getAttribute("aria-disabled") === "true");
    expect(disabled).toHaveLength(0);
    expect(screen.getByRole("link", { name: "Add" }).getAttribute("href")).toBe(
      "/en/dashboard/contacts/add",
    );
  });
});
