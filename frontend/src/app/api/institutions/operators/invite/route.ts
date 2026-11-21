import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/**
 * Proxies POST /institutions/operators/invite to the backend, attaching the
 * institution admin JWT from the httpOnly session cookie server-side.
 */
export async function POST(request: NextRequest) {
  const token = await getSessionToken();

  if (!token) {
    return NextResponse.json(
      {
        success: false,
        message: "Unauthorised access.",
        local: "operator_invitation",
      },
      { status: 401 },
    );
  }

  const body = await request.json();

  const backendResponse = await fetch(
    `${API_BASE_URL}/institutions/operators/invite`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(body),
    },
  );

  const data = await backendResponse.json();
  return NextResponse.json(data, { status: backendResponse.status });
}
