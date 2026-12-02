"use client";

import { CardFrame, EmptyChart } from "@/components/dashboard/DashboardCards/CardFrame";
import { useElementWidth } from "@/hooks/useElementWidth";
import { MONTHS_PER_YEAR, cleanValue, limitItems, niceScale } from "@/lib/charts";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import { formatNumber } from "@/lib/i18n/format";
import type { GraphCardProps, GraphSeries } from "@/types/dashboard-cards";

// Space around the plot, in pixels, for the values at the left and the months at the bottom.
const MARGIN = { top: 12, right: 12, bottom: 34, left: 58 };
const MIN_HEIGHT = 200;
const MAX_HEIGHT = 320;
const HEIGHT_RATIO = 0.55;
// Below this width per month, only every second month is named (the points stay).
const MIN_MONTH_WIDTH = 42;
const POINT_RADIUS = 3.5;

interface Point {
  month: number;
  value: number;
}

/** The value of each month of a series: `null` for a gap (no value), otherwise a clean number. */
function monthlyValues(series: GraphSeries): Array<number | null> {
  return Array.from({ length: MONTHS_PER_YEAR }, (_, month) => {
    const value = series.values[month];
    return value === null || value === undefined ? null : cleanValue(value);
  });
}

/** The points of a series as runs of consecutive months, so that a missing month leaves a gap. */
function runsOf(values: Array<number | null>): Point[][] {
  const runs: Point[][] = [];
  let current: Point[] = [];
  values.forEach((value, month) => {
    if (value === null) {
      if (current.length > 0) runs.push(current);
      current = [];
    } else {
      current.push({ month, value });
    }
  });
  if (current.length > 0) runs.push(current);
  return runs;
}

/**
 * A line chart of the twelve months, with one line per series.
 *
 * It needs the real width of the card, so that the text keeps its size and the months can be
 * thinned out on a narrow card. It draws nothing until the width is known.
 */
export function GraphCard({ title, series, xLegend, yLegend, className }: GraphCardProps) {
  const tag = useLocaleTag();
  const months = useDictionary().common.months;
  const [areaRef, width] = useElementWidth<HTMLDivElement>();

  const lines = limitItems(series).map((item) => ({ ...item, months: monthlyValues(item) }));
  const allValues = lines.flatMap((line) => line.months).filter((value) => value !== null);

  if (lines.length === 0 || allValues.length === 0) {
    return (
      <CardFrame title={title} className={className}>
        <EmptyChart />
      </CardFrame>
    );
  }

  const scale = niceScale(Math.max(...allValues), 4, allValues.every(Number.isInteger));
  const height = Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, Math.round(width * HEIGHT_RATIO)));
  const plotLeft = MARGIN.left;
  const plotRight = width - MARGIN.right;
  const plotTop = MARGIN.top;
  const plotBottom = height - MARGIN.bottom;
  const plotWidth = Math.max(0, plotRight - plotLeft);
  const plotHeight = plotBottom - plotTop;
  const monthWidth = plotWidth / MONTHS_PER_YEAR;
  const labelEvery = monthWidth < MIN_MONTH_WIDTH ? 2 : 1;

  const xOf = (month: number) => plotLeft + (month + 0.5) * monthWidth;
  const yOf = (value: number) => plotTop + plotHeight * (1 - value / scale.max);

  const summary = `${title}: ${lines
    .map((line) => {
      const named = line.months
        .map((value, month) => (value === null ? null : `${months[month]} ${formatNumber(tag, value)}`))
        .filter((text) => text !== null);
      return `${line.legend} (${named.join(", ")})`;
    })
    .join("; ")}`;

  return (
    <CardFrame title={title} className={className}>
      <div className="flex gap-2">
        <span className="shrink-0 self-center text-caption text-neutral-500 [writing-mode:vertical-rl] rotate-180">
          {yLegend}
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div ref={areaRef} className="w-full min-w-0" style={{ minHeight: MIN_HEIGHT }}>
            {width > 0 && (
              <svg
                role="img"
                aria-label={summary}
                width={width}
                height={height}
                viewBox={`0 0 ${width} ${height}`}
              >
                {scale.ticks.map((tick) => (
                  <g key={tick}>
                    <line
                      x1={plotLeft}
                      x2={plotRight}
                      y1={yOf(tick)}
                      y2={yOf(tick)}
                      className="stroke-neutral-100"
                    />
                    <text
                      x={plotLeft - 6}
                      y={yOf(tick)}
                      textAnchor="end"
                      dominantBaseline="middle"
                      className="fill-neutral-500 text-caption tabular-nums"
                    >
                      {formatNumber(tag, tick)}
                    </text>
                  </g>
                ))}
                <line
                  x1={plotLeft}
                  x2={plotRight}
                  y1={plotBottom}
                  y2={plotBottom}
                  className="stroke-neutral-300"
                />
                <line
                  x1={plotLeft}
                  x2={plotLeft}
                  y1={plotTop}
                  y2={plotBottom}
                  className="stroke-neutral-300"
                />
                {months.map((label, month) =>
                  month % labelEvery === 0 ? (
                    <text
                      key={label}
                      x={xOf(month)}
                      y={plotBottom + 22}
                      textAnchor="middle"
                      className="fill-neutral-700 text-caption"
                    >
                      {label}
                    </text>
                  ) : null,
                )}
                {lines.map((line, index) => (
                  <g key={`${index}-${line.legend}`}>
                    {runsOf(line.months).map((run) => (
                      <path
                        key={run[0].month}
                        d={run
                          .map(
                            (point, position) =>
                              `${position === 0 ? "M" : "L"}${xOf(point.month)} ${yOf(point.value)}`,
                          )
                          .join(" ")}
                        fill="none"
                        stroke={line.color}
                        strokeWidth={2}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    ))}
                    {line.months.map((value, month) =>
                      value === null ? null : (
                        <circle
                          key={month}
                          cx={xOf(month)}
                          cy={yOf(value)}
                          r={POINT_RADIUS}
                          fill={line.color}
                          stroke="white"
                          strokeWidth={1.5}
                        >
                          <title>{`${line.legend} - ${months[month]}: ${formatNumber(tag, value)}`}</title>
                        </circle>
                      ),
                    )}
                  </g>
                ))}
              </svg>
            )}
          </div>
          <p className="text-center text-caption text-neutral-500">{xLegend}</p>
          <ul className="mt-1 flex flex-wrap justify-center gap-x-4 gap-y-1">
            {lines.map((line, index) => (
              <li key={`${index}-${line.legend}`} className="flex items-center gap-2 text-caption">
                <span
                  className="h-1 w-4 shrink-0 rounded-full"
                  style={{ backgroundColor: line.color }}
                  aria-hidden="true"
                />
                <span className="text-neutral-700">{line.legend}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </CardFrame>
  );
}
