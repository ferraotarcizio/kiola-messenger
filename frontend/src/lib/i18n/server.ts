import { lang } from "next/root-params";
import { notFound } from "next/navigation";
import { hasLocale, type Locale } from "./config";
import { loadDictionary, type Dictionary } from "./dictionaries";

/**
 * The locale of the current page, from the `[lang]` root segment.
 * Server Components and server-side utilities only: `next/root-params` does not work in
 * Client Components, Server Actions or Route Handlers.
 */
export async function getLocale(): Promise<Locale> {
  const value = await lang();
  if (!hasLocale(value)) notFound();
  return value;
}

/** The dictionary of the current page. Same restrictions as `getLocale`. */
export async function getDictionary(): Promise<Dictionary> {
  return loadDictionary(await getLocale());
}
