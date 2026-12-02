import { cleanup, screen } from "@testing-library/react";
import { Sparkles } from "lucide-react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { getPublicMenuLinks } from "@/helpers/publicMenuLinks";
import { renderWithI18n, testDictionary } from "@/lib/i18n/renderWithI18n";
import { REPOSITORY_URL } from "@/lib/site";
import { Menu } from "./Menu";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

afterEach(cleanup);

function renderMenu(locale: "pt" | "en", action: "login" | "register" | null = "login") {
  return renderWithI18n(<Menu links={getPublicMenuLinks(testDictionary(locale), action)} />, locale);
}

describe("the public menu", () => {
  test("the logo leads to the home page of the language", () => {
    renderMenu("pt");
    expect(screen.getByRole("link", { name: /Kiola Messenger/ }).getAttribute("href")).toBe("/pt");

    cleanup();
    renderMenu("en");
    expect(screen.getByRole("link", { name: /Kiola Messenger/ }).getAttribute("href")).toBe("/en");
  });

  test("an anchor leads to that section of the home page, from any public page", () => {
    renderMenu("en");
    expect(screen.getByRole("link", { name: "Features" }).getAttribute("href")).toBe("/en#features");
    expect(screen.getByRole("link", { name: "How it works" }).getAttribute("href")).toBe(
      "/en#how-it-works",
    );

    cleanup();
    renderMenu("pt");
    expect(screen.getByRole("link", { name: "Funcionalidades" }).getAttribute("href")).toBe(
      "/pt#features",
    );
  });

  test("the source code opens in another tab and keeps no locale", () => {
    renderMenu("pt");
    const link = screen.getByRole("link", { name: "Código-fonte" });
    expect(link.getAttribute("href")).toBe(REPOSITORY_URL);
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
  });

  test("a page link gets the locale", () => {
    renderMenu("en", "register");
    expect(screen.getByRole("link", { name: "Register" }).getAttribute("href")).toBe("/en/register");
  });
});

describe("a Coming soon entry", () => {
  test("is shown with its label and the word Soon, and is not a link", () => {
    renderMenu("en");
    const entry = screen.getByRole("link", { name: "Tutorials (coming soon)" });

    expect(entry.tagName).toBe("SPAN");
    expect(entry.getAttribute("href")).toBeNull();
    expect(entry.getAttribute("aria-disabled")).toBe("true");
    expect(entry.textContent).toContain("Tutorials");
    expect(entry.textContent).toContain("Soon");
  });

  test("says em breve in Portuguese", () => {
    renderMenu("pt");
    const entry = screen.getByRole("link", { name: "Tutoriais (em breve)" });
    expect(entry.textContent).toContain("Em breve");
  });

  test("does nothing when it is clicked", () => {
    renderMenu("en");
    const entry = screen.getByRole("link", { name: "Tutorials (coming soon)" });
    entry.click();
    expect(window.location.pathname).not.toContain("tutorials");
  });

  test("only the entries that are marked are disabled", () => {
    renderMenu("en");
    const disabled = screen.getAllByRole("link").filter((el) => el.getAttribute("aria-disabled") === "true");
    expect(disabled).toHaveLength(1);
  });

  test("a link that is not marked is a real link", () => {
    renderWithI18n(
      <Menu links={[{ label: "Plain", href: "/login", icon: Sparkles }]} />,
      "en",
    );
    const link = screen.getByRole("link", { name: "Plain" });
    expect(link.tagName).toBe("A");
    expect(link.getAttribute("href")).toBe("/en/login");
  });
});
