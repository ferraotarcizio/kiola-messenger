import { apiFailureText } from "@/lib/i18n/apiTexts";
import type { ApiResponse, ListResponse } from "@/types/messaging";
import type {
  Provider,
  ProviderActionResponse,
  ProviderCreatePayload,
  ProviderTypeInfo,
  ProviderUpdatePayload,
} from "@/types/providers";

const LOCAL = "providers_proxy";

/**
 * Calls the Next.js proxy `/api/providers{path}` (it attaches the JWT server-side).
 * Responses without the Kiola envelope (FastAPI 422, or the 401 `detail` wrapper)
 * are normalised to `success = false`, so callers always get a message.
 */
async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const url = `/api/providers${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers:
        body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    return {
      success: false,
      message: apiFailureText("unreachable"),
      local: LOCAL,
      data: null,
      pagination: null,
    } as T;
  }
  const data = await response.json().catch(() => null);

  if (typeof data?.success !== "boolean") {
    const detailMessage =
      typeof data?.detail?.message === "string" ? data.detail.message : null;
    return {
      success: false,
      message:
        detailMessage ?? apiFailureText("invalidRequest"),
      local: LOCAL,
      data: null,
      pagination: null,
    } as T;
  }

  return data as T;
}

/** Builds a query string from the defined, non-empty values. */
function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

/** Credential descriptors of every provider type, used to build the form. */
export function listProviderTypes() {
  return request<ListResponse<ProviderTypeInfo>>("GET", "/types");
}

/** One page of the institution's providers (the Virtual entry is first on page 1). */
export function listProviders(page: number) {
  return request<ListResponse<Provider>>("GET", query({ page }));
}

export function createProvider(payload: ProviderCreatePayload) {
  return request<ApiResponse<Provider>>("POST", "", payload);
}

export function updateProvider(
  providerId: string,
  payload: ProviderUpdatePayload,
) {
  return request<ApiResponse<Provider>>(
    "PATCH",
    `/${encodeURIComponent(providerId)}`,
    payload,
  );
}

/** Makes a provider (or `"virtual"`) the preferred one for outbound messages. */
export function selectProvider(providerId: string) {
  return request<ProviderActionResponse>(
    "POST",
    `/${encodeURIComponent(providerId)}/select`,
  );
}

export function deleteProvider(providerId: string) {
  return request<ProviderActionResponse>(
    "DELETE",
    `/${encodeURIComponent(providerId)}`,
  );
}
