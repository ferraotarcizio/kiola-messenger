# Design Document

## Overview

Pure presentation. Four cards and one container, with no network and no state beyond the width of the card. Charts are drawn with HTML, CSS and SVG, because the cards are few and simple, and drawing them ourselves keeps the bundle small and the text crisp. The sums that decide the geometry sit in one file of pure functions, so they are easy to read and to check.

```text
components/dashboard/
  NavigationBar.tsx            (renamed from DashboardMenu.tsx)
  DashboardCards.tsx           (container)
  DashboardCards/
    CardFrame.tsx              (frame shared by the four cards)
    NumberCard.tsx
    BarCard.tsx
    CircularCard.tsx
    GraphCard.tsx
lib/charts.ts                  (pure functions)
hooks/useElementWidth.ts       (width of an element, for the GraphCard)
types/dashboard-cards.ts       (props and shared types)
app/globals.css                (two new font tokens)
```

File names are PascalCase like the other components. Hooks and `lib` files are camelCase like the existing ones. Nothing renders the cards yet.

## Container

`DashboardCards` renders `<section aria-label={ariaLabel}>` (or a `div` without a label) with these classes:

- width: `w-[99.6%] mx-[0.2%] md:mx-auto md:w-[85%] lg:w-[60%]`;
- grid: `grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4`.

Tailwind 4 breakpoints are `md` = 768 px and `lg` = 1024 px, which are the limits of the requirement. The container sits in the `main` of the dashboard layout (`flex flex-col items-center px-6`), so the percentages are those of the content box of `main`. The cards are the grid items. Each card puts its `className` after its own classes, so a page can add `md:col-span-2 lg:col-span-4`.

## Card frame

`CardFrame({ title, className, children })` renders a block with `relative rounded-xl border border-neutral-100 bg-white p-4`, a raised shadow tinted with the brand colour (`shadow-lg shadow-primary/10`, and `hover:-translate-y-0.5 hover:shadow-xl hover:shadow-primary/20` with a transition, switched off by `motion-reduce`), the title in `text-title font-bold text-secondary` (a `figcaption` is not used, so that the title stays above the body) and the body below. It adds `min-w-0` so that a wide chart cannot widen its grid column. The last child is the `GlowBorder`.

## Typography

The font sizes are tokens in `globals.css`: `text-title` 1.25 rem, `text-body` and `text-button` 1.0625 rem, `text-caption` 0.9375 rem and `text-metric` 2.75 rem, each with its line height. A token is the one place where a size is decided, so everything that uses a token grows together. Text that does not use a token (the navigation bar, the footer, some form fields use `text-sm` and `text-base`) does not change.

`layout.tsx` loads Inter (body) and Noto Serif Display (headings) with `next/font/google` as variable fonts, so no weight is listed, and gives them the CSS variables `--font-inter` and `--font-noto-serif-display`. `globals.css` sets the body font to `var(--font-inter)`, maps Tailwind's `font-sans` and `font-display` to the two variables, and has one rule in `@layer base` that gives `h1` to `h4` the display serif. Titles are therefore the same on every page without a class on each one.

The numbers of the cards use `tabular-nums`, so the digits have the same width and a column of values lines up. SVG text inherits the body font.

Noto Serif Display has thin strokes designed for large sizes, and a card title is only 1.25 rem. The titles are bold, which thickens them. If they look too thin on a screen of low density, the options are a serif with an optical size axis, such as Fraunces or Source Serif 4, which thickens its strokes at small sizes by itself. Changing it is one import in `layout.tsx` and the two names of the variable.

The charts leave room for the larger text: the column of values of the `BarCard` is `w-12`, the left margin of the `GraphCard` is 58 px and its bottom margin 34 px, and a month label needs 42 px.

## Glowing border (`components/dashboard/GlowBorder.tsx`)

A decoration drawn over the border of the card, in one `svg` (`absolute inset-0 size-full overflow-visible`, `pointer-events-none`, `aria-hidden`, with the attribute `data-glow-border` so that tests can tell it from a chart).

