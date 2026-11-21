/** Pure UI helpers for the messaging screens (no React, easy to test). */

import type {
  Broadcast,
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
 * Maps a delivery status to its indicator. SMS has no read receipts, so nothing is "lido":
 * pending/sent = one grey tick, delivered = two green ticks, failed = red alert.
 */
export function deliveryIndicator(
  status: DeliveryStatus | null,
): DeliveryIndicator {
  switch (status) {
    case "delivered":
      return {
        icon: "double-tick",
        label: "Entregue",
        className: "text-success",
      };
    case "failed":
      return { icon: "alert", label: "Falhou", className: "text-error" };
    case "sent":
      return { icon: "tick", label: "Enviada", className: "text-neutral-500" };
    default:
      return { icon: "tick", label: "Pendente", className: "text-neutral-500" };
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
): ConversationBadge {
  if (status === "unsolved") {
    return {
      label: "Por resolver",
      borderClass: "border-2 border-error",
      textClass: "text-error",
    };
  }
  return {
    label: "Resolvida",
    borderClass: "border-2 border-success",
    textClass: "text-success",
  };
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

/** Formats an ISO date-time for the Portuguese UI. */
export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("pt-PT", {
    dateStyle: "short",
    timeStyle: "short",
  });
}
