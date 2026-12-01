/** Types of the dashboard cards (see `.kiro/specs/dashboard-cards`). The cards take plain data only. */

/** One bar or one slice. `color` is any CSS colour, applied as given. */
export interface ChartItem {
  value: number;
  color: string;
  name: string;
}

/** One line of the line chart. `values[0]` is January and `values[11]` is December. */
export interface GraphSeries {
  legend: string;
  color: string;
  /** `null`, `undefined` or a missing month leaves a gap in the line. */
  values: ReadonlyArray<number | null | undefined>;
}

interface CardProps {
  /** Added to the classes of the card, so the page that renders it can widen it. */
  className?: string;
}

export interface NumberCardProps extends CardProps {
  title: string;
  value: number;
}

export interface BarCardProps extends CardProps {
  title: string;
  /** At most 8 items; the rest are ignored. */
  items: ReadonlyArray<ChartItem>;
  xLegend: string;
  yLegend: string;
}

export interface CircularCardProps extends CardProps {
  title: string;
  /** Shown in the centre as received, even when it differs from the sum of the items. */
  totalNumber: number;
  /** At most 8 items; the rest are ignored. */
  items: ReadonlyArray<ChartItem>;
}

export interface GraphCardProps extends CardProps {
  title: string;
  /** At most 8 series; the rest are ignored. */
  series: ReadonlyArray<GraphSeries>;
  xLegend: string;
  yLegend: string;
}
