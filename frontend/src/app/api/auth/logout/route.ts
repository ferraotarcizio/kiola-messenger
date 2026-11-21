import { NextResponse } from "next/server";

/** Clears the `kiola_session` cookie, logging the user out. */
export async function POST() {
  const response = NextResponse.json({ success: true });
  response.cookies.set("kiola_session", "", {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: 0,
  });

  return response;
}
