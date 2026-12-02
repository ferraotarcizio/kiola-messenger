import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { renderWithI18n } from "@/lib/i18n/renderWithI18n";
import { LanguageButton } from "./LanguageButton";

const push = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

beforeEach(() => {
  push.mockReset();
  document.cookie = "kiola_locale=; path=/; max-age=0";
  window.history.pushState({}, "", "/pt/dashboard/providers/list?action=add#top");
});

afterEach(cleanup);

describe("LanguageButton", () => {
  test("on a Portuguese page it offers English, written in English", () => {
    renderWithI18n(<LanguageButton />, "pt");
    const button = screen.getByRole("button");
    expect(button.textContent).toBe("English");
    expect(button.getAttribute("aria-label")).toBe("Mudar o idioma para English");
  });

  test("on an English page it offers Portuguese, written in Portuguese", () => {
    renderWithI18n(<LanguageButton />, "en");
    const button = screen.getByRole("button");
    expect(button.textContent).toBe("Português");
    expect(button.getAttribute("aria-label")).toBe("Switch language to Português");
  });

  test("the visible name is marked with its own language", () => {
    renderWithI18n(<LanguageButton />, "pt");
    expect(screen.getByText("English").getAttribute("lang")).toBe("en-GB");

    cleanup();
    renderWithI18n(<LanguageButton />, "en");
    expect(screen.getByText("Português").getAttribute("lang")).toBe("pt-PT");
  });

  test("the accessible name contains the visible text", () => {
    for (const locale of ["pt", "en"] as const) {
      const { unmount } = renderWithI18n(<LanguageButton />, locale);
      const button = screen.getByRole("button");
      expect(button.getAttribute("aria-label")).toContain(button.textContent);
      unmount();
    }
  });

  test("the icon and the name sit on one line, whatever positioning classes the caller passes", () => {
    renderWithI18n(<LanguageButton className="hidden md:block self-end mb-1" />, "pt");
    const button = screen.getByRole("button");

    // The button keeps its own `flex` row, with the icon first and the name after it.
    expect(button.className.split(" ")).toContain("flex");
    expect(button.className).not.toMatch(/\b(block|hidden|self-)/);
    expect(button.firstElementChild?.tagName.toLowerCase()).toBe("svg");
    expect(button.lastElementChild?.textContent).toBe("English");

    // The positioning classes are on the wrapper.
    expect(button.parentElement?.className).toBe("hidden md:block self-end mb-1");
  });

  test("shows no list: one click switches", () => {
    renderWithI18n(<LanguageButton />, "pt");
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(screen.queryByRole("option")).toBeNull();
  });

  test("a click on a Portuguese page writes the cookie and opens the same page in English", () => {
    renderWithI18n(<LanguageButton />, "pt");
    fireEvent.click(screen.getByRole("button"));

    expect(document.cookie).toContain("kiola_locale=en");
    expect(push).toHaveBeenCalledTimes(1);
    expect(push).toHaveBeenCalledWith("/en/dashboard/providers/list?action=add#top");
  });

  test("a click on an English page opens the same page in Portuguese", () => {
    window.history.pushState({}, "", "/en/login");
    renderWithI18n(<LanguageButton />, "en");
    fireEvent.click(screen.getByRole("button"));

    expect(document.cookie).toContain("kiola_locale=pt");
    expect(push).toHaveBeenCalledWith("/pt/login");
  });

  test("the bare locale page goes to the other bare locale", () => {
    window.history.pushState({}, "", "/pt");
    renderWithI18n(<LanguageButton />, "pt");
    fireEvent.click(screen.getByRole("button"));

    expect(push).toHaveBeenCalledWith("/en");
  });

  test("the button is a real button, so Enter and Space work as clicks", () => {
    renderWithI18n(<LanguageButton />, "pt");
    const button = screen.getByRole("button");
    expect(button.tagName).toBe("BUTTON");
    expect(button.getAttribute("type")).toBe("button");
  });
});
