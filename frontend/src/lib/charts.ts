/**
 * Pure functions behind the dashboard cards: the scale of an axis, the slices of a doughnut and
 * the text of a number. They hold the sums that can go wrong, apart from React, so they are easy
 * to read and to test (see `.kiro/specs/dashboard-cards`).
 */

export const MAX_CHART_ITEMS = 8;

/** The twelve months of the line chart, in Portuguese. `values[0]` of a series is `Jan`. */
export const MONTH_LABELS = [
  "Jan",
  "Fev",
  "Mar",
  "Abr",
  "Mai",
  "Jun",
  "Jul",
  "Ago",
  "Set",
  "Out",
  "Nov",
  "Dez",
] as const;

/** A value that can be drawn: a finite number that is not negative. Anything else counts as 0. */
export function cleanValue(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? value : 0;
}

/** A number that is shown as it is (it may be negative). A value that is not finite is 0. */
export function finiteOrZero(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

/** The first `max` elements. The cards ignore the rest, so a legend cannot grow without limit. */
export function limitItems<T>(list: ReadonlyArray<T>, max: number = MAX_CHART_ITEMS): T[] {
  return list.slice(0, max);
}

export interface NiceScale {
  /** The top of the axis: a round number at or above the largest value. */
  max: number;
  /** The values of the guide lines, from 0 to `max`. */
  ticks: number[];
}

/**
 * The scale of a vertical axis that starts at 0.
 *
 * The step is 1, 2 or 5 times a power of ten, the smallest one that gives at most `wantedTicks`
 * intervals, and `max` is the first multiple of the step at or above `maxValue`. With
 * `integersOnly` the step is never below 1, so counts do not get labels such as 1.5.
 * Without any value above 0 the axis is 0 to 1.
 */
export function niceScale(
  maxValue: number,
  wantedTicks: number = 4,
  integersOnly: boolean = false,
): NiceScale {
  if (!Number.isFinite(maxValue) || maxValue <= 0) {
    return { max: 1, ticks: [0, 1] };
  }
  const raw = maxValue / Math.max(1, wantedTicks);
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const factor = [1, 2, 5, 10].find((candidate) => candidate * magnitude >= raw - 1e-12) ?? 10;
  let step = factor * magnitude;
  if (integersOnly) step = Math.max(1, Math.ceil(step));
  // The small subtraction keeps 0.3 / 0.1 (which is 3.0000000000000004) from asking for 4 steps.
  const steps = Math.max(1, Math.ceil(maxValue / step - 1e-9));
  const ticks = Array.from({ length: steps + 1 }, (_, index) => round(index * step));
  return { max: ticks[ticks.length - 1], ticks };
}

export interface DonutSegment {
  /** Where the slice starts, as a fraction of the circumference (0 is the top). */
  start: number;
  /** How much of the circumference the slice takes, from 0 to 1. */
  length: number;
}

/**
 * The slices of a doughnut: each value takes `value / sum` of the circumference, in the order
 * received, each starting where the previous one ended. A sum of 0 gives no slices.
 */
export function donutSegments(values: ReadonlyArray<number>): DonutSegment[] {
  const sum = values.reduce((total, value) => total + value, 0);
  if (sum <= 0) return [];
  let start = 0;
  return values.map((value) => {
    const length = value / sum;
    const segment = { start, length };
    start += length;
    return segment;
  });
}

/**
 * The share of each value in whole percent, and the shares add up to 100 (largest remainder):
 * every share is rounded down, then the shares with the biggest remainders get the missing
 * points. A sum of 0 gives all zeros.
 */
export function percentages(values: ReadonlyArray<number>): number[] {
  const sum = values.reduce((total, value) => total + value, 0);
  if (sum <= 0) return values.map(() => 0);
  const exact = values.map((value) => (value / sum) * 100);
  const result = exact.map(Math.floor);
  const missing = 100 - result.reduce((total, value) => total + value, 0);
  const byRemainder = exact
    .map((value, index) => ({ index, remainder: value - Math.floor(value) }))
    .sort((a, b) => b.remainder - a.remainder || a.index - b.index);
  for (let position = 0; position < missing; position += 1) {
    result[byRemainder[position].index] += 1;
  }
  return result;
}

const NUMBER_FORMAT = new Intl.NumberFormat("pt-PT");

/** A number for the user, in the pt-PT format (12 345 and 1,5). */
export function formatNumber(value: number): string {
  return NUMBER_FORMAT.format(value);
}

export interface SummaryEntry {
  label: string;
  value: number;
}

/** The text alternative of a chart: its title and every name with its value. */
export function chartSummary(title: string, entries: ReadonlyArray<SummaryEntry>): string {
  if (entries.length === 0) return `${title}: sem dados`;
  return `${title}: ${entries.map((entry) => `${entry.label} ${formatNumber(entry.value)}`).join("; ")}`;
}

/** Removes the noise of floating point sums (0.30000000000000004 becomes 0.3). */
function round(value: number): number {
  return Number(value.toFixed(10));
}
