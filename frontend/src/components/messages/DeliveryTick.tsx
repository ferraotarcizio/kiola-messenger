"use client";

import { AlertCircle, Check, CheckCheck } from "lucide-react";
import { deliveryIndicator } from "@/helpers/messaging";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { DeliveryStatus } from "@/types/messaging";

interface DeliveryTickProps {
  status: DeliveryStatus | null;
  /** Failure reason, shown as tooltip. */
  error?: string | null;
  /** Hides the text next to the icon (e.g. inside a chat bubble). */
  compact?: boolean;
}

/**
 * Delivery indicator of one message: one grey tick (pending/sent), two green ticks
 * (delivered) or a red alert (failed). SMS has no read receipts, so nothing is "read".
 */
export function DeliveryTick({ status, error, compact = false }: DeliveryTickProps) {
  const dictionary = useDictionary();
  const indicator = deliveryIndicator(status, dictionary);
  const Icon =
    indicator.icon === "double-tick" ? CheckCheck : indicator.icon === "alert" ? AlertCircle : Check;

  return (
    <span title={error ?? indicator.label} className={`inline-flex items-center gap-1 ${indicator.className}`}>
      <Icon className="h-4 w-4" aria-label={indicator.label} />
      {!compact && <span className="text-body">{indicator.label}</span>}
    </span>
  );
}
