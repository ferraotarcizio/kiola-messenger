"use client";

import { useCallback, useEffect, useState } from "react";

/**
 * The width in pixels of an element, kept up to date when it is resized.
 *
 * Returns `[ref, width]`. `ref` is a callback ref: pass it as the `ref` of the element to measure.
 * Because it is state-based, the measure starts when the element appears, even if it was not
 * there on the first render (a chart that is empty first and gets its data later).
 *
 * The width is 0 until the first measure, so a chart that needs the real width draws nothing
 * before it knows it. It is rounded down, so a change of a fraction of a pixel does not redraw.
 */
export function useElementWidth<T extends HTMLElement>(): [
  (element: T | null) => void,
  number,
] {
  const [element, setElement] = useState<T | null>(null);
  const [width, setWidth] = useState(0);
  const ref = useCallback((node: T | null) => setElement(node), []);

  useEffect(() => {
    if (!element) return;
    // The observer reports the size once it starts to watch, so there is no separate first read.
    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) setWidth(Math.floor(entry.contentRect.width));
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [element]);

  return [ref, width];
}
