import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/** Query parameters forwarded to the backend; anything else is dropped. */
const ALLOWED_QUERY_KEYS = ["page", "page_size"];

const LOCAL = "ai_infra_proxy";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** `path` is undefined for `/api/ai-infra` because the catch-all is optional. */
type RouteContext = { params: Promise<{ path?: string[] }> };

/**
 * Allow-list of the backend `/ai-infra` routes reachable through this proxy. Returns the HTTP
 * methods accepted for the path, or null when the path is not allowed. The dry-run
 * `/ai-infra/query` route is deliberately absent: the dashboard has no page for it.
 *
 *   /ai-infra/models                 GET (list), POST (create)
 *   /ai-infra/models/{id}            PATCH, DELETE
 *   /ai-infra/models/{id}/select     POST
 */
function allowedMethods(path: string[]): string[] | null {
  if (path[0] !== "models") return null;
  if (path.length === 1) return ["GET", "POST"];
  if (!UUID_PATTERN.test(path[1] ?? "")) return null;
  if (path.length === 2) return ["PATCH", "DELETE"];
  if (path.length === 3 && path[2] === "select") return ["POST"];
  return null;
}

/**
 * Dedicated proxy for `/api/ai-infra/**` -> backend `/ai-infra/**`. The JWT lives in an httpOnly
 * cookie, so it is attached here, server-side. Status code and body of the backend are returned
 * unchanged.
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

  // Only create (POST /models) and update (PATCH /models/{id}) carry a body.
  const hasBody =
    (request.method === "POST" && path.length === 1) ||
    request.method === "PATCH";
  const target = [API_BASE_URL, "ai-infra", ...path.map(encodeURIComponent)].join(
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
