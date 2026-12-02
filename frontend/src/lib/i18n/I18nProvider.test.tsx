import { screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import { render } from "@testing-library/react";
import { apiFailureText } from "./apiTexts";
import { useDictionary, useLocale, useLocalePath, useLocaleTag } from "./I18nProvider";
import { renderWithI18n } from "./renderWithI18n";

function Probe() {
  const locale = useLocale();
  const tag = useLocaleTag();
  const dictionary = useDictionary();
  const localePath = useLocalePath();
  return (
    <p>
      {locale}|{tag}|{dictionary.nav.profile}|{localePath("/dashboard?x=1")}
    </p>
  );
}

describe("I18nProvider", () => {
  test("gives the Portuguese page its locale, tag, dictionary and path helper", () => {
    renderWithI18n(<Probe />, "pt");
    expect(screen.getByText("pt|pt-PT|Perfil|/pt/dashboard?x=1")).toBeTruthy();
  });

  test("gives the English page its own", () => {
    renderWithI18n(<Probe />, "en");
    expect(screen.getByText("en|en-GB|Profile|/en/dashboard?x=1")).toBeTruthy();
  });

  test("registers the failure texts of its language for the API wrappers, and clears them on unmount", () => {
    const { unmount } = renderWithI18n(<Probe />, "pt");
    expect(apiFailureText("invalidRequest")).toBe(
      "Pedido inválido. Verifique os dados e tente novamente.",
    );

    unmount();
    expect(apiFailureText("invalidRequest")).toBe("invalidRequest");
  });

  test("a hook outside a provider fails with a clear message", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(() => render(<Probe />)).toThrow(/I18nProvider/);
    spy.mockRestore();
  });
});
