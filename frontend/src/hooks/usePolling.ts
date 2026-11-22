"use client";

import { useEffect, useRef } from "react";

/**
 * Calls `callback` every `intervalMs` while `active` is true.
 *
 * - The latest `callback` is always used (kept in a ref), so changing it does
 *   not restart the timer.
 * - A tick is skipped while the previous call is still pending or while the
 *   tab is hidden, so calls never overlap.
 * - There is no call on mount (callers load their data first). When the tab
 *   becomes visible again, one tick runs immediately to catch up.
 * - The timer and the listener are removed on unmount or when `active`
 *   becomes false.
 */
export function usePolling(
  callback: () => void | Promise<void>,
  intervalMs = 3000,
  active = true,
): void {
  const callbackRef = useRef(callback);
  const pendingRef = useRef(false);

  // Keep the ref pointing at the latest callback after every render.
  useEffect(() => {
    callbackRef.current = callback;
  });

  useEffect(() => {
    if (!active) return;

    let cancelled = false;

    async function tick() {
      if (cancelled || pendingRef.current || document.hidden) return;
      pendingRef.current = true;
      try {
        await callbackRef.current();
      } catch {
        // A failed poll must not stop the next ones; the callback reports errors.
      } finally {
        pendingRef.current = false;
      }
    }

    function handleVisibilityChange() {
      if (!document.hidden) void tick();
    }

    const timer = setInterval(() => void tick(), intervalMs);
    document.addEventListener("visibilitychange", handleVisibilityChange);

    return () => {
      cancelled = true;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [intervalMs, active]);
}
