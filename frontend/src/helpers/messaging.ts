/** Pure UI helpers for the messaging screens (no React, easy to test). */

import type { Dictionary } from "@/lib/i18n/dictionaries";
import type {
  Broadcast,
  Contact,
  ConversationStatus,
  DeliveryStatus,
} from "@/types/messaging";

export interface DeliveryIndicator {
  /** Which icon to draw: one tick, two ticks or an alert. */
  icon: "tick" | "double-tick" | "alert";
  /** Accessible label, also shown as tooltip. */
  label: string;
  /** Tailwind text colour class. */
  className: string;
}

/**
 * Maps a delivery status to its indicator. SMS has no read receipts, so nothing is "read":
 * pending/sent = one grey tick, delivered = two green ticks, failed = red alert.
 */
export function deliveryIndicator(
  status: DeliveryStatus | null,
  dictionary: Dictionary,
): DeliveryIndicator {
  const labels = dictionary.messages.delivery;
  switch (status) {
    case "delivered":
      return {
        icon: "double-tick",
        label: labels.delivered,
        className: "text-success",
      };
    case "failed":
      return { icon: "alert", label: labels.failed, className: "text-error" };
    case "sent":
      return {
        icon: "tick",
        label: labels.sent,
        className: "text-neutral-500",
      };
    default:
      return {
        icon: "tick",
        label: labels.pending,
        className: "text-neutral-500",
      };
  }
}

export interface ConversationBadge {
  /** Text label, so colour is never the only signal. */
  label: string;
  /** Tailwind border classes of the conversation card. */
  borderClass: string;
  /** Tailwind text colour class of the label. */
  textClass: string;
}

/** Maps a conversation status to its card outline and text label. */
export function conversationBadge(
  status: ConversationStatus,
  dictionary: Dictionary,
): ConversationBadge {
  const labels = dictionary.messages.conversation;
  if (status === "unsolved") {
    return {
      label: labels.unsolved,
      borderClass: "border-2 border-error",
      textClass: "text-error",
    };
  }
  return {
    label: labels.solved,
    borderClass: "border-2 border-success",
    textClass: "text-success",
  };
}

/**
 * Status text of a contact: opted out (STOP), inactive, removed from the group, or active.
 * `memberActive` is the membership state, only known when listing the members of a group.
 */
export function contactStateLabel(
  contact: Pick<Contact, "opted_out_at" | "is_active">,
  dictionary: Dictionary,
  memberActive?: boolean,
): string {
  if (contact.opted_out_at) return dictionary.contacts.state.optedOut;
  if (!contact.is_active) return dictionary.common.inactive;
  if (memberActive === false) return dictionary.contacts.state.removedFromGroup;
  return dictionary.common.active;
}

/** Recipients of a broadcast that are neither delivered nor failed (pending or sent). */
export function pendingCount(
  broadcast: Pick<
    Broadcast,
    "recipient_count" | "delivered_count" | "failed_count"
  >,
): number {
  return Math.max(
    0,
    broadcast.recipient_count -
      broadcast.delivered_count -
      broadcast.failed_count,
  );
}

/** "Name" + phone, or just the phone when the contact has no name. */
export function contactTitle(name: string | null, phone: string): string {
  return name ? `${name} · ${phone}` : phone;
}
