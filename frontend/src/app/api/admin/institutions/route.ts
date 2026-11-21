import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/**
 * Proxies GET /admin/institutions to the backend, attaching the
 * `admin_major` JWT from the httpOnly session cookie server-side.
 */
export async function GET(request: NextRequest) {
  const token = await getSessionToken();

  if (!token) {
    return NextResponse.json(
      {
        success: false,
        message: "Unauthorised access.",
        local: "list_institutions",
      },
      { status: 401 },
    );
  }

  // Forward only the supported query parameters (page, page_size, status).
  const query = new URLSearchParams();
  for (const key of ["page", "page_size", "status"]) {
    const value = request.nextUrl.searchParams.get(key);
    if (value) query.set(key, value);
  }

  const backendResponse = await fetch(
    `${API_BASE_URL}/admin/institutions?${query}`,
    {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    },
  );

  const data = await backendResponse.json();
  return NextResponse.json(data, { status: backendResponse.status });
}
