import type { Locale } from "./config";

/**
 * The shape of a dictionary comes from the English file, so a key that exists in English and is
 * missing in Portuguese fails type checking. Values are plain strings, `{placeholders}` or
 * plural objects (`{ one, other }`), see `format.ts`.
 */
export type Dictionary = typeof import("./dictionaries/en.json");

/** Loads a dictionary on demand, so only the active language is bundled for a request. */
export const dictionaryLoaders: Record<Locale, () => Promise<Dictionary>> = {
  en: () => import("./dictionaries/en.json").then((module) => module.default),
  pt: () => import("./dictionaries/pt.json").then((module) => module.default),
};

export function loadDictionary(locale: Locale): Promise<Dictionary> {
  return dictionaryLoaders[locale]();
}
