import { NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/**
 * Proxies PATCH /institutions/operators/{id}/deactivate to the backend, attaching
 * the institution admin JWT from the httpOnly session cookie server-side.
 */
export async function PATCH(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const token = await getSessionToken();

  if (!token) {
    return NextResponse.json(
      {
        success: false,
        message: "Unauthorised access.",
        local: "operator_deactivation",
      },
      { status: 401 },
    );
  }

  const { id } = await params;

  const backendResponse = await fetch(
    `${API_BASE_URL}/institutions/operators/${encodeURIComponent(id)}/deactivate`,
    {
      method: "PATCH",
      headers: { Authorization: `Bearer ${token}` },
    },
  );

  const data = await backendResponse.json();
  return NextResponse.json(data, { status: backendResponse.status });
}
