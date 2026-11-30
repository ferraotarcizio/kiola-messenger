/** Shared types for the messaging module (mirrors backend `app/modules/messaging/schemas.py`). */

import type { Pagination } from "@/types/pagination";

export type GroupStatus = "active" | "inactive";
export type ConversationStatus = "solved" | "unsolved";
export type DeliveryStatus = "pending" | "sent" | "delivered" | "failed";
export type MessageDirection = "inbound" | "outbound";
export type SenderType = "contact" | "person" | "ai";

/** Standard Kiola envelope with one `data` object. */
export interface ApiResponse<T> {
  success: boolean;
  message: string;
  local: string;
  data: T | null;
}

/** Standard Kiola envelope with one page of `data`. */
export interface ListResponse<T> {
  success: boolean;
  message: string;
  local: string;
  data: T[] | null;
  pagination: Pagination | null;
}

export interface Group {
  id: string;
  name: string;
  description: string | null;
  status: GroupStatus;
  member_count: number | null;
  created_at: string;
}

export interface Contact {
  id: string;
  phone: string;
  full_name: string | null;
  notes: string | null;
  is_active: boolean;
  opted_out_at: string | null;
  created_at: string;
}

export interface GroupMember {
  contact: Contact;
  is_active: boolean;
  joined_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  direction: MessageDirection;
  sender_type: SenderType;
  sender_user_id: string | null;
  sender_name: string;
  contact_name: string | null;
  contact_phone: string;
  body: string;
  broadcast_id: string | null;
  provider_message_id: string | null;
  delivery_status: DeliveryStatus | null;
  error: string | null;
  created_at: string;
}

export interface Conversation {
  id: string;
  status: ConversationStatus;
  group_id: string;
  group_name: string;
  contact: Contact;
  assigned_user_id: string | null;
  last_message_at: string;
  last_message_preview: string | null;
  /** Why the AI handed the conversation to a person (absent or null when it did not). */
  escalation_note?: string | null;
}

export interface ConversationDetail extends Conversation {
  assigned_user_name: string | null;
  messages: Message[];
}

export interface Broadcast {
  id: string;
  group_id: string;
  group_name: string;
  body: string;
  sent_by: string;
  sender_name: string;
  recipient_count: number;
  sent_count: number;
  delivered_count: number;
  failed_count: number;
  created_at: string;
}

/** One broadcast plus one page of its recipient messages. */
export interface BroadcastDetailResponse {
  success: boolean;
  message: string;
  local: string;
  data: Broadcast | null;
  messages: Message[] | null;
  pagination: Pagination | null;
}

export interface ContactBulkRow {
  phone: string;
  full_name?: string | null;
  notes?: string | null;
}

export interface ContactBulkResult {
  /** Position of the row in the request. */
  index: number;
  status: "created" | "duplicate" | "invalid";
  contact_id: string | null;
  message: string | null;
}

// ---------------------------------------------------------------- test kit

/** A virtual phone and the Test Kit contact it is bound to (`001`, `002` or `003`). */
export interface DeviceInfo {
  id: string;
  contact_name: string | null;
  phone: string;
}

/** Result of ensuring the Test Kit (backend `TestKitData`). */
export interface TestKit {
  group_test_id: string;
  group_test_2_id: string;
  devices: DeviceInfo[];
}

/** A message as shown on a virtual phone. */
export interface DeviceMessage {
  id: string;
  direction: MessageDirection;
  body: string;
  created_at: string;
}

/** One conversation (contact and group) as seen on a virtual phone. */
export interface DeviceThread {
  conversation_id: string;
  group_name: string;
  sender_address: string;
  messages: DeviceMessage[];
}

/** Payload of the device endpoint (backend `DeviceViewData`). */
export interface DeviceViewData {
  device: DeviceInfo;
  threads: DeviceThread[];
}
