# Implementation Plan: Dashboard Cards

## Overview

All the work is in the frontend (`frontend/src/`). The tokens, the rename, the types with the pure functions, and the Vitest set-up do not depend on each other. The card frame and the container come next, because every card is drawn inside the frame. The four cards then follow, each in its own file. The tests come after the code they check, and the final check closes the plan. Nothing renders the cards yet, so no page and no endpoint is touched.

## Tasks

- [x] 1. Add the font tokens
  - `--text-metric` and `--text-caption` in `globals.css`, exposed to Tailwind
  - _Requirements: 8.1, 8.2_

- [x] 2. Rename the navigation bar
  - `DashboardMenu` to `NavigationBar` (file, component, props type, `NavigationBarWithSession`, imports)
  - _Requirements: 1.1, 1.2, 1.3_

- [x] 3. Add the types and the pure functions
  - `types/dashboard-cards.ts` and `lib/charts.ts` (`cleanValue`, `finiteOrZero`, `limitItems`, `niceScale`, `donutSegments`, `percentages`, `formatNumber`, `MONTH_LABELS`, `chartSummary`)
  - _Requirements: 3.6, 3.9, 5.1, 5.3, 6.2, 6.6, 7.2, 7.5_

- [x] 4. Build the container and the card frame
  - `DashboardCards.tsx` (widths, grid, `ariaLabel`) and `DashboardCards/CardFrame.tsx`
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 3.1, 3.2_

- [x] 5. Build the NumberCard
  - Title above, number below in `text-metric`
  - _Requirements: 4.1, 4.2, 3.9_

- [x] 6. Build the BarCard
  - Bars, scale, guide lines, values, names under the bars, legends, empty state, text alternative
  - _Requirements: 5.1 to 5.7, 3.5, 3.6, 3.7, 3.8_

- [x] 7. Build the CircularCard
  - Ring from `donutSegments`, centre total, legend with percentages, empty and zero states, text alternative
  - _Requirements: 6.1 to 6.6, 3.5, 3.6, 3.7_

- [x] 8. Build the GraphCard
  - `hooks/useElementWidth.ts`, lines with gaps, points with tooltips, thinning of month labels, legend, text alternative
  - _Requirements: 7.1 to 7.9, 3.5, 3.6, 3.7_

- [x] 9. Set up Vitest
  - `vitest.config.mts`, `vitest.setup.ts` (cleanup after each test), scripts `test` and `test:run`; packages `vitest`, `jsdom`, `@vitejs/plugin-react`, `@testing-library/react`, `@testing-library/dom`, and `@types/node` 22 (Vitest 5 needs it)
  - _Requirements: 3.8_

- [x] 10. Write the tests
  - `lib/charts.test.ts` and one test file per component, next to the component
  - _Requirements: 2 to 7_

- [x] 11. Narrow the container, raise the cards and add the glowing border
  - Container widths 70% and 85% in `DashboardCards.tsx`; the raised shadow and the hover lift in `CardFrame.tsx`; `components/dashboard/GlowBorder.tsx` with `delayFor`; the keyframes `card-dots` and `--animate-card-dots` in `globals.css`; the tests of the border, and the selectors of the chart tests that now skip the decorative `svg`
  - _Requirements: 2.2, 3.1, 9.1 to 9.7_

- [x] 12. Make the container narrower, the text larger, and set the typefaces
  - Container 60% on a desktop in `DashboardCards.tsx`, `DashboardContent.tsx` and `page.tsx`; larger font tokens in `globals.css`; room for the larger text in `BarCard` and `GraphCard` (`w-12`, margins 52 and 30, 38 px per month); `tabular-nums` on the numbers; Inter and Noto Serif Display in `layout.tsx` with the heading rule and the font variables in `globals.css`; `app/globals.test.ts` for the tokens and the fonts
  - _Requirements: 2.2, 8.3, 8.4, 10.1 to 10.4_

- [x] 13. Enlarge the text a little more and centre the number
  - Larger tokens in `globals.css` (title 1.25 rem, body and button 1.0625 rem, caption 0.9375 rem, metric 2.75 rem); more room in `GraphCard` (margins 58 and 34, 42 px per month); `NumberCard` puts the number in the middle of the room under the title (`flex flex-1 items-center justify-center`); the tests of the tokens and of the centring
  - _Requirements: 4.1, 8.1, 8.3, 8.4_

- [x] 14. Check the result
  - `tsc`, `eslint`, `vitest run` (128 cases) and `next build` pass. The build downloads the two fonts and serves them from the app, and the generated CSS holds the keyframes, the font rules, the larger tokens and the new widths. The look on a real screen (colours, spacing, the dots, how the serif looks at 1.125 rem) is checked when the page is opened
  - _Requirements: 3.8, 9, 10_

## Notes

- Tasks are numbered 1 to 14 with no sub-tasks. Each one is a single unit of work and lists the requirements it covers.
- Tasks 5 to 8 each write their own file, so they can share a wave. All of them need the frame of task 4, the types and functions of task 3, and the tokens of task 1.
- Task 8 also creates the `useElementWidth` hook, which only the `GraphCard` uses.
- Task 10 runs after the cards (3 to 8) and after the Vitest set-up (9). Task 11 changes the frame that those cards use and the tests of task 10, so it runs after them. Task 12 changes sizes and fonts that the cards and the tests of task 10 rely on, so it runs after task 11. Task 13 changes the same tokens again and the `NumberCard`, so it runs after task 12. Task 14 runs last.
- UI labels are in Portuguese, code and comments in English.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1", "2", "3", "9"] },
    { "id": 1, "tasks": ["4"] },
    { "id": 2, "tasks": ["5", "6", "7", "8"] },
    { "id": 3, "tasks": ["10"] },
    { "id": 4, "tasks": ["11"] },
    { "id": 5, "tasks": ["12"] },
    { "id": 6, "tasks": ["13"] },
    { "id": 7, "tasks": ["14"] }
  ]
}
```
