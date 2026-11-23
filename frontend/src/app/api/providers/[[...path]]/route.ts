import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/** Query parameters forwarded to the backend; anything else is dropped. */
const ALLOWED_QUERY_KEYS = ["page", "page_size"];

const LOCAL = "providers_proxy";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** `path` is undefined for `/api/providers` because the catch-all is optional. */
type RouteContext = { params: Promise<{ path?: string[] }> };

/** Provider id segment: the built-in Virtual provider or a UUID. */
function isProviderId(segment: string): boolean {
  return segment === "virtual" || UUID_PATTERN.test(segment);
}

/**
 * Allow-list of the backend `/providers` routes reachable through this proxy.
 * Returns the HTTP methods accepted for the path, or null when the path is not
 * allowed. The SMS webhooks (`/webhooks/sms/...`) are deliberately absent: they
 * live outside `/api/v1`, are verified per provider, and must not be reachable
 * through this authenticated proxy.
 *
 *   /providers                  GET (list), POST (create)
 *   /providers/types            GET
 *   /providers/{id}             PATCH, DELETE
 *   /providers/{id}/select      POST
 */
function allowedMethods(path: string[]): string[] | null {
  if (path.length === 0) return ["GET", "POST"];
  if (path.length === 1) {
    if (path[0] === "types") return ["GET"];
    if (isProviderId(path[0])) return ["PATCH", "DELETE"];
    return null;
  }
  if (path.length === 2 && isProviderId(path[0]) && path[1] === "select") {
    return ["POST"];
  }
  return null;
}

/**
 * Dedicated proxy for `/api/providers/**` -> backend `/providers/**`.
 * The messaging proxy cannot be reused because it prefixes every path with
 * `/messaging/`. The JWT lives in an httpOnly cookie, so it is attached here,
 * server-side. Status code and body of the backend are returned unchanged.
 */
async function forward(request: NextRequest, { params }: RouteContext) {
  const token = await getSessionToken();
  if (!token) {
    return NextResponse.json(
      { success: false, message: "Unauthorised access.", local: LOCAL },
      { status: 401 },
    );
  }

  const { path = [] } = await params;
  const methods = allowedMethods(path);
  if (!methods) {
    return NextResponse.json(
      { success: false, message: "Not found.", local: LOCAL },
      { status: 404 },
    );
  }
  if (!methods.includes(request.method)) {
    return NextResponse.json(
      { success: false, message: "Method not allowed.", local: LOCAL },
      { status: 405, headers: { Allow: methods.join(", ") } },
    );
  }

  const query = new URLSearchParams();
  for (const key of ALLOWED_QUERY_KEYS) {
    const value = request.nextUrl.searchParams.get(key);
    if (value !== null && value !== "") query.set(key, value);
  }

  // Only create (POST /providers) and update (PATCH /providers/{id}) carry a body.
  const hasBody =
    (request.method === "POST" && path.length === 0) ||
    request.method === "PATCH";
  const target = [API_BASE_URL, "providers", ...path.map(encodeURIComponent)].join(
    "/",
  );

  try {
    const backendResponse = await fetch(
      query.size ? `${target}?${query}` : target,
      {
        method: request.method,
        headers: {
          Authorization: `Bearer ${token}`,
          ...(hasBody ? { "Content-Type": "application/json" } : {}),
        },
        body: hasBody ? await request.text() : undefined,
        cache: "no-store",
      },
    );

    const data = await backendResponse.json();
    return NextResponse.json(data, { status: backendResponse.status });
  } catch {
    return NextResponse.json(
      {
        success: false,
        message: "The service is unavailable. Try again later.",
        local: LOCAL,
      },
      { status: 502 },
    );
  }
}

export const GET = forward;
export const POST = forward;
export const PATCH = forward;
export const DELETE = forward;
