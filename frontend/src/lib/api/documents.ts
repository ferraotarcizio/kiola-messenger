import { apiFailureText } from "@/lib/i18n/apiTexts";
import type { ApiResponse, ListResponse } from "@/types/messaging";
import type { DocumentItem, DocumentStatus } from "@/types/documents";

const LOCAL = "rag_infra";

/** Envelope for failures that did not come from the backend (network, proxy, 422). */
function failure<T>(message: string): T {
  return {
    success: false,
    message,
    local: LOCAL,
    data: null,
    pagination: null,
  } as T;
}

/** Responses without the Kiola envelope (FastAPI 422, the 401 `detail` wrapper) become failures. */
function normalise<T>(data: unknown): T {
  const body = data as {
    success?: unknown;
    detail?: { message?: unknown };
  } | null;
  if (typeof body?.success !== "boolean") {
    const detailMessage =
      typeof body?.detail?.message === "string" ? body.detail.message : null;
    return failure<T>(
      detailMessage ?? apiFailureText("invalidRequest"),
    );
  }
  return data as T;
}

/**
 * Calls the Next.js proxy `/api/rag-infra/{path}` (it attaches the JWT server-side).
 */
async function request<T>(method: string, path: string): Promise<T> {
  try {
    const response = await fetch(`/api/rag-infra/${path}`, { method });
    return normalise<T>(await response.json().catch(() => null));
  } catch {
    return failure<T>(apiFailureText("unreachable"));
  }
}

/** Page of documents. `status` may list several values (e.g. pending and processing). */
export function listDocuments(
  page: number,
  options: { status?: DocumentStatus[]; groupId?: string } = {},
) {
  const search = new URLSearchParams({ page: String(page) });
  for (const status of options.status ?? []) search.append("status", status);
  if (options.groupId) search.set("group_id", options.groupId);
  return request<ListResponse<DocumentItem>>(
    "GET",
    `documents?${search.toString()}`,
  );
}

export function getDocument(documentId: string) {
  return request<ApiResponse<DocumentItem>>(
    "GET",
    `documents/${encodeURIComponent(documentId)}`,
  );
}

export function deleteDocument(documentId: string) {
  return request<ApiResponse<null>>(
    "DELETE",
    `documents/${encodeURIComponent(documentId)}`,
  );
}

/**
 * Sends a PDF to a group. Uses XMLHttpRequest because `fetch` cannot report upload progress;
 * `onProgress` receives 0 to 100 while the file travels to the server.
 */
export function uploadDocument(
  groupId: string,
  file: File,
  onProgress: (percent: number) => void,
): Promise<ApiResponse<DocumentItem>> {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/rag-infra/upload-documents");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = () => {
      let data: unknown = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        data = null;
      }
      resolve(normalise<ApiResponse<DocumentItem>>(data));
    };
    xhr.onerror = () =>
      resolve(
        failure<ApiResponse<DocumentItem>>(
          apiFailureText("unreachable"),
        ),
      );
    const form = new FormData();
    form.append("group_id", groupId);
    form.append("file", file);
    xhr.send(form);
  });
}