- Three `rect` with the same geometry: `x=0 y=0 width=100% height=100% rx=12` (the 12 px of `rounded-xl`) and `pathLength=100`. With `pathLength` the dash pattern is a share of the perimeter, so it means the same on a small card and on a wide one.
- One is the faint line (`stroke-primary-light/30`, 1.5 wide). The other two are the dots: dashes of length 0.001 with round ends and the pattern `0.001 24.999`, which has a period of 25 and so gives four dots. A wide halo (8, `stroke-primary-light/40`) and a bright core (3.5, `stroke-white`) are drawn on the same path, inside a group with a `drop-shadow` of the brand colour for the glow.
- The keyframes `card-dots` (in `globals.css`, inside `@theme`) move `stroke-dashoffset` from 0 to -25: one period, so the end of a lap is the start of the next and the loop has no jump. `--animate-card-dots` is 12 s, linear, infinite.
- `delayFor(title)` turns the title into a whole number of seconds from 0 to 9 (the sum of its character codes, modulo 10), and the card starts its loop that many seconds ahead (`animation-delay: -Ns`). It is the same on the server and in the browser, and different from card to card.
- With `motion-reduce` the group of dots is hidden and the animation is off. The faint line stays.

The component has no state and no effect, so it is a Server Component.

## Types (`types/dashboard-cards.ts`)

```ts
export interface ChartItem { value: number; color: string; name: string }
export interface GraphSeries { legend: string; color: string; values: (number | null | undefined)[] }
export const MAX_CHART_ITEMS = 8;
```

Props: `NumberCardProps { title; value; className? }`, `BarCardProps { title; items; xLegend; yLegend; className? }`, `CircularCardProps { title; totalNumber; items; className? }`, `GraphCardProps { title; series; xLegend; yLegend; className? }`.

## Pure functions (`lib/charts.ts`)

- `cleanValue(value): number`: `Number.isFinite(value) && value > 0 ? value : 0`.
- `limitItems(list, max = 8)`: the first `max` elements.
- `niceScale(maxValue, wantedTicks = 4): { max: number; ticks: number[] }`:
  - when `maxValue <= 0`, `max = 1` and the ticks are `0..1`;
  - otherwise `raw = maxValue / wantedTicks`, `magnitude = 10^floor(log10(raw))`, the step is the smallest of `1, 2, 5, 10` times `magnitude` that is at or above `raw`, `max = ceil(maxValue / step) * step`, and the ticks go from 0 to `max` in steps of `step`.
- `donutSegments(values): { start: number; length: number }[]`: for a sum `s > 0`, each value takes `length = value / s` of the circumference and starts where the previous one ended. For `s = 0` it returns no segments.
- `percentages(values): number[]`: the largest-remainder method, so that the integers add up to 100 (all 0 when the sum is 0).
- `formatNumber(value)`: `new Intl.NumberFormat("pt-PT").format(value)`.
- `MONTH_LABELS`: `["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]`.
- `chartSummary(title, entries)`: the text of the `aria-label`.

## NumberCard

`CardFrame` with the number in `text-metric font-bold text-primary`, centred, with `break-words` and `min-w-0`, so that a long number wraps instead of overflowing.

## BarCard

HTML and CSS, not SVG, so that every text has its real size.

- A `div` with the plot area `relative` and `h-48` (12 rem). Guide lines are absolutely positioned at `bottom: tick / max * 100%` with a `border-t border-neutral-100`, and their values sit at the left in `text-caption text-neutral-500`.
- The bars are a `flex` row with `items-end` and equal columns. A bar is a `div` with `height: value / max * 100%` and `background: color`, rounded at the top, with `title="{name}: {value}"`. The value is a `text-caption` above it.
- The names are a second flex row under the plot with the same columns, each `truncate text-center text-caption` and `title={name}`. Equal columns keep a name under its bar.
- `yLegend` is a text rotated by `[writing-mode:vertical-rl] rotate-180` at the left. `xLegend` is centred under the names.
- The wrapper is `role="img"` with `aria-label={chartSummary(...)}`, and the drawn parts are `aria-hidden`.

