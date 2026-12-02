# Design Document

## Overview

The locale becomes the first segment of every page URL (`app/[lang]/...`). A proxy decides the locale of a request that has none. Each locale has one JSON dictionary. Server Components read it through `next/root-params`, and Client Components read it from a small provider that the root layout fills. Nothing changes in the backend.

The pattern is the one of the Next.js 16 guide (`01-app/02-guides/internationalization.md` and `next-root-params.md`), with no i18n library: with two languages, a typed dictionary, `Intl.PluralRules` and a provider are enough, and there is no new dependency to check against `cacheComponents`.

```text
frontend/src/
  proxy.ts                         (locale redirect, replaces the "/" redirect)
  app/
    api/**                         (unchanged, outside the locale)
    [lang]/                        (every page moves here, with layout.tsx as root layout)
  lib/i18n/
    config.ts                      (locales, tags, cookie name, negotiation, path helpers)
    format.ts                      (interpolate, pluralise, number and date formatters)
    dictionaries/en.json           (the source of the type)
    dictionaries/pt.json
    dictionaries.ts                (loaders and the Dictionary type)
    server.ts                      (getLocale, getDictionary: Server Components only)
    I18nProvider.tsx               (client context, useDictionary, useLocale, useLocalePath)
    renderWithI18n.tsx             (test helper)
  components/common/LanguageButton.tsx
```

Files follow the naming already used in the folders they join.

## Locale configuration (`config.ts`)

```text
LOCALES = ["pt", "en"]            DEFAULT_LOCALE = "en"
LOCALE_TAGS = { pt: "pt-PT", en: "en-GB" }
LOCALE_COOKIE = "kiola_locale"
hasLocale(value): value is Locale
negotiateLocale(acceptLanguage): Locale          sorts by q, first primary language pt|en wins, else en
chooseLocale(cookie, acceptLanguage): Locale     cookie (if valid) > negotiateLocale
stripLocale(pathname): { locale | null, path }   "/pt/dashboard" -> { "pt", "/dashboard" }
localePath(locale, path): string                 ("en", "/login") -> "/en/login"; leaves "#x" and absolute URLs alone
resolveLocaleRedirect(pathname, search, cookie, acceptLanguage): string | null
```

`resolveLocaleRedirect` is a pure function: it returns `null` when the path already has a locale, and the target path otherwise (`/` becomes `/{locale}/login`). The proxy only reads the request, calls it and redirects, so the decision can be tested without a request object. `negotiateLocale` is written by hand (about twenty lines) and avoids two packages.

## Proxy

`proxy.ts` keeps its place and name. The matcher skips what must not get a locale:

```text
matcher: ["/((?!api|_next|.*\\..*).*)"]
```

It reads the cookie and the header, calls `resolveLocaleRedirect` and returns `NextResponse.redirect` (temporary, 307, because the target depends on the visitor) or `NextResponse.next()`. The old "`/` to `/login`" redirect now lives inside `resolveLocaleRedirect`.

## Routes and root layout

Every folder of `app/` except `api/` moves under `app/[lang]/`, and `app/layout.tsx` becomes `app/[lang]/layout.tsx`, the root layout (fonts, `h-full antialiased`, `<body>` unchanged).

```tsx
export function generateStaticParams() { return LOCALES.map((lang) => ({ lang })) }

export async function generateMetadata() {            // title and description from the dictionary
  const dict = await getDictionary()
  return { title: dict.meta.title, description: dict.meta.description }
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const locale = await lang()
  if (!hasLocale(locale)) notFound()
  const dictionary = await getDictionary()
  return (
    <html lang={LOCALE_TAGS[locale]} className={...}>
      <body className="min-h-full flex flex-col">
        <I18nProvider locale={locale} dictionary={dictionary}>{children}</I18nProvider>
      </body>
    </html>
  )
}
```

`generateStaticParams` returns both locales because `cacheComponents` requires a value for every root parameter. `next/root-params` does not work in Route Handlers, so `app/api/**` never needs the locale. An invalid first segment is not a locale for the proxy, which then redirects it under the chosen locale, where it ends in the normal "not found".

Pages that use `useSearchParams` keep their `Suspense` boundary. The dashboard layout already wraps what reads cookies in `Suspense`.

## Dictionaries

One JSON per locale, grouped by area so that a file can be searched and a diff reviewed:

```text
meta, common (buttons, states, months, errors), language, nav, footer, auth (login, register, verification, operator),
dashboard (cards, overview), contacts, groups, messages, testKit, documents, providers, aiModels,
countries, institutions, operators, profile, billing
```

`dictionaries.ts` loads them with dynamic `import()` and derives the type from the English file:

```ts
export type Dictionary = typeof import("./dictionaries/en.json")
const loaders: Record<Locale, () => Promise<Dictionary>> = {
  en: () => import("./dictionaries/en.json").then((m) => m.default),
  pt: () => import("./dictionaries/pt.json").then((m) => m.default),   // must satisfy Dictionary
}
```

A key that exists in English and not in Portuguese fails type checking. A key with a different spelling in the two files is caught by the parity test.

Texts with values use `{name}` placeholders and `interpolate(template, values)`. Quantities use an object `{ "one": "...", "other": "..." }` and `pluralise(localeTag, entry, count, values)`, which picks the form with `Intl.PluralRules`. No ICU message syntax is needed.

## Reading the dictionary

| Where | How |
| --- | --- |
| Server Component, layout, `generateMetadata`, `lib/api/*` run on the server | `await getDictionary()` (uses `lang()` from `next/root-params`) |
| Client Component | `useDictionary()`, `useLocale()` from `I18nProvider` |
| Pure helper (menu items, card mappers, document status labels) | takes the `dict` (and the locale when it builds paths) as a parameter |

