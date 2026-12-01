# Requirements Document

## Introduction

The dashboard gets a set of reusable cards: a number, a bar chart, a doughnut chart and a line chart over the twelve months, plus a responsive container that holds them. The cards only draw what they receive through props. They call no endpoint, and no page renders them yet. The place and the data of each card are decided in a later feature.

The top navigation bar of the dashboard is called `DashboardMenu` today, which is easy to confuse with the new cards container. It is renamed first.

## Glossary

- **Card**: one framed block with a title and a body: `NumberCard`, `BarCard`, `CircularCard` or `GraphCard`.
- **Container**: `DashboardCards`, the responsive block that holds the cards.
- **Item**: one `{ value, color, name }` of a bar or doughnut chart. `color` is any CSS colour.
- **Series**: one line of the `GraphCard`: `{ legend, color, values }`, where `values[0]` is January and `values[11]` is December.
- **Token**: a font size or colour of `globals.css`.

## Requirements

### Requirement 1: Rename the navigation bar

**User Story:** As a developer, I want the top bar and the cards container to have different names, so that I do not confuse them.

#### Acceptance Criteria

1. THE component `DashboardMenu` (file `components/dashboard/DashboardMenu.tsx`) SHALL be renamed `NavigationBar` (file `NavigationBar.tsx`), with its props type `NavigationBarProps` and the wrapper `NavigationBarWithSession` in `app/dashboard/layout.tsx`.
2. Every import SHALL be updated. The behaviour, the markup and the role-based items SHALL NOT change.
3. THE specs of earlier features keep the old name, because they describe what was built at the time.

### Requirement 2: Cards container

**User Story:** As a developer, I want one container for the cards that adapts to the screen, so that every dashboard page looks the same.

#### Acceptance Criteria

1. THE component `DashboardCards` SHALL render its `children` in a grid and SHALL be centred in the page.
2. THE width SHALL be 60% of the available width from 1024 px, 85% from 768 px, and 99.6% below 768 px with a margin of 0.2% on each side.
3. THE grid SHALL have 1 column below 768 px, 2 columns from 768 px and 4 columns from 1024 px, with a gap between the cards.
4. A card SHALL take one column by default. WHEN a card receives a `className` THEN it SHALL be applied to the card, so that the page that renders it can widen it (for example `md:col-span-2 lg:col-span-4`).
5. THE container SHALL accept an `ariaLabel` and SHALL render a `section` named by it when it is given.
6. THE container SHALL NOT fetch data and SHALL NOT know which card is inside.

### Requirement 3: Common behaviour of the cards

**User Story:** As a user, I want the cards to look professional and to be readable on every screen.

#### Acceptance Criteria

1. EVERY card SHALL draw the same frame: a white surface with a thin neutral border, rounded corners, a raised shadow and the glowing border of Requirement 9, the title at the top in `text-title` bold and the body below.
2. EVERY text of a card SHALL use the font tokens of `globals.css` (`text-title`, `text-body`, `text-caption`, `text-metric`), and every colour not given by the caller SHALL come from the colour tokens.
3. THE cards SHALL use no chart library. Charts are HTML, CSS and SVG.
4. THE cards SHALL receive their data only through props and SHALL NOT call an endpoint.
5. A `color` SHALL be accepted as any CSS colour string and applied as given.
6. In a chart, a value that is not a finite number, or is negative, SHALL count as 0. A list with no usable item SHALL show the message "Sem dados." in place of the chart. The big number of the `NumberCard` and the total of the `CircularCard` are shown as received, even when negative, and only a value that is not a finite number counts as 0.
7. EVERY chart SHALL have a text alternative: the chart has `role="img"` and an `aria-label` that lists the title and every name with its value, and the drawn labels are hidden from assistive technology so that they are not read twice.
8. THE cards SHALL fit the width of their grid cell without horizontal scroll, from 320 px of screen width.
9. Numbers shown to the user SHALL be formatted for `pt-PT` (for example 12 345 and 1,5; pt-PT does not group a number of four digits).

### Requirement 4: NumberCard

**User Story:** As a user, I want a card that shows one number with its title.

#### Acceptance Criteria

1. THE card SHALL receive `title` and `value`, and SHALL show the title at the top and the number below it in `text-metric` bold. THE number SHALL be in the middle of all the room under the title, both across and down, so that it does not stay stuck to the title when the card is taller than it needs (the cards of a row of the grid have the height of the tallest one).
2. WHEN the number is long THEN it SHALL not overflow the card.

### Requirement 5: BarCard

**User Story:** As a user, I want to compare a few values side by side.

#### Acceptance Criteria

1. THE card SHALL receive `title`, `items` (at most 8), `xLegend` and `yLegend`. Items after the eighth SHALL be ignored.
2. EACH item SHALL be drawn as a vertical bar of its `color`, with its `name` under the bar.
3. THE height of a bar SHALL be proportional to its value on a vertical scale that starts at 0 and ends at a rounded value (1, 2 or 5 times a power of ten, and never a step below 1 when every value is a whole number) at or above the largest value, with horizontal guide lines and their values at the left.
4. THE value of each item SHALL be shown above its bar, and the full name SHALL be shown as a tooltip when the name is cut.
5. A name that does not fit SHALL be cut with an ellipsis and SHALL NOT overlap the next name.
6. `xLegend` SHALL be shown under the names and `yLegend` beside the vertical axis.
7. WHEN all values are 0 THEN the bars SHALL have no height and the scale SHALL still be drawn.

