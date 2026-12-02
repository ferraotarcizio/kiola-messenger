# Translation Guide

Rules for tasks 6 to 11 of this spec. They apply to every file that gets its texts moved into the dictionaries. Read `requirements.md` and `design.md` first.

## What to move

Every text that a user can see or hear: JSX text, `label`, `hint`, `placeholder`, `aria-label`, `title`, `alt`, `description`, table column labels, empty states, loading texts, confirmation texts, snackbar messages, validation messages written by the frontend, status names, texts built in helpers and hooks, and the `Unexpected error` fallbacks. Also comments: any comment that quotes a Portuguese label must quote the English one instead (comments are English).

Do not move: CSS classes, URLs, API values (`"active"`, `"SOLVED"`), the brand name "Kiola Messenger", and text that comes from the backend (`result.message`, `item.message`). A backend `message` is shown exactly as received, in English, in both languages.

## Where the texts go

- Both files `src/lib/i18n/dictionaries/en.json` and `pt.json` get the same keys. `en.json` is the source of the `Dictionary` type. Add keys to both in the same change and keep both files valid JSON.
- One top-level group per area (`nav`, `footer`, `auth`, `dashboard`, `contacts`, `groups`, `messages`, `testKit`, `documents`, `providers`, `aiModels`, `countries`, `institutions`, `operators`, `profile`, `billing`, `common`). Keys are camelCase and named after the meaning (`submit`, `emptyList`), not after the English words (`pleaseWait`).
- Before adding a key, look in `common` for one that already says the same thing (`cancel`, `confirm`, `close`, `save`, `loading`, `retry`, `yes`, `no`, `active`, `inactive`, ...). Add shared words to `common` and reuse them. Never leave two keys with the same text in the same area.
- Do not delete or rename keys that exist, other files use them.
- Texts with values use named placeholders: `"Added {count} contacts to {group}"`. Quantities use `{ "one": "...", "other": "..." }`. Both files must use the same placeholder names.

## How to read them

- Client Component (`"use client"`): `const dictionary = useDictionary()` and `useLocale()` / `useLocaleTag()` from `@/lib/i18n/I18nProvider`. Navigation uses `useLocalePath()`.
- Server Component: `await getDictionary()` and `await getLocale()` from `@/lib/i18n/server`. Server code calls `localePath(locale, path)` from `@/lib/i18n/config`.
- Pure helper (for example `helpers/menuItems.ts`, `lib/dashboard.ts`): it takes the dictionary, or the slice it needs, as a parameter. No module-level text, and no import of `server.ts` in code that can run in the browser.
- `interpolate`, `pluralise`, `formatNumber`, `formatDate`, `formatTime`, `formatDateTime` come from `@/lib/i18n/format`. Every date, time and number is formatted with the locale tag of the page. No call may have a fixed `"pt-PT"`.
- `lib/api/*` wrappers that invent an envelope on failure take the text as a parameter, or return it from the caller. They must not import `server.ts`.

## Do not decide by text

A label must never be used as an identifier. If code compares a label (`item.label !== "Sair"`, `busy?.label === "Apagar"`, `status === "Ativo"`), change it to a stable id or to the API value first, then translate the label. Texts that come from the backend are not compared either.

## Wording

- Portuguese is pt-PT with the spelling already used in the project (before the 1990 Orthographic Agreement): "Contactos", "Activos", "Inactivos", "actualizado", "Registar", "facturação". Where the code has the Agreement spelling ("Ativo", "Inativo", "Selecionar", "desativado"), use the project spelling ("Activo", "Inactivo", "Seleccionar", "desactivado").
- Replace Brazilian words: "Senha" is "Palavra-passe", "Registrar" is "Registar", "Esqueci minha senha" is "Esqueci-me da palavra-passe", "Cadastro" is "Registo", "Usuário" is "Utilizador", "Arquivo" is "Ficheiro", "Tela" is "Ecrã".
- Use the agreed terms of the table in `design.md` ("Terms") and keep one word for one concept.
- English is British: "organisation", "authorised", "colour", "cancelled". Use sentence case for buttons and titles, as the Portuguese does.
- A text that is in English today (for example the menu "Providers") still needs a Portuguese value.
- Keep the text short enough for the same place: a button or a table header in the other language must not be much longer than the first.

## Tests

- Update every existing test that reads visible text. Render with `renderWithI18n(ui, "pt")` (Client Components) or pass `testDictionary("pt")` (helpers) from `@/lib/i18n/renderWithI18n`. Keep the meaning of each assertion.
- When a helper or a component changes how it gets its text, add one case in `en` that proves the English text appears.
- Do not add tests for the sake of it. The guard tests of task 12 cover the rest.

## Checks

Run from `frontend/`: `npx tsc --noEmit`, `npx eslint src`, `npx vitest run`. The hard-coded text scan `src/lib/i18n/hardCodedText.test.ts` is allowed to fail until task 12; use it to find what is left in your files (it lists `file:line`). Do not run `next build` and do not start a dev server.

## Do not touch

Anything under `backend/`, the `app/api/**` route handlers, `lib/i18n/config.ts`, `format.ts` and `proxy.ts` (change them only if a defect blocks you, and say so), and `tasks.md`.
