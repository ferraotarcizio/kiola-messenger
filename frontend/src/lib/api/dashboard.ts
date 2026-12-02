import type {
  DashboardFailureTexts,
  DashboardResponse,
} from "@/types/dashboard";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

const LOCAL = "dashboard_summary";

function failure(message: string): DashboardResponse {
  return { success: false, message, local: LOCAL, data: null };
}

/**
 * Asks the backend for the numbers of the dashboard. Meant for Server Components: the JWT lives in
 * an httpOnly cookie, so the caller reads it on the server and passes it here.
 *
 * `cache: "no-store"` fetches the numbers again on every visit. A response without the Kiola
 * envelope (the 401 `detail` wrapper, a gateway error) and a network failure both become
 * `success: false` with a message, so the caller always has something to show. The message of the
 * backend is kept as received (English); the two texts that this function would invent come from
 * `texts`, which the caller reads from the dictionary of the page.
 */
export async function getDashboardSummary(
  token: string,
  texts: DashboardFailureTexts,
): Promise<DashboardResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/dashboard/summary`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
  } catch {
    return failure(texts.unavailable);
  }
  const body = await response.json().catch(() => null);
  if (typeof body?.success === "boolean") {
    return body as DashboardResponse;
  }
  const detailMessage =
    typeof body?.detail?.message === "string" ? body.detail.message : null;
  return failure(detailMessage ?? texts.unexpectedResponse);
}
