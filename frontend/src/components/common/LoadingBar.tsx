"use client";

import { CheckCircle2, XCircle } from "lucide-react";
import { useDictionary } from "@/lib/i18n/I18nProvider";

export type LoadingBarStatus = "idle" | "active" | "success" | "error";

interface LoadingBarProps {
  status: LoadingBarStatus;
  /** 0 to 100. Leave it out while the progress is not known: the bar then pulses. */
  percent?: number;
  /** Short text above the bar (what is happening, or the error message). */
  label?: string;
}

const FILL_CLASSES: Record<LoadingBarStatus, string> = {
  idle: "bg-neutral-300",
  active: "bg-primary",
  success: "bg-success",
  error: "bg-error",
};

/**
 * Reusable progress bar. It fills while `status` is "active", ends green with a tick on
 * "success" and red with a cross on "error". Exposed to assistive technology as a
 * `progressbar`, with the label as its text.
 */
export function LoadingBar({ status, percent, label }: LoadingBarProps) {
  const dictionary = useDictionary();
  const known = typeof percent === "number";
  const width = status === "success" || status === "error" ? 100 : known ? percent : 100;
  const clamped = Math.min(100, Math.max(0, width));
  const pulsing = status === "active" && !known;

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-start justify-between gap-2 text-body">
        <span
          className={`flex min-w-0 items-start gap-1 break-words ${
            status === "error" ? "text-error" : status === "success" ? "text-success" : "text-secondary"
          }`}
        >
          {status === "success" && <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />}
          {status === "error" && <XCircle className="mt-0.5 h-4 w-4 shrink-0" />}
          <span>{label}</span>
        </span>
        {status === "active" && known && (
          <span className="shrink-0 text-neutral-500">{Math.round(percent)}%</span>
        )}
      </div>
      <div
        role="progressbar"
        aria-label={label ?? dictionary.common.progress}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pulsing ? undefined : Math.round(clamped)}
        aria-valuetext={label}
        className="h-2 w-full overflow-hidden rounded-full bg-neutral-100"
      >
        <div
          className={`h-full rounded-full transition-all duration-500 ease-out ${FILL_CLASSES[status]} ${
            pulsing ? "animate-pulse" : ""
          }`}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}