## CircularCard

SVG for the ring and HTML for the text.

- A square box (`aspect-square`, `max-w-56`) with an `svg` of `viewBox="0 0 100 100"`. The ring is one `circle` per item with `r = 40`, `fill="none"`, `strokeWidth = 16`, `strokeDasharray = "{length * C} {C}"` and `strokeDashoffset = -(start * C)`, where `C = 2 * PI * 40`, and the `svg` has `-rotate-90` so that the first slice starts at the top and goes clockwise. For a sum of 0, one neutral circle is drawn.
- `totalNumber` sits in the centre as an absolutely positioned `div` in `text-metric font-bold text-secondary`, with `text-caption` "Total" under it.
- The legend is a `ul`: a colour square, the name, and the value with its percentage at the right.
- The box is `role="img"` with an `aria-label`, and the legend stays readable text.

## GraphCard

Needs the real width, so it is a client component with `useElementWidth`.

- `useElementWidth()` returns `[ref, width]`. `ref` is a callback ref kept in state, so the `ResizeObserver` starts when the element appears even if it was not there on the first render (a chart that is empty first and gets its data later). The width is 0 before the first measure, and the card draws nothing until it is known, which avoids a wrong first paint.
- The SVG has `width = measured width` and `height = clamp(width * 0.55, 200, 320)`. The margins are fixed in pixels (left 58 for the values, bottom 34 for the months), so text keeps its size. `xLegend` and `yLegend` are HTML outside the SVG, like in the `BarCard`.
- Month `i` is at `x = left + (i + 0.5) * plotWidth / 12`. A value is at `y = top + plotHeight * (1 - value / scale.max)`.
- Each series is a `path` built from runs of consecutive months with a value (`M x y L x y ...`), so a missing month leaves a gap. Each month with a value gets a `circle` of radius 3.5 and a `<title>` with `"{legend} - {month}: {value}"`.
- Month labels are `text-caption`. When `plotWidth / 12` is below 42 px, only every second label is drawn (the labels are 0.9375 rem, so a month needs about 42 px).
- Guide lines and their values come from `niceScale` over the largest value of all series.
- The legend is an HTML `ul` under the chart. The chart has `role="img"` with an `aria-label`.

## Design Decisions

- **No chart library.** Four simple charts do not justify the dependency, and HTML for the bars gives real text sizes and simple layout.
- **Bars in HTML, doughnut in SVG, lines in SVG with the real width.** Each uses the cheapest tool that keeps text sharp and the geometry honest. Only the line chart needs the width of the card.
- **Slices follow the sum of the values.** The centre shows `totalNumber` as given, because the total may count something other than the listed parts (for example all messages against the ones in the listed categories).
- **Largest remainder for percentages.** Rounded values that add up to 99 or 101 look like a mistake.
- **Pure functions in `lib/charts.ts`.** The scale, the slices and the percentages are the parts that can be wrong, and they are readable and checkable apart from React.
- **A cap of 8** on items and series, as asked for the bars and doughnut, and the same for the lines, so the legends cannot grow without limit.
- **`className` for spans.** The grid decides nothing about its cards, so the page that uses a card chooses its size.
- **Rename before the cards.** `NavigationBar` removes the clash with `DashboardCards` while the cards are still not used anywhere.

## Error Handling

There are no requests, so there are no error states. Bad numbers count as 0 and an empty list shows "Sem dados.".

## Known Limits

- A tooltip (`title`) does not show on a touch screen. The values are also drawn in the bars and in the legends, so nothing is lost.
- Colours are the caller's choice. The cards do not check contrast against the white surface.
- Vitest with jsdom checks the sums, the states and the texts, but jsdom has no layout, so it cannot check the widths (80%, 95%, 99.6%), the colours or the spacing. They are checked on a real screen when the cards are rendered, or later with an E2E test.
- `niceScale` takes `integersOnly`, so counts never get a label such as 1.5. The cards pass it when every value is a whole number.
