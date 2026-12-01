import { CardFrame } from "@/components/dashboard/DashboardCards/CardFrame";
import { finiteOrZero, formatNumber } from "@/lib/charts";
import type { NumberCardProps } from "@/types/dashboard-cards";

/**
 * A title with one number under it. The number is formatted for pt-PT and wraps when it is long.
 *
 * The cards of a row of the grid have the height of the tallest one, so a number card is often
 * taller than it needs. The number therefore takes all the room under the title and sits in the
 * middle of it, both ways, and does not stay stuck to the title.
 */
export function NumberCard({ title, value, className }: NumberCardProps) {
  return (
    <CardFrame title={title} className={className} align="center">
      <div className="flex w-full min-w-0 flex-1 items-center justify-center">
        <p className="min-w-0 max-w-full break-words text-metric font-bold tabular-nums text-primary">
          {formatNumber(finiteOrZero(value))}
        </p>
      </div>
    </CardFrame>
  );
}
