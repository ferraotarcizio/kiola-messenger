import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/**
 * Proxies GET /billing/countries to the backend. Public endpoint: attaches
 * the session JWT when present (so `admin_major` callers also receive
 * inactive countries) but does not require it.
 */
export async function GET() {
  const token = await getSessionToken();

  const backendResponse = await fetch(`${API_BASE_URL}/billing/countries`, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  });

  const data = await backendResponse.json();
  return NextResponse.json(data, { status: backendResponse.status });
}

/**
 * Proxies POST /billing/countries to the backend, attaching the
 * `admin_major` JWT from the httpOnly session cookie server-side. The
 * client never has direct access to the token.
 */
export async function POST(request: NextRequest) {
  const token = await getSessionToken();

  if (!token) {
    return NextResponse.json(
      { success: false, message: "Unauthorised access.", local: "add_country" },
      { status: 401 },
    );
  }

  const body = await request.json();

  const backendResponse = await fetch(`${API_BASE_URL}/billing/countries`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(body),
  });

  const data = await backendResponse.json();
  return NextResponse.json(data, { status: backendResponse.status });
}
