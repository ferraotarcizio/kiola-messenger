"use client";

import { CardFrame, EmptyChart } from "@/components/dashboard/DashboardCards/CardFrame";
import { chartSummary, cleanValue, limitItems, niceScale } from "@/lib/charts";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import { formatNumber } from "@/lib/i18n/format";
import type { BarCardProps } from "@/types/dashboard-cards";

/** Height of the drawing area of the bars. */
const PLOT_HEIGHT = "h-48";

/**
 * Vertical bars side by side, each with its colour, its value above it and its name below.
 *
 * Made of HTML and CSS (not SVG), so every text keeps its real size. The height of a bar is its
 * value over the top of the scale, and the scale starts at 0 and ends at a round number.
 */
export function BarCard({ title, items, xLegend, yLegend, className }: BarCardProps) {
  const tag = useLocaleTag();
  const dictionary = useDictionary();
  const bars = limitItems(items).map((item) => ({ ...item, value: cleanValue(item.value) }));

  if (bars.length === 0) {
    return (
      <CardFrame title={title} className={className}>
        <EmptyChart />
      </CardFrame>
    );
  }

  const scale = niceScale(
    Math.max(...bars.map((bar) => bar.value)),
    4,
    bars.every((bar) => Number.isInteger(bar.value)),
  );
  const summary = chartSummary(
    title,
    bars.map((bar) => ({ label: bar.name, value: bar.value })),
    tag,
    dictionary.dashboard.charts.noDataSummary,
  );

  return (
    <CardFrame title={title} className={className}>
      <div role="img" aria-label={summary} className="flex gap-2">
        <span className="shrink-0 self-center text-caption text-neutral-500 [writing-mode:vertical-rl] rotate-180">
          {yLegend}
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          {/* The top padding leaves room for the value above the tallest bar. */}
          <div className="flex pt-5">
            <div className={`relative w-12 shrink-0 ${PLOT_HEIGHT}`}>
              {scale.ticks.map((tick) => (
                <span
                  key={tick}
                  className="absolute right-1 translate-y-1/2 text-caption tabular-nums text-neutral-500"
                  style={{ bottom: `${(tick / scale.max) * 100}%` }}
                >
                  {formatNumber(tag, tick)}
                </span>
              ))}
            </div>
            <div className={`relative flex-1 border-b border-l border-neutral-300 ${PLOT_HEIGHT}`}>
              {scale.ticks.map((tick) => (
                <div
                  key={tick}
                  className="absolute inset-x-0 border-t border-neutral-100"
                  style={{ bottom: `${(tick / scale.max) * 100}%` }}
                />
              ))}
              <div className="absolute inset-0 flex items-end gap-1 px-1">
                {bars.map((bar, index) => (
                  // The column has the full height of the plot, so the percentage height of the
                  // bar is a share of the plot, and `justify-end` puts the bar on the axis.
                  <div
                    key={`${index}-${bar.name}`}
                    className="flex h-full min-w-0 flex-1 flex-col justify-end"
                  >
                    <div
                      title={`${bar.name}: ${formatNumber(tag, bar.value)}`}
                      className="relative w-full rounded-t-md"
                      style={{
                        height: `${(bar.value / scale.max) * 100}%`,
                        backgroundColor: bar.color,
                      }}
                    >
                      <span className="absolute bottom-full left-1/2 mb-0.5 -translate-x-1/2 whitespace-nowrap text-caption font-bold tabular-nums text-secondary">
                        {formatNumber(tag, bar.value)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="flex pl-12">
            <div className="flex min-w-0 flex-1 gap-1 px-1">
              {bars.map((bar, index) => (
                <p
                  key={`${index}-${bar.name}`}
                  title={bar.name}
                  className="min-w-0 flex-1 break-words text-center text-caption hyphens-auto text-neutral-700"
                >
                  {bar.name}
                </p>
              ))}
            </div>
          </div>
          <p className="text-center text-caption text-neutral-500">{xLegend}</p>
        </div>
      </div>
    </CardFrame>
  );
}
