"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  type ReactNode,
} from "react";
import { registerApiFailureTexts } from "./apiTexts";
import { LOCALE_TAGS, localePath, type Locale } from "./config";
import type { Dictionary } from "./dictionaries";

interface I18nValue {
  locale: Locale;
  dictionary: Dictionary;
}

const I18nContext = createContext<I18nValue | null>(null);

interface I18nProviderProps {
  locale: Locale;
  /** The dictionary of `locale` only: the layout loads it, so the other language is never sent. */
  dictionary: Dictionary;
  children: ReactNode;
}

/** Gives the Client Components of a page its locale and its dictionary. */
export function I18nProvider({ locale, dictionary, children }: I18nProviderProps) {
  const value = useMemo(() => ({ locale, dictionary }), [locale, dictionary]);

  // The API wrappers write a few failure texts themselves; they look them up here (see apiTexts.ts).
  useEffect(() => {
    registerApiFailureTexts(dictionary.common.apiFailures);
    return () => registerApiFailureTexts(null);
  }, [dictionary]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (!value) {
    throw new Error("useDictionary, useLocale and useLocalePath need an I18nProvider above them.");
  }
  return value;
}

export function useDictionary(): Dictionary {
  return useI18n().dictionary;
}

export function useLocale(): Locale {
  return useI18n().locale;
}

/** The BCP 47 tag of the page (`pt-PT` or `en-GB`), for `Intl` formatting. */
export function useLocaleTag(): string {
  return LOCALE_TAGS[useI18n().locale];
}

/** Returns a function that puts the active locale in front of an internal path. */
export function useLocalePath(): (path: string) => string {
  const { locale } = useI18n();
  return useCallback((path: string) => localePath(locale, path), [locale]);
}
