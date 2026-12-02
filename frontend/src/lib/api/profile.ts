import { apiFailureText } from "@/lib/i18n/apiTexts";
import type { ProfileResponse, UpdateProfileRequest } from "@/types/profile";

/**
 * Normalises responses without the Kiola envelope (FastAPI 422, or the 401 `detail`
 * wrapper) to `success = false`, so callers always get a message.
 */
function toProfileResponse(data: unknown, local: string): ProfileResponse {
  const body = data as Partial<ProfileResponse> & {
    detail?: { message?: unknown };
  };

  if (typeof body?.success !== "boolean") {
    const detailMessage =
      typeof body?.detail?.message === "string" ? body.detail.message : null;
    return {
      success: false,
      message: detailMessage ?? apiFailureText("invalidRequest"),
      local,
      data: null,
    };
  }

  return body as ProfileResponse;
}

/** Calls GET /api/users/me (Next.js proxy, attaches the session JWT server-side). */
export async function getProfile(): Promise<ProfileResponse> {
  const response = await fetch("/api/users/me");
  return toProfileResponse(await response.json(), "get_profile");
}

/** Calls PATCH /api/users/me with the changed editable fields. */
export async function updateProfile(
  changes: UpdateProfileRequest,
): Promise<ProfileResponse> {
  const response = await fetch("/api/users/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(changes),
  });
  return toProfileResponse(await response.json(), "update_profile");
}
