import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/**
 * Proxies GET /users/search?name=... to the backend, attaching the institution
 * admin JWT from the httpOnly session cookie server-side.
 */
export async function GET(request: NextRequest) {
  const token = await getSessionToken();

  if (!token) {
    return NextResponse.json(
      {
        success: false,
        message: "Unauthorised access.",
        local: "search_users",
      },
      { status: 401 },
    );
  }

  // Forward only the supported query parameters (name, page, page_size).
  const query = new URLSearchParams({
    name: request.nextUrl.searchParams.get("name") ?? "",
  });
  for (const key of ["page", "page_size"]) {
    const value = request.nextUrl.searchParams.get(key);
    if (value) query.set(key, value);
  }

  const backendResponse = await fetch(`${API_BASE_URL}/users/search?${query}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });

  const data = await backendResponse.json();
  return NextResponse.json(data, { status: backendResponse.status });
}
