# Implementation Plan: Language Support (pt-PT and en-GB)

## Overview

The locale rules and the formatters come first because every other task uses them. The proxy and the dictionary infrastructure do not depend on each other, so they start together. Then every page moves under `[lang]` in one step, before any text is translated, so that `tsc` and `next build` prove the routing on its own. The language button follows, and then the texts are translated area by area. The guard tests come last, because they only pass when no text was left behind. Only the frontend changes.

## Tasks

- [x] 1. Build the locale rules and the formatters
  - `lib/i18n/config.ts` (`LOCALES`, `LOCALE_TAGS`, `LOCALE_COOKIE`, `hasLocale`, `negotiateLocale`, `chooseLocale`, `stripLocale`, `localePath`, `resolveLocaleRedirect`) and `lib/i18n/format.ts` (`interpolate`, `pluralise`, `formatNumber`, `formatDate`, `formatTime`, `formatDateTime`), with their tests
  - _Requirements: 1.1 to 1.4, 2.2, 2.3, 4.3, 7.1, 9.2_

- [x] 2. Rewrite the proxy
  - `proxy.ts` reads the cookie and `Accept-Language`, calls `resolveLocaleRedirect`, redirects or continues; the matcher skips `api`, `_next` and paths with an extension; the old "/" to "/login" redirect is part of the rule
  - _Requirements: 1.2, 2.2, 2.3_

- [x] 3. Build the dictionary infrastructure
  - `lib/i18n/dictionaries.ts` (loaders and `Dictionary` type), the two JSON files with the `meta`, `common`, `language` and `nav` groups, `lib/i18n/server.ts` (`getLocale`, `getDictionary`), `I18nProvider.tsx` (`useDictionary`, `useLocale`, `useLocalePath`) and `renderWithI18n.tsx`
  - _Requirements: 4.1, 4.2, 4.4, 9.1_

- [x] 4. Move the pages under `[lang]`
  - Move every folder of `app/` except `api/` to `app/[lang]/`, turn `layout.tsx` into the root layout (`generateStaticParams`, `generateMetadata`, `<html lang>`, provider), keep the `Suspense` boundaries, prefix the existing `href`, `router.push`, `router.replace` and `LIST_PATH` values with the active locale, update `globals.test.ts`, then run `next typegen`, `tsc` and `next build`
  - _Requirements: 2.1, 2.4, 2.5, 2.6_

- [x] 5. Build the language button
  - `components/common/LanguageButton.tsx` (a one-click switch that shows the other language) with its test, placed in the desktop bar and the mobile menu of `NavigationBar` and in the menu of the login, register and operator registration pages
  - _Requirements: 3.1 to 3.6_

- [x] 6. Translate the common components and the menus
  - `TextField`, `ListItems`, `Confirmation`, `UpdateProfile`, `LoadingBar`, `Menu`, `Dropdown`, `Footer`, `NavigationBar` and `helpers/menuItems.ts` (a function of the dictionary and the locale), with the shared `common` texts and the `aria-label` values
  - _Requirements: 5.1, 5.3, 8.1 to 8.4_

- [x] 7. Translate the public and registration pages
  - Login (form and side bar), register, institution details, email verification (terms and privacy text), operator registration, the `/{lang}` landing fallback, and the frontend validation messages
  - _Requirements: 5.1, 5.5, 8.1 to 8.3_

- [x] 8. Translate the dashboard
  - `DashboardContent`, `DashboardOverview`, `lib/dashboard.ts` (`institutionCards` and `platformCards` take the dictionary), `lib/charts.ts` (month labels, `chartSummary`, number format), the card components, `lib/api/dashboard.ts`, and the dashboard tests with a Portuguese and an English case
  - _Requirements: 5.1, 5.3, 5.5, 7.1 to 7.3, 9.1_

- [x] 9. Translate contacts, groups, messages and the test kit
  - `components/contacts/*`, `components/groups/*`, `components/messages/*`, `components/TestKit/*`, `lib/groups.ts`, `lib/groupMembers.ts`, `helpers/messaging.ts` and the pages of those areas
  - _Requirements: 5.1, 5.5, 7.1_

- [x] 10. Translate documents, providers, AI models and administration
  - `components/documents/*`, `helpers/documents.ts`, `components/providers/*` (messages and AI), `components/admin/countries/*`, the institutions, operators, countries, billing and profile pages, and `OperatorInvitationForm`
  - _Requirements: 5.1, 5.3, 5.5, 7.1_

- [x] 11. Translate the hooks and the API wrappers, and finish the formats
  - The `Unexpected error` fallbacks of the hooks and of `lib/api/*`, the texts that `lib/api/*` invents on failure, the remaining fixed-locale `Intl` calls, and `helpers/worldCountries.ts` (Portuguese names in `pt`)
  - _Requirements: 5.1, 5.5, 6.1, 6.4, 7.1, 7.4_

- [x] 12. Write the guard tests
  - `dictionaries.test.ts` (same keys, same placeholders, no empty value) and `hardCodedText.test.ts` (no accented Latin character in the source outside the dictionaries, the tests and the allow-list)
  - _Requirements: 4.5, 5.2, 9.2_

- [x] 13. Check the result
  - `tsc`, `eslint`, `vitest run` and `next build` (both locales generated), then open every page in both languages at desktop and narrow widths; the look is checked in the browser
  - _Requirements: 6.1 to 6.3, 8.4, 9.3, 9.4_

## Notes

- Tasks are numbered 1 to 13 with no sub-tasks. Each one is a single unit of work and lists the requirements it covers.
- Tasks 2 and 3 only need task 1, so they share a wave. Task 4 needs both.
- Tasks 6 to 11 all add keys to the same two JSON files, so they sit in separate waves and run one at a time.
- Task 12 only passes when tasks 6 to 11 are complete, so it is the first check that the translation is finished.
- Requirement 6 asks for no backend change, so nothing under `backend/` is edited. Task 13 includes a check that `git status` shows no backend file.
- The pages that are Server Components read the dictionary with `getDictionary()`. The ones marked `"use client"` use `useDictionary()`.
- UI labels are in Portuguese and English, code and comments in English.
- Task 13 was checked with `tsc`, `eslint`, `vitest run`, `next build` and a production server (redirects by `Accept-Language`, cookie and query, `<html lang>`, only the active dictionary sent). Opening every page in a browser at desktop and narrow widths is left to the person who runs the app, because the tools used here cannot render a page.
- The API wrappers in `lib/api/*` look up their own failure texts through `lib/i18n/apiTexts.ts`, which `I18nProvider` fills (see the translation guide and the design). `lib/api/client.ts` still throws a technical English error (`Request to ... failed with status ...`), the same kind of text as a backend message.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2", "3"] },
    { "id": 2, "tasks": ["4"] },
    { "id": 3, "tasks": ["5"] },
    { "id": 4, "tasks": ["6"] },
    { "id": 5, "tasks": ["7"] },
    { "id": 6, "tasks": ["8"] },
    { "id": 7, "tasks": ["9"] },
    { "id": 8, "tasks": ["10"] },
    { "id": 9, "tasks": ["11"] },
    { "id": 10, "tasks": ["12"] },
    { "id": 11, "tasks": ["13"] }
  ]
}
```
