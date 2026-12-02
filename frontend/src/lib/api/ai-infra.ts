import { apiFailureText } from "@/lib/i18n/apiTexts";
import type {
  AiModel,
  AiModelActionResponse,
  AiModelCreatePayload,
  AiModelUpdatePayload,
} from "@/types/ai-infra";
import type { ApiResponse, ListResponse } from "@/types/messaging";

const LOCAL = "ai_infra_proxy";

/**
 * Calls the Next.js proxy `/api/ai-infra{path}` (it attaches the JWT server-side).
 * Responses without the Kiola envelope (FastAPI 422, or the 401 `detail` wrapper)
 * are normalised to `success = false`, so callers always get a message.
 */
async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const url = `/api/ai-infra${path}`;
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

/** One page of the models of the caller's scope (institution for admin, platform for major). */
export function listAiModels(page: number) {
  const query = page > 1 ? `?page=${page}` : "";
  return request<ListResponse<AiModel>>("GET", `/models${query}`);
}

export function createAiModel(payload: AiModelCreatePayload) {
  return request<ApiResponse<AiModel>>("POST", "/models", payload);
}

export function updateAiModel(modelId: string, payload: AiModelUpdatePayload) {
  return request<ApiResponse<AiModel>>(
    "PATCH",
    `/models/${encodeURIComponent(modelId)}`,
    payload,
  );
}

/** Makes a model the preferred one of the scope. */
export function selectAiModel(modelId: string) {
  return request<AiModelActionResponse>(
    "POST",
    `/models/${encodeURIComponent(modelId)}/select`,
  );
}

export function deleteAiModel(modelId: string) {
  return request<AiModelActionResponse>(
    "DELETE",
    `/models/${encodeURIComponent(modelId)}`,
  );
}
