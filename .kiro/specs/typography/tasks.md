# Implementation Plan: Typography

## Overview

The central definition comes first: the font module, the tokens and the base rules, so that the whole interface changes typeface at once. Then the fixed sizes and weights are moved onto the tokens, area by area, and the places that depend on text size (buttons, navigation bar, charts) are measured in a real browser and adjusted. The guard tests come after the moves, because they only pass when nothing was left behind.

## Tasks

- [x] 1. Define the typefaces and the tokens in one place
  - `src/lib/fonts.ts` (three typefaces, `fontVariables`), the root layout imports it and drops its own `next/font` calls, `globals.css` gets the family and weight tokens, the two utilities and the base rules, and the size tokens grow by 25%; `globals.test.ts` is updated and `fonts.test.ts` is added
  - _Requirements: 1.1 to 1.6, 2.1 to 2.4, 3.1, 6.1_

- [x] 2. Move the common components and the menus onto the tokens
  - `Button` (nowrap, `min-h-10`), `TextField`, `Dropdown`, `Checkbox`, `ListItems`, `Confirmation`, `Dialogo`, `UpdateProfile`, `LoadingBar`, `Snackbar`, `Menu`, `LanguageButton`, `NavigationBar`: no fixed size, no `font-bold` on button text, `font-button` on links that look like buttons
  - _Requirements: 2.5, 2.6, 3.2, 3.3, 4.2_

- [x] 3. Fix the footer and the secondary text colour
  - `Footer` on `text-caption` and `text-body`, the new badge colours and copyright colour, `--color-neutral-500` darker, and `footerContrast.test.ts`
  - _Requirements: 5.1 to 5.4_

- [x] 4. Move the dashboard onto the tokens
  - `DashboardOverview`, `DashboardContent`, the four cards and `CardFrame` (the number of `NumberCard` is `font-title text-metric`), and the chart geometry of `GraphCard`, `BarCard` and `CircularCard` adjusted to the new caption size
  - _Requirements: 2.5, 2.6, 3.2 to 3.4, 4.3_

- [x] 5. Move the public and registration screens onto the tokens
  - Login, register, operator registration and their forms, the login side bar and the test users panel
  - _Requirements: 2.5, 2.6, 3.2, 3.3_

- [x] 6. Move contacts, groups, messages and the test kit onto the tokens
  - `components/contacts/*`, `components/groups/*`, `components/messages/*`, `components/TestKit/*`
  - _Requirements: 2.5, 2.6, 3.2, 3.3_

- [x] 7. Move documents, providers, AI models and administration onto the tokens
  - `components/documents/*`, `components/providers/*`, `components/admin/*`, `components/institutions/*`, and the pages under `app/[lang]` that still hold a fixed size
  - _Requirements: 2.5, 2.6, 3.2, 3.3_

- [x] 8. Write the guard tests
  - `typographyRules.test.ts`: no typeface named in a component, no fixed size utility, no `font-medium` or `font-semibold`, no `font-bold` on `h1` to `h4` or `button`
  - _Requirements: 2.5, 2.6, 3.2, 6.2_

- [x] 9. Measure and adjust the layout in a real browser
  - The navigation bar for the three roles, both languages and ten widths; screenshots of the login page, the bar, and the dashboard at 1024, 1280 and 1920 px; the breakpoints of the bar are moved where the text no longer fits
  - _Requirements: 4.1 to 4.3, 6.4_

- [x] 10. Check the result
  - `tsc`, `eslint`, `vitest run` and `next build`
  - _Requirements: 6.3_

## Notes

- Tasks are numbered 1 to 10 with no sub-tasks. Each one is a single unit of work and lists the requirements it covers.
- Task 1 changes every typeface and every size at once. Tasks 2 to 7 move the components, and each ends with `tsc`, `eslint` and `vitest`.
- Tasks 2 to 7 edit different files, but they all read the same table of roles in the design, so they run one after another. Task 8 only passes when tasks 2 to 7 are complete.
- Task 9 needs a production build and the headless browser (installed in a temporary folder outside the repository).
- Nothing under `backend/` changes.
- Tasks 2 and 4 to 7 were done together by one script that maps every fixed size and weight to a token by the role of its element (heading, button, link that looks like a button, label, field, body), after a dry run that was read line by line. The script is not part of the repository.
- Task 9 results: the navigation bar was measured at 12 widths from 1024 to 2560 px for three roles and two languages (72 cases) with no wrapped text, no overlap and no horizontal scroll. Screenshots of the login page, the dashboards of the institution administrator (1280 and 1920 px) and of the platform administrator (1440 px), and the contacts list were read. They led to the two sets of bar classes and to the wrapping legends of the charts.
- At 1280 and 1440 px the institution administrator sees the menu button, because seven items with the larger text need about 1440 px.
- UI labels are in Portuguese and English, code and comments in English.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2"] },
    { "id": 2, "tasks": ["3"] },
    { "id": 3, "tasks": ["4"] },
    { "id": 4, "tasks": ["5"] },
    { "id": 5, "tasks": ["6"] },
    { "id": 6, "tasks": ["7"] },
    { "id": 7, "tasks": ["8"] },
    { "id": 8, "tasks": ["9"] },
    { "id": 9, "tasks": ["10"] }
  ]
}
```
