import { NextRequest, NextResponse } from "next/server";

/**
 * Redirects the root path "/" to "/login" at the edge, before any page
 * renders. This avoids calling `redirect()` inside a Server Component
 * (which conflicts with the `cacheComponents` / PPR "instant shell"
 * validation — see .kiro/specs/tasks/countries.md discussion).
 *
 * Named `proxy.ts` per the Next.js 16 file convention (renamed from
 * `middleware.ts`; the exported function is now `proxy` instead of
 * `middleware`, same location and `config`/`matcher` behaviour).
 */
export function proxy(request: NextRequest) {
  if (request.nextUrl.pathname === "/") {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: "/",
};
