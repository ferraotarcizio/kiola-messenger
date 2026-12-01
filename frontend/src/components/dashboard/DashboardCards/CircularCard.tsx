import { CardFrame, EmptyChart } from "@/components/dashboard/DashboardCards/CardFrame";
import {
  chartSummary,
  cleanValue,
  donutSegments,
  finiteOrZero,
  formatNumber,
  limitItems,
  percentages,
} from "@/lib/charts";
import type { CircularCardProps } from "@/types/dashboard-cards";

// The ring is drawn in a 100 x 100 box. A circle of radius 40 with a stroke of 16 covers the
// radii from 32 to 48, and its circumference is the length that the slices divide.
const RADIUS = 40;
const STROKE_WIDTH = 16;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/**
 * A doughnut: each item takes `value / sum of the values` of the ring, in the order received,
 * from the top and clockwise. `totalNumber` is shown in the centre as received, because the
 * total may count something other than the listed parts. A legend gives the name, the value and
 * the percentage of every item.
 */
export function CircularCard({ title, totalNumber, items, className }: CircularCardProps) {
  const slices = limitItems(items).map((item) => ({ ...item, value: cleanValue(item.value) }));

  if (slices.length === 0) {
    return (
      <CardFrame title={title} className={className}>
        <EmptyChart />
      </CardFrame>
    );
  }

  const values = slices.map((slice) => slice.value);
  const segments = donutSegments(values);
  const shares = percentages(values);
  const summary = `${chartSummary(
    title,
    slices.map((slice) => ({ label: slice.name, value: slice.value })),
  )}. Total ${formatNumber(finiteOrZero(totalNumber))}`;

  return (
    <CardFrame title={title} className={className}>
      <div className="flex flex-col items-center gap-4">
        <div role="img" aria-label={summary} className="relative aspect-square w-full max-w-56">
          {/* Turned a quarter back so that the first slice starts at the top. */}
          <svg viewBox="0 0 100 100" className="size-full -rotate-90" aria-hidden="true">
            {segments.length === 0 ? (
              <circle
                cx="50"
                cy="50"
                r={RADIUS}
                fill="none"
                strokeWidth={STROKE_WIDTH}
                className="stroke-neutral-100"
              />
            ) : (
              slices.map((slice, index) =>
                segments[index].length === 0 ? null : (
                  <circle
                    key={`${index}-${slice.name}`}
                    cx="50"
                    cy="50"
                    r={RADIUS}
                    fill="none"
                    stroke={slice.color}
                    strokeWidth={STROKE_WIDTH}
                    strokeDasharray={`${segments[index].length * CIRCUMFERENCE} ${CIRCUMFERENCE}`}
                    strokeDashoffset={-segments[index].start * CIRCUMFERENCE}
                  />
                ),
              )
            )}
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center px-[18%] text-center">
            <span className="max-w-full break-words text-metric font-bold tabular-nums text-secondary">
              {formatNumber(finiteOrZero(totalNumber))}
            </span>
            <span className="text-caption text-neutral-500">Total</span>
          </div>
        </div>
        <ul className="flex w-full flex-col gap-1.5">
          {slices.map((slice, index) => (
            <li key={`${index}-${slice.name}`} className="flex items-center gap-2 text-caption">
              <span
                className="size-3 shrink-0 rounded-sm"
                style={{ backgroundColor: slice.color }}
                aria-hidden="true"
              />
              <span className="min-w-0 flex-1 truncate text-neutral-700" title={slice.name}>
                {slice.name}
              </span>
              <span className="shrink-0 font-bold text-secondary">{formatNumber(slice.value)}</span>
              <span className="w-12 shrink-0 text-right tabular-nums text-neutral-500">
              {shares[index]}%
            </span>
            </li>
          ))}
        </ul>
      </div>
    </CardFrame>
  );
}
