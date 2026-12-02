import { apiFailureText } from "@/lib/i18n/apiTexts";
import type {
  ApiResponse,
  Broadcast,
  BroadcastDetailResponse,
  Contact,
  ContactBulkResult,
  ContactBulkRow,
  Conversation,
  ConversationDetail,
  ConversationStatus,
  DeviceMessage,
  DeviceViewData,
  Group,
  GroupMember,
  GroupStatus,
  ListResponse,
  Message,
  TestKit,
} from "@/types/messaging";

const LOCAL = "messaging";

/**
 * Calls the Next.js proxy `/api/messaging/{path}` (it attaches the JWT server-side).
 * Responses without the Kiola envelope (FastAPI 422, or the 401 `detail` wrapper)
 * are normalised to `success = false`, so callers always get a message.
 */
async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const response = await fetch(`/api/messaging/${path}`, {
    method,
    headers:
      body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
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
      messages: null,
    } as T;
  }

  return data as T;
}

/** Builds a query string from the defined, non-empty values. */
function query(
  params: Record<string, string | number | boolean | undefined | null>,
): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "")
      search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

// ---------------------------------------------------------------- groups

export function listGroups(
  page: number,
  status?: GroupStatus,
  pageSize?: number,
) {
  return request<ListResponse<Group>>(
    "GET",
    `groups${query({ page, status, page_size: pageSize })}`,
  );
}

export function getGroup(groupId: string) {
  return request<ApiResponse<Group>>("GET", `groups/${groupId}`);
}

export function createGroup(payload: {
  name: string;
  description: string | null;
}) {
  return request<ApiResponse<Group>>("POST", "groups", payload);
}

export function updateGroup(
  groupId: string,
  payload: { name: string; description: string | null },
) {
  return request<ApiResponse<Group>>("PATCH", `groups/${groupId}`, payload);
}

export function deactivateGroup(groupId: string) {
  return request<ApiResponse<Group>>("PATCH", `groups/${groupId}/deactivate`);
}

export function reactivateGroup(groupId: string) {
  return request<ApiResponse<Group>>("PATCH", `groups/${groupId}/reactivate`);
}

export function listGroupMembers(
  groupId: string,
  page: number,
  pageSize?: number,
) {
  return request<ListResponse<GroupMember>>(
    "GET",
    `groups/${groupId}/members${query({ page, page_size: pageSize })}`,
  );
}

/** Adds existing contacts to an active group (all or nothing). */
export function addGroupMembers(groupId: string, contactIds: string[]) {
  return request<{ success: boolean; message: string; local: string }>(
    "POST",
    `groups/${groupId}/members`,
    { contact_ids: contactIds },
  );
}

export function removeGroupMember(groupId: string, contactId: string) {
  return request<{ success: boolean; message: string; local: string }>(
    "DELETE",
    `groups/${groupId}/members/${contactId}`,
  );
}

// ---------------------------------------------------------------- contacts

export function listContacts(page: number, filters: { search?: string } = {}) {
  return request<ListResponse<Contact>>(
    "GET",
    `contacts${query({ page, search: filters.search })}`,
  );
}

/** Creates many contacts at once (they are not added to any group). */
export function createContactsBulk(rows: ContactBulkRow[]) {
  return request<ListResponse<ContactBulkResult>>("POST", "contacts/bulk", {
    rows,
  });
}

// ---------------------------------------------------------------- broadcasts

export function listBroadcasts(groupId: string, page: number) {
  return request<ListResponse<Broadcast>>(
    "GET",
    `broadcasts${query({ group_id: groupId, page })}`,
  );
}

export function createBroadcast(groupId: string, body: string) {
  return request<ApiResponse<Broadcast>>("POST", "broadcasts", {
    group_id: groupId,
    body,
  });
}

export function getBroadcast(broadcastId: string, page: number) {
  return request<BroadcastDetailResponse>(
    "GET",
    `broadcasts/${broadcastId}${query({ page })}`,
  );
}

// ---------------------------------------------------------------- conversations

export function listConversations(page: number, status?: ConversationStatus) {
  return request<ListResponse<Conversation>>(
    "GET",
    `conversations${query({ page, status })}`,
  );
}

export function getConversation(conversationId: string) {
  return request<ApiResponse<ConversationDetail>>(
    "GET",
    `conversations/${conversationId}`,
  );
}

export function setConversationStatus(
  conversationId: string,
  status: ConversationStatus,
) {
  return request<ApiResponse<Conversation>>(
    "PATCH",
    `conversations/${conversationId}/status`,
    {
      status,
    },
  );
}

export function replyToConversation(conversationId: string, body: string) {
  return request<ApiResponse<Message>>(
    "POST",
    `conversations/${conversationId}/messages`,
    {
      body,
    },
  );
}

// ---------------------------------------------------------------- test kit

/** Creates (or adopts) the Test Kit groups and contacts of the institution. */
export function ensureTestKit() {
  return request<ApiResponse<TestKit>>("POST", "test-kit/ensure");
}

/** Threads of one virtual phone (`001`, `002` or `003`). */
export function getTestKitDevice(deviceId: string) {
  return request<ApiResponse<DeviceViewData>>(
    "GET",
    `test-kit/devices/${encodeURIComponent(deviceId)}`,
  );
}

/** Sends a reply typed on a virtual phone to the group that owns `senderAddress`. */
export function replyFromDevice(
  deviceId: string,
  senderAddress: string,
  body: string,
) {
  return request<ApiResponse<DeviceMessage>>(
    "POST",
    `test-kit/devices/${encodeURIComponent(deviceId)}/reply`,
    { sender_address: senderAddress, body },
  );
}
