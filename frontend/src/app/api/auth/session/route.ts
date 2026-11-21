import { NextRequest, NextResponse } from "next/server";

/**
 * Receives the access_token from the client right after a successful registration/login
 * response, and persists it as an httpOnly, Secure, SameSite=Lax cookie.
 * This is the only place allowed to persist the JWT — never localStorage/sessionStorage.
 */
export async function POST(request: NextRequest) {
  const { access_token } = await request.json();

  if (!access_token) {
    return NextResponse.json(
      { success: false, message: "Missing access_token" },
      { status: 400 },
    );
  }

  const response = NextResponse.json({ success: true });
  response.cookies.set("kiola_session", access_token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 60, // 30 minutes, matches backend JWT expiry
  });

  return response;
}
