/**
 * Locale rules shared by the proxy, the layouts and the components.
 * Pure functions only: nothing here reads a request, a cookie jar or the DOM,
 * so every decision can be tested on its own.
 */

export const LOCALES = ["pt", "en"] as const;
export type Locale = (typeof LOCALES)[number];

/** Used when neither the cookie nor the browser language is supported. */
export const DEFAULT_LOCALE: Locale = "en";

/** BCP 47 tags for `<html lang>` and `Intl`: Portuguese of Portugal and British English. */
export const LOCALE_TAGS: Record<Locale, string> = {
  pt: "pt-PT",
  en: "en-GB",
};

/** Written by the language button, read by the proxy. Holds no secret. */
export const LOCALE_COOKIE = "kiola_locale";

/** One year, in seconds. */
export const LOCALE_COOKIE_MAX_AGE = 60 * 60 * 24 * 365;

export function hasLocale(value: string | null | undefined): value is Locale {
  return typeof value === "string" && (LOCALES as readonly string[]).includes(value);
}

/**
 * Picks a locale from an `Accept-Language` header.
 * Quality values are respected, the first supported language in order of preference wins and
 * any regional variant counts (`pt-BR`, `pt-AO` and `pt-MZ` give `pt`, `en-US` gives `en`).
 * Anything else is ignored, and the default locale is the fallback.
 */
export function negotiateLocale(acceptLanguage: string | null | undefined): Locale {
  if (!acceptLanguage) return DEFAULT_LOCALE;

  const candidates: { primary: string; quality: number; order: number }[] = [];

  acceptLanguage.split(",").forEach((part, order) => {
    const [range, ...params] = part.trim().split(";");
    const primary = range.trim().toLowerCase().split("-")[0];
    if (!primary || primary === "*") return;

    let quality = 1;
    for (const param of params) {
      const [key, value] = param.trim().split("=");
      if (key.trim().toLowerCase() === "q") {
        quality = Number(value);
      }
    }
    // A malformed or zero quality value means "not acceptable".
    if (!Number.isFinite(quality) || quality <= 0) return;

    candidates.push({ primary, quality, order });
  });

  candidates.sort((a, b) => b.quality - a.quality || a.order - b.order);

  for (const { primary } of candidates) {
    if (hasLocale(primary)) return primary;
  }
  return DEFAULT_LOCALE;
}

/** The language cookie wins when it holds a supported value, then the browser language. */
export function chooseLocale(
  cookie: string | null | undefined,
  acceptLanguage: string | null | undefined,
): Locale {
  return hasLocale(cookie) ? cookie : negotiateLocale(acceptLanguage);
}

/** Splits `?query` and `#hash` from a path, so that only the path is rewritten. */
function splitSuffix(value: string): [string, string] {
  const index = value.search(/[?#]/);
  return index === -1 ? [value, ""] : [value.slice(0, index), value.slice(index)];
}

/** `"/pt/dashboard"` gives `{ locale: "pt", path: "/dashboard" }`; a path with no locale gives `null`. */
export function stripLocale(pathname: string): { locale: Locale | null; path: string } {
  const [, first, ...rest] = pathname.split("/");
  if (!hasLocale(first)) return { locale: null, path: pathname };
  return { locale: first, path: rest.length > 0 ? `/${rest.join("/")}` : "/" };
}

/**
 * Puts a locale in front of an internal path, keeping its query and hash.
 * Anchors (`#x`), absolute URLs and other schemes (`mailto:`) are returned as they are.
 * A path that already has a locale gets the new one instead.
 */
export function localePath(locale: Locale, path: string): string {
  if (!path.startsWith("/") || path.startsWith("//")) return path;

  const [pathname, suffix] = splitSuffix(path);
  const { path: bare } = stripLocale(pathname);
  return `${bare === "/" ? `/${locale}` : `/${locale}${bare}`}${suffix}`;
}

/**
 * Decides where a request without a locale must go.
 * Returns `null` when the path already has a locale, and the target (path and query) otherwise.
 * The root path opens the login page.
 */
export function resolveLocaleRedirect(
  pathname: string,
  search: string,
  cookie: string | null | undefined,
  acceptLanguage: string | null | undefined,
): string | null {
  if (stripLocale(pathname).locale !== null) return null;

  const locale = chooseLocale(cookie, acceptLanguage);
  const target = pathname === "/" ? "/login" : pathname;
  return `${localePath(locale, target)}${search}`;
}
