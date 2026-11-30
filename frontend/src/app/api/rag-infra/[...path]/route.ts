import { NextRequest, NextResponse } from "next/server";
import { getSessionToken } from "@/lib/auth/getSession";
import { MAX_DOCUMENT_BYTES } from "@/helpers/documents";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

const LOCAL = "rag_infra_proxy";

/** Query parameters forwarded to the backend; anything else is dropped. */
const ALLOWED_QUERY_KEYS = ["page", "page_size", "group_id", "status"];

type RouteContext = { params: Promise<{ path: string[] }> };

function reject(message: string, status: number, local = LOCAL) {
  return NextResponse.json({ success: false, message, local }, { status });
}

/** True when the method and path are one of the routes the dashboard uses. */
function isAllowed(method: string, path: string[]): boolean {
  if (path[0] === "upload-documents") {
    return method === "POST" && path.length === 1;
  }
  if (path[0] === "documents") {
    if (method === "GET") return path.length <= 2;
    if (method === "DELETE") return path.length === 2;
  }
  return false;
}

/**
 * Proxy for `/api/rag-infra/**` -> backend `/rag-infra/**`.
 * The JWT lives in an httpOnly cookie, so it is attached here, server-side.
 * `responses` (the search used by the SMS flow) is deliberately not reachable from the browser.
 * Status code and body of the backend are returned unchanged.
 */
async function forward(request: NextRequest, { params }: RouteContext) {
  const token = await getSessionToken();
  if (!token) return reject("Unauthorised access.", 401);

  const { path } = await params;
  if (!path?.length || !isAllowed(request.method, path)) {
    return reject("Not found.", 404);
  }

  const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
  let body: FormData | undefined;

  if (path[0] === "upload-documents") {
    const local = "upload_documents";
    let incoming: FormData;
    try {
      incoming = await request.formData();
    } catch {
      return reject("Invalid request. Check the data and try again.", 400, local);
    }
    const groupId = incoming.get("group_id");
    const file = incoming.get("file");
    if (typeof groupId !== "string" || !(file instanceof File)) {
      return reject("Invalid request. Check the data and try again.", 400, local);
    }
    if (file.size > MAX_DOCUMENT_BYTES) {
      return reject("The file exceeds the 3 MB limit!", 200, local);
    }
    // Only the two known fields are forwarded. The multipart boundary is set by fetch.
    body = new FormData();
    body.append("group_id", groupId);
    body.append("file", file, file.name);
  }

  const query = new URLSearchParams();
  for (const key of ALLOWED_QUERY_KEYS) {
    for (const value of request.nextUrl.searchParams.getAll(key)) {
      if (value !== "") query.append(key, value);
    }
  }
  const target = `${API_BASE_URL}/rag-infra/${path.map(encodeURIComponent).join("/")}`;

  try {
    const backendResponse = await fetch(
      query.size ? `${target}?${query}` : target,
      { method: request.method, headers, body, cache: "no-store" },
    );
    const data = await backendResponse.json();
    return NextResponse.json(data, { status: backendResponse.status });
  } catch {
    return reject("The service is unavailable. Try again later.", 502);
  }
}

export const GET = forward;
export const POST = forward;
export const DELETE = forward;
