"use client";

import type { ReactNode } from "react";
import { GlowBorder, delayFor } from "@/components/dashboard/GlowBorder";
import { useDictionary } from "@/lib/i18n/I18nProvider";

interface CardFrameProps {
  title: string;
  /** Added to the classes of the frame (for example `md:col-span-2` to widen the card). */
  className?: string;
  /** Where the title and the body text start. The number card centres them. */
  align?: "start" | "center";
  children: ReactNode;
}

/**
 * The frame shared by the dashboard cards: a raised white surface with a glowing border that dots
 * run around, the title at the top and the body below. `min-w-0` stops a wide chart from widening
 * its column of the grid.
 *
 * The shadow is tinted with the colour of the brand and the card lifts a little when the pointer
 * is over it (not for people who asked for less motion). The border is a decoration and sits
 * after the content in the markup, so it never gets in the way of what is read.
 */
export function CardFrame({ title, className = "", align = "start", children }: CardFrameProps) {
  const alignment = align === "center" ? "items-center text-center" : "";
  return (
    <div
      className={`relative flex min-w-0 flex-col gap-3 rounded-xl border border-neutral-100 bg-white p-4 shadow-lg shadow-primary/10 transition-all duration-300 hover:-translate-y-0.5 hover:shadow-xl hover:shadow-primary/20 motion-reduce:transition-none motion-reduce:hover:translate-y-0 ${alignment} ${className}`}
    >
      <h2 className="text-title text-secondary">{title}</h2>
      {children}
      <GlowBorder delaySeconds={delayFor(title)} />
    </div>
  );
}

/** What a chart shows when there is nothing to draw. */
export function EmptyChart() {
  const dictionary = useDictionary();
  return (
    <p className="py-6 text-center text-body text-neutral-500">{dictionary.dashboard.charts.noData}</p>
  );
}
