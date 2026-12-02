import { render, type RenderOptions } from "@testing-library/react";
import type { ReactElement } from "react";
import type { Locale } from "./config";
import type { Dictionary } from "./dictionaries";
import en from "./dictionaries/en.json";
import pt from "./dictionaries/pt.json";
import { I18nProvider } from "./I18nProvider";

const DICTIONARIES: Record<Locale, Dictionary> = { en, pt };

/** The dictionary of a locale, loaded synchronously. For tests of pure helpers that take one. */
export function testDictionary(locale: Locale): Dictionary {
  return DICTIONARIES[locale];
}

/** Renders a Client Component inside an `I18nProvider`, in Portuguese unless told otherwise. */
export function renderWithI18n(
  ui: ReactElement,
  locale: Locale = "pt",
  options?: Omit<RenderOptions, "wrapper">,
) {
  return render(ui, {
    ...options,
    wrapper: ({ children }) => (
      <I18nProvider locale={locale} dictionary={DICTIONARIES[locale]}>
        {children}
      </I18nProvider>
    ),
  });
}
