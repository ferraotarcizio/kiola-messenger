"use client";

import { useEffect } from "react";
import { createPortal } from "react-dom";
import { AlertCircle, AlertTriangle, CheckCircle2, type LucideIcon } from "lucide-react";

export type SnackbarType = "success" | "error" | "warning";

interface SnackbarProps {
  open: boolean;
  message: string;
  type: SnackbarType;
  onClose: () => void;
  /** Time in milliseconds before `onClose` is called automatically. Default: 4000. */
  duration?: number;
}

const TYPE_STYLES: Record<SnackbarType, { classes: string; icon: LucideIcon }> = {
  // Solid backgrounds: the message is centered over page content and must stay readable.
  success: { classes: "border-success/30 bg-green-50 text-success", icon: CheckCircle2 },
  error: { classes: "border-error/30 bg-red-50 text-error", icon: AlertCircle },
  warning: { classes: "border-amber-300 bg-amber-50 text-amber-700", icon: AlertTriangle },
};

/**
 * Reusable snackbar: shows a short message at the center of the screen and
 * calls `onClose` after `duration` ms (or immediately via the close control).
 * Controlled by the caller through `open`.
 */
export function Snackbar({ open, message, type, onClose, duration = 4000 }: SnackbarProps) {
  useEffect(() => {
    if (!open) return;
    const timer = setTimeout(onClose, duration);
    return () => clearTimeout(timer);
  }, [open, message, duration, onClose]);

  if (!open) {
    return null;
  }

  const { classes, icon: Icon } = TYPE_STYLES[type];

  // Full-viewport flex wrapper centers the message horizontally and vertically without
  // relying on transforms. It is rendered in a portal on <body> so no ancestor can
  // change the positioning context. The wrapper ignores clicks; only the message takes them.
  return createPortal(
    <div className="pointer-events-none fixed inset-0 z-[60] flex items-center justify-center px-4">
      <div
        role={type === "error" ? "alert" : "status"}
        className={`pointer-events-auto flex max-w-md items-start gap-2 rounded-lg border px-4 py-3 text-body shadow-lg ${classes}`}
      >
        <Icon className="mt-0.5 h-4 w-4 shrink-0" />
        <span className="flex-1">{message}</span>
      </div>
    </div>,
    document.body,
  );
}
