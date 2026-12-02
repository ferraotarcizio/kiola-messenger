import { NextRequest, NextResponse } from "next/server";
import { LOCALE_COOKIE, resolveLocaleRedirect } from "@/lib/i18n/config";

/**
 * Puts the locale in front of every page path that has none (`/login` becomes `/pt/login`),
 * and sends the root path `/` to the login page of the chosen locale.
 * The locale comes from the language cookie, then from `Accept-Language`, then it is English
 * (see `resolveLocaleRedirect`). Redirecting here, before any page renders, avoids calling
 * `redirect()` inside a Server Component, which conflicts with the `cacheComponents` / PPR
 * "instant shell" validation.
 *
 * Named `proxy.ts` per the Next.js 16 file convention (renamed from `middleware.ts`; the
 * exported function is now `proxy` instead of `middleware`, same location and `config`/`matcher`
 * behaviour).
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  const target = resolveLocaleRedirect(
    pathname,
    search,
    request.cookies.get(LOCALE_COOKIE)?.value,
    request.headers.get("accept-language"),
  );

  if (target === null) {
    return NextResponse.next();
  }

  // Temporary (307): the target depends on who is asking, so it must not be cached as permanent.
  return NextResponse.redirect(new URL(target, request.url));
}

export const config = {
  // Everything except the API routes, Next.js internals and files with an extension (images, fonts).
  matcher: ["/((?!api|_next|.*\\..*).*)"],
};