### Requirement 6: CircularCard

**User Story:** As a user, I want to see how a total is divided.

#### Acceptance Criteria

1. THE card SHALL receive `title`, `totalNumber` and `items` (at most 8). Items after the eighth SHALL be ignored.
2. THE card SHALL draw a doughnut in which each item takes a slice of angle `value / sum of values x 360 degrees`, in the order received, starting at the top and going clockwise, each with its `color`.
3. `totalNumber` SHALL be shown in the centre as received, even when it differs from the sum of the values.
4. A legend SHALL list every item with its colour, its name, its value and its percentage of the sum.
5. WHEN the sum of the values is 0 THEN the doughnut SHALL be a neutral ring, and the legend SHALL still list the items with 0%.
6. THE percentages SHALL be rounded and SHALL add up to 100 (largest remainder), except when the sum is 0.

### Requirement 7: GraphCard

**User Story:** As a user, I want to follow several values over the months of a year.

#### Acceptance Criteria

1. THE card SHALL receive `title`, `series` (at most 8), `xLegend` and `yLegend`. Series after the eighth SHALL be ignored.
2. THE horizontal axis SHALL have the twelve months, abbreviated in Portuguese: Jan, Fev, Mar, Abr, Mai, Jun, Jul, Ago, Set, Out, Nov, Dez.
3. EACH series SHALL be drawn as a line of its `color` with a point on each month that has a value, and `values[i]` SHALL belong to month `i`.
4. A month with no value (`null`, `undefined` or beyond the length of `values`) SHALL leave a gap in the line and SHALL have no point.
5. THE vertical scale SHALL start at 0 and end at a rounded value at or above the largest value of all series, with guide lines and their values at the left.
6. A legend SHALL list every series with its colour and its `legend`.
7. THE drawing SHALL use the real width of the card, so that text keeps its size. WHEN the card is too narrow for twelve month labels THEN every second label SHALL be shown, and the points SHALL stay.
8. `xLegend` SHALL be shown under the months and `yLegend` beside the vertical axis.
9. EACH point SHALL show the series, the month and the value as a tooltip.

### Requirement 8: Tokens

**User Story:** As a designer, I want sizes that come from the design tokens.

#### Acceptance Criteria

1. `globals.css` SHALL define `--text-metric` (2.75 rem, line height 3 rem) for the number of the `NumberCard` and the centre of the doughnut, and `--text-caption` (0.9375 rem, line height 1.25 rem) for axis labels, values and legends.
2. BOTH tokens SHALL be exposed to Tailwind as `text-metric` and `text-caption`, like the existing font tokens.
3. THE existing tokens SHALL be `text-title` 1.25 rem (line height 1.75 rem), `text-body` 1.0625 rem (1.5 rem) and `text-button` 1.0625 rem (1.5 rem), so the text of the whole app that uses the tokens is larger and easier to read. THE sizes SHALL keep this order: `text-caption` < `text-body` < `text-title` < `text-metric`.
4. THE charts SHALL leave room for the larger text: the column of values of the bar chart and the left margin of the line chart SHALL fit a value of five characters in `text-caption`, and the line chart SHALL name every second month when a month has less than 42 px.

### Requirement 9: Raised cards with a glowing border

**User Story:** As a user, I want the cards to look polished and alive, so that the dashboard feels like a finished product.

#### Acceptance Criteria

1. EVERY card SHALL stand out from the page with a raised shadow tinted with the brand colour, and SHALL lift a little and deepen its shadow when the pointer is over it.
2. EVERY card SHALL have a faint glowing line on its border and four dots that run around the border, following its rounded corners, in a loop that has no jump.
3. THE dots SHALL be drawn by a separate component, `GlowBorder`, that the card frame places after the content, so that what is read stays first.
4. THE border SHALL be a decoration: hidden from assistive technology, taking no clicks, and not taking part in the text alternative of a chart.
5. WHEN the user prefers less motion THEN the dots SHALL be hidden, the faint line SHALL stay, and the card SHALL NOT lift.
6. THE cards of a page SHALL NOT have their dots at the same place at the same time: the start of the loop of a card SHALL come from its title, so that it is the same on the server and in the browser.
7. THE size of the drawing SHALL NOT depend on the size of the card: the dots SHALL be the same four on a small card and on a wide one.

### Requirement 10: Typography

**User Story:** As a user, I want text that is easy to read and titles with character.

#### Acceptance Criteria

1. THE body text SHALL be set in Inter, and the numbers of the cards (the big number, the values of the axes, the values and percentages of the legends) SHALL use tabular figures, so that columns of numbers line up.
2. EVERY heading (`h1` to `h4`: the titles of pages, dialogs and cards) SHALL be set in Noto Serif Display, with a serif of the system as a fallback.
3. BOTH fonts SHALL be variable fonts loaded with `next/font/google`, served from the domain of the app, with the `latin` and `latin-ext` subsets (the accents of Portuguese) and `display: "swap"`.
4. A typeface SHALL be changed in one place, `layout.tsx`, because `globals.css` refers to the CSS variables `--font-inter` and `--font-noto-serif-display` and not to the fonts.
