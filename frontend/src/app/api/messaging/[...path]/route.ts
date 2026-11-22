import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/**
 * First path segments the proxy forwards to the backend `/messaging` module.
 * The inbound SMS webhook (`/webhooks/sms/inbound`) is deliberately absent: it
 * lives outside `/api/v1`, is signed by the gateway, and must not be reachable
 * through this authenticated proxy.
 */
const ALLOWED_ROOTS = new Set([
  "groups",
  "contacts",
  "broadcasts",
  "conversations",
  "messages",
  "test-kit",
]);

/** Query parameters forwarded to the backend; anything else is dropped. */
const ALLOWED_QUERY_KEYS = [
  "page",
  "page_size",
  "status",
  "group_id",
  "is_active",
  "search",
  "direction",
  "conversation_id",
  "assigned_user_id",
];

const LOCAL = "messaging_proxy";

type RouteContext = { params: Promise<{ path: string[] }> };

/**
 * Catch-all proxy for `/api/messaging/**` -> backend `/messaging/**`.
 * The JWT lives in an httpOnly cookie, so it is attached here, server-side.
 * Status code and body of the backend are returned unchanged.
 */
async function forward(request: NextRequest, { params }: RouteContext) {
  const token = await getSessionToken();
  if (!token) {
    return NextResponse.json(
      { success: false, message: "Unauthorised access.", local: LOCAL },
      { status: 401 },
    );
  }

  const { path } = await params;
  if (!path?.length || !ALLOWED_ROOTS.has(path[0])) {
    return NextResponse.json(
      { success: false, message: "Not found.", local: LOCAL },
      { status: 404 },
    );
  }

  const query = new URLSearchParams();
  for (const key of ALLOWED_QUERY_KEYS) {
    const value = request.nextUrl.searchParams.get(key);
    if (value !== null && value !== "") query.set(key, value);
  }

  const hasBody = request.method === "POST" || request.method === "PATCH";
  const target = `${API_BASE_URL}/messaging/${path.map(encodeURIComponent).join("/")}`;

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