The provider receives the dictionary of the active locale as a prop from the layout, so only one language is serialised to the browser. `useLocalePath()` returns `(path) => localePath(locale, path)` and is used for every `router.push`, `router.replace` and `href` built in a component. Menu items keep their `href` without a locale, and `Menu` and `NavigationBar` apply `localePath` when they render the link, so the item list does not depend on the locale for its paths. Server Components call `localePath(await getLocale(), path)`.

API wrappers in `lib/api/*` that invent an envelope on failure take the text as a parameter or return a flag that the caller translates. They do not import the server helper, because they also run in the browser.

## Language button

`components/common/LanguageButton.tsx` is a Client Component with the styles of the other menu items. With only two languages it is a direct switch, not a list: it shows `Globe` (lucide) and the name of the OTHER language (`language.pt = "Português"`, `language.en = "English"`, the same in both files, so each name is always in its own language). The name sits in a `span` with `lang="pt-PT"` or `lang="en-GB"`. The accessible name is `language.switchTo` with the language name filled in ("Mudar o idioma para English", "Switch language to Português"), so it contains the visible text. If a third language is ever added, this component becomes a list again.

Clicking the button does:

1. `saveLocale(next)` from `lib/i18n/cookie.ts`, which sets `kiola_locale=<locale>; path=/; max-age=31536000; samesite=lax`. The cookie holds no secret, so it is not `HttpOnly`.
2. `router.push(localePath(next, stripLocale(pathname).path) + search + hash)`, where `pathname`, `search` and `hash` are read from `window.location` inside the click handler. The button therefore needs no `usePathname` or `useSearchParams`, and no `Suspense` boundary around it.

Placement: the desktop bar and the mobile menu of `NavigationBar`, and the `MENU_LINKS` menu of the public pages. Because the public pages and the dashboard use two menus, the button is a separate component and each menu only places it.

## Formats

`format.ts` exposes `formatNumber(tag, n)`, `formatDate(tag, value)`, `formatTime(tag, value)` and `formatDateTime(tag, value)`. The five call sites that use `"pt-PT"` today (`lib/charts.ts`, `helpers/messaging.ts`, `TestKit/Phones.tsx`, `ListDocuments.tsx`, `operators/list/page.tsx`) call them with the locale tag. Month labels come from `dict.common.months` (twelve short names), so their length does not change with the ICU version, and `lib/charts.ts` receives them instead of `MONTH_LABELS`.

`helpers/worldCountries.ts` returns the English `name.common` today. It takes the locale and, for `pt`, uses the Portuguese name of the package (`translations.por.common`) when there is one. Its `code` and the saved name stay the same.

## Terms

| Concept | pt-PT | en-GB |
| --- | --- | --- |
| Contacts / Groups / Messages | Contactos / Grupos / Mensagens | Contacts / Groups / Messages |
| Documents / Operators | Documentos / Operadores | Documents / Operators |
| Institutions / Countries | Instituições / Países | Institutions / Countries |
| SMS providers | Fornecedores | Providers |
| AI models | Modelos IA | AI models |
| Billing | Facturação | Billing |
| Awaiting attention (unsolved now) | Por atender | Awaiting attention |
| Solved / Unsolved | Resolvidas / Não resolvidas | Solved / Unsolved |
| Received / Sent / Failed | Recebidas / Enviadas / Falhadas | Received / Sent / Failed |
| Active / Inactive | Activos / Inactivos | Active / Inactive |
| Password | Palavra-passe | Password |
| Sign in / Sign out | Entrar / Sair | Sign in / Sign out |
| Register | Registar | Register |

## What stays as it is

- Backend text shown in the UI (login failures, "... successfully!", invitation result) stays English in both languages, by decision. Text that the frontend writes around it is translated.
- `useDocumentUpload` compares the backend text `"Document not found!"`. That text is English and does not change, so the comparison stays valid.

## Testing

- `config.test.ts`: `negotiateLocale` (q-values, `pt-BR`, `pt-AO`, `en-US`, `fr`, empty, malformed), `chooseLocale`, `stripLocale`, `localePath` and `resolveLocaleRedirect` (no locale, with locale, `/`, query kept, `/api`).
- `format.test.ts`: `interpolate`, `pluralise` in both languages, number and date output for both tags.
- `dictionaries.test.ts`: same keys and same placeholders in `pt.json` and `en.json`, no empty value.
- `hardCodedText.test.ts`: reads every `.ts` and `.tsx` under `src` that is not a test, a dictionary or on the allow-list, and fails on an accented Latin character. This proves that no text was left behind.
- `LanguageButton.test.tsx`: offers the other language in each page language, marks the name with its own `lang`, has an accessible name that contains the visible text, shows no list, and on a click writes the cookie and navigates to the other prefix keeping path, query and hash.
- The existing text tests (`DashboardOverview`, `lib/dashboard`, `lib/charts`, `lib/api/dashboard`, the cards) move to `renderWithI18n(ui, "pt")` or pass a dictionary. A second case per feature runs in `en` to prove that the English text appears.
- `globals.test.ts` reads `layout.tsx` by path, so its path changes to `app/[lang]/layout.tsx`.

## Risks

- Moving every page under `[lang]` touches many files at once. The move is one task and is checked by `tsc` and `next build` before any text is translated.
- The pages that use `useSearchParams`, `useParams` or `cookies()` need their `Suspense` boundaries because of `cacheComponents`. They already have them and must keep them.
- `next/root-params` types are generated by `next dev`, `next build` or `next typegen`. After the move, run one of them before `tsc`.
- A text that is long in one language can break a card or a button. The check in Requirement 9.4 includes narrow widths.
- Assigning `document.cookie` inside a component trips the `react-hooks/immutability` lint rule, so the assignment lives in a plain function (`saveLocale`) outside the component.
