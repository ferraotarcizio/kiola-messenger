import { apiFailureText } from "@/lib/i18n/apiTexts";
import type {
  OperatorInviteResponse,
  OperatorListResponse,
  OperatorStatusResponse,
  SearchUsersResponse,
} from "@/types/institutions";

/** Calls GET /api/institutions/operators?page= (Next.js proxy, attaches the admin JWT server-side). */
export async function listOperators(
  page: number,
): Promise<OperatorListResponse> {
  const response = await fetch(`/api/institutions/operators?page=${page}`);
  return response.json() as Promise<OperatorListResponse>;
}

/** Calls PATCH /api/institutions/operators/{id}/activate (Next.js proxy). */
export async function activateOperator(
  id: string,
): Promise<OperatorStatusResponse> {
  const response = await fetch(`/api/institutions/operators/${id}/activate`, {
    method: "PATCH",
  });
  return response.json() as Promise<OperatorStatusResponse>;
}

/** Calls PATCH /api/institutions/operators/{id}/deactivate (Next.js proxy). */
export async function deactivateOperator(
  id: string,
): Promise<OperatorStatusResponse> {
  const response = await fetch(`/api/institutions/operators/${id}/deactivate`, {
    method: "PATCH",
  });
  return response.json() as Promise<OperatorStatusResponse>;
}

/**
 * Calls POST /api/institutions/operators/invite (Next.js proxy).
 * Responses without the Kiola envelope (FastAPI 422, or the 401 `detail` wrapper)
 * are normalised to `success = false` so callers always get a message.
 */
export async function inviteOperators(
  emails: string[],
): Promise<OperatorInviteResponse> {
  const response = await fetch("/api/institutions/operators/invite", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: emails }),
  });
  const data = await response.json();

  if (typeof data?.success !== "boolean") {
    const detailMessage =
      typeof data?.detail?.message === "string" ? data.detail.message : null;
    return {
      success: false,
      message: detailMessage ?? apiFailureText("invalidEmails"),
      local: "operator_invitation",
      invited: [],
      already_exists: [],
    };
  }

  return data as OperatorInviteResponse;
}

/**
 * Calls GET /api/users/search?name=... (Next.js proxy). Responses without the Kiola
 * envelope (FastAPI 422, or the 401 `detail` wrapper) are normalised to `success = false`.
 */
export async function searchUsers(
  name: string,
  page: number,
): Promise<SearchUsersResponse> {
  const response = await fetch(
    `/api/users/search?name=${encodeURIComponent(name)}&page=${page}`,
  );
  const data = await response.json();

  if (typeof data?.success !== "boolean") {
    const detailMessage =
      typeof data?.detail?.message === "string" ? data.detail.message : null;
    return {
      success: false,
      message: detailMessage ?? apiFailureText("invalidName"),
      local: "search_users",
      data: null,
      pagination: null,
    };
  }

  return data as SearchUsersResponse;
}
