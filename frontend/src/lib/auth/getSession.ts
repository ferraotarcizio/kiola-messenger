import { cookies } from "next/headers";

/**
 * Server-only JWT session reader.
 *
 * The JWT lives in the `kiola_session` httpOnly cookie, so it is never
 * accessible to client-side JavaScript. This module MUST only be imported
 * from Server Components or Route Handlers (it uses `next/headers`, which
 * throws if used in a client component).
 *
 * The signature is NOT verified here: the signing secret (`JWT_SECRET_KEY`)
 * only exists on the backend. This decoder is for *display* purposes only
 * (showing name/institution in the UI). Any security-sensitive decision
 * MUST be enforced by the backend, never by trusting this decoded payload.
 */

export interface InstitutionDetails {
  id: string;
  name: string;
  status: string;
}

export interface SessionClaims {
  name: string | null;
  role: string | null;
  institution_details: InstitutionDetails | null;
}

export const SESSION_COOKIE_NAME = "kiola_session";

/** Decodes a JWT payload segment without verifying its signature. */
function decodeJwtPayload(token: string): Record<string, unknown> | null {
  const parts = token.split(".");
  if (parts.length !== 3) {
    return null;
  }

  try {
    const base64Url = parts[1];
    const base64 = base64Url.replace(/-/g, "+").replace(/_/g, "/");
    const json = Buffer.from(base64, "base64").toString("utf-8");
    return JSON.parse(json);
  } catch {
    return null;
  }
}

/**
 * Reads and decodes the current session's JWT claims.
 * Returns `null` when there is no session cookie or the token is malformed.
 */
export async function getSession(): Promise<SessionClaims | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE_NAME)?.value;

  if (!token) {
    return null;
  }

  const payload = decodeJwtPayload(token);
  if (!payload) {
    return null;
  }

  return {
    name: typeof payload.name === "string" ? payload.name : null,
    role: typeof payload.role === "string" ? payload.role : null,
    institution_details:
      payload.institution_details &&
      typeof payload.institution_details === "object"
        ? (payload.institution_details as InstitutionDetails)
        : null,
  };
}

/**
 * Reads the raw JWT string from the session cookie, for server-side proxy
 * routes that need to forward it as `Authorization: Bearer <token>` to the
 * backend. Returns `null` when there is no session cookie.
 */
export async function getSessionToken(): Promise<string | null> {
  const cookieStore = await cookies();
  return cookieStore.get(SESSION_COOKIE_NAME)?.value ?? null;
}
