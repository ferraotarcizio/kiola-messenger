import { LOCALE_COOKIE, LOCALE_COOKIE_MAX_AGE, type Locale } from "./config";

/**
 * Remembers the language chosen by the user, for one year. Browser only: the proxy reads this
 * cookie on the next visit. It holds no secret, so it is not `HttpOnly`.
 */
export function saveLocale(locale: Locale): void {
  document.cookie = `${LOCALE_COOKIE}=${locale}; path=/; max-age=${LOCALE_COOKIE_MAX_AGE}; samesite=lax`;
}
