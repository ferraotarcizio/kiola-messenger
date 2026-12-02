"use client";

import { CardFrame } from "@/components/dashboard/DashboardCards/CardFrame";
import { finiteOrZero } from "@/lib/charts";
import { useLocaleTag } from "@/lib/i18n/I18nProvider";
import { formatNumber } from "@/lib/i18n/format";
import type { NumberCardProps } from "@/types/dashboard-cards";

/**
 * A title with one number under it. The number is formatted for the locale of the page and wraps when it is long.
 *
 * The cards of a row of the grid have the height of the tallest one, so a number card is often
 * taller than it needs. The number therefore takes all the room under the title and sits in the
 * middle of it, both ways, and does not stay stuck to the title.
 */
export function NumberCard({ title, value, className }: NumberCardProps) {
  const tag = useLocaleTag();
  return (
    <CardFrame title={title} className={className} align="center">
      <div className="flex w-full min-w-0 flex-1 items-center justify-center">
        <p className="min-w-0 max-w-full break-words text-metric font-title tabular-nums text-primary">
          {formatNumber(tag, finiteOrZero(value))}
        </p>
      </div>
    </CardFrame>
  );
}
