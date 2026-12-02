# Implementation Plan: Public Pages

## Overview

The menu gets its two new kinds of entry first, because every page uses it. Then the texts are written in both dictionaries, the pages are built on top of them, and the routing (the redirect of `/` and the not-found page) is done last, so that it can be checked in a browser with everything in place.

## Tasks

- [x] 1. Add Coming soon and external links to the menus
  - `Menu` (`comingSoon`, `external`, anchors to the home page, logo to the home page), `publicMenuLinks.ts`, `menuItems.ts` and `NavigationBar` (disabled entries), `lib/site.ts`, and the forgot-password dialog in `LoginForm`, with their tests
  - _Requirements: 2.1 to 2.3, 3.1 to 3.4_

- [x] 2. Write the texts
  - The groups `landing`, `legal` and `notFound`, the menu keys and the Soon label, in both dictionaries
  - _Requirements: 1.6, 4.2, 4.3, 5.2, 7.1_

- [x] 3. Build the shell and the home page
  - `PublicShell`, `LandingContent`, the home page and the redirect of `/`, with tests
  - _Requirements: 1.1 to 1.6_

- [x] 4. Build the Terms and Privacy pages
  - `LegalDocument` and the two pages, with tests, and the links of the registration form and the footer
  - _Requirements: 4.1 to 4.4_

- [x] 5. Build the not-found page
  - `NotFoundContent`, `[lang]/not-found.tsx` and the catch-all page, with tests
  - _Requirements: 5.1 to 5.3_

- [x] 6. Guard the links
  - `menuRoutes.test.ts`: every internal path of the menus has a page or is Coming soon
  - _Requirements: 3.4, 6.1_

- [x] 7. Check the result
  - `tsc`, `eslint`, `vitest run` and `next build`, then the pages in a real browser (status codes, redirects, 360 px and 1920 px)
  - _Requirements: 7.1 to 7.3_

## Notes

- Tasks are numbered 1 to 7 with no sub-tasks. Each one is a single unit of work and lists the requirements it covers.
- Tasks 2 to 5 add keys to the same two dictionary files, so they run one after another.
- Nothing under `backend/` changes.
- The README and the project description repeat the Roadmap (Requirement 6.2) when they are written.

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
    { "id": 6, "tasks": ["7"] }
  ]
}
```
