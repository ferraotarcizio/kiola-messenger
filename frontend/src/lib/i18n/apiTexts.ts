/**
 * The texts that the API wrappers in `lib/api/*` write themselves when the backend gives none
 * (the server cannot be reached, or it answered with something that is not an envelope).
 *
 * The wrappers run in the browser, called from many components, so they cannot read the
 * dictionary of the page. `I18nProvider` registers these texts when it mounts or when the language
 * changes, and a wrapper looks them up at the moment a request fails. That is always after the
 * provider has registered them, because a failure comes from an awaited request.
 *
 * Nothing is registered on the server: the provider's effect does not run there, so no state is
 * shared between requests. Server code (`lib/api/dashboard.ts`) takes its texts as a parameter.
 */

export interface ApiFailureTexts {
  /** The request did not reach the backend, or the service is down. */
  unreachable: string;
  /** The backend refused the request and gave no message. */
  invalidRequest: string;
  invalidEmails: string;
  invalidName: string;
}

let registered: ApiFailureTexts | null = null;

export function registerApiFailureTexts(texts: ApiFailureTexts | null): void {
  registered = texts;
}

/** The text for a failure. When nothing is registered it returns the key, never a wrong language. */
export function apiFailureText(key: keyof ApiFailureTexts): string {
  return registered?.[key] ?? key;
}
