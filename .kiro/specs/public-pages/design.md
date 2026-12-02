# Design Document

## Overview

Small pieces on top of what exists. A client component, `PublicShell`, holds the public menu and the footer, because the menu needs icon components and a client component cannot receive those from a server page. The pages are server components that read the dictionary and hand it to plain content components, which a test can render without the Next.js server.

```text
frontend/src/
  app/[lang]/
    page.tsx                 home page          (replaces the "go to sign in" shell)
    terms/page.tsx           Terms
    privacy/page.tsx         Privacy
    not-found.tsx            the not-found page (inside the layout of the language)
    [...unmatched]/page.tsx  calls notFound(), so an unknown address uses not-found.tsx
  components/public/
    PublicShell.tsx          "use client": Menu + children + footer
    LandingContent.tsx       hero, features, steps (takes the dictionary)
    LegalDocument.tsx        title, date, numbered sections (takes one document)
    NotFoundContent.tsx      ghost, title, line, product line, two buttons
  components/common/Menu.tsx   gets `comingSoon` and `external` links
  helpers/publicMenuLinks.ts   the new list of links
  helpers/menuItems.ts         `comingSoon` on the items without a page
  lib/site.ts                  REPOSITORY_URL
  lib/i18n/config.ts           resolveLocaleRedirect: "/" -> "/{locale}"
```

## Routing

- `proxy.ts` keeps its matcher. `resolveLocaleRedirect("/")` now returns `/{locale}` and no longer `/{locale}/login`. The home page is the front door, and a judge who opens the Vercel address sees the product line first.
- Next.js 16 documents that `not-found.js` renders when `notFound()` is called in a segment, and that an unmatched URL is handled by the root `not-found` or by the experimental `global-not-found`. The root layout of this project is `app/[lang]/layout.tsx`, a top-level dynamic segment, which is the case where the guide says a global page is harder to compose. So the design does not use the experimental flag: a catch-all page `app/[lang]/[...unmatched]/page.tsx` calls `notFound()` before it reads anything, and `app/[lang]/not-found.tsx` renders inside the layout, with the dictionary and the menu. Specific routes still win over the catch-all. The status 404 is checked in the browser, because the documentation says the status is 404 before streaming starts and 200 after.

## Menu

`MenuLink` gets two optional fields:

```text
comingSoon?: boolean   rendered as a <span aria-disabled="true"> with the "Soon" label, never a link
external?: boolean     rendered as <a target="_blank" rel="noopener noreferrer">, not localised
```

An anchor (`#features`) is rendered as a link to the home page of the current locale with the hash (`/{locale}#features`), so it works from a page that is not the home page. `localePath` already leaves a bare anchor alone, so the menu builds `localePath("/") + "#features"` for it. The logo leads to `localePath("/")`.

`menuItems.ts`: the sub-link type gets `comingSoon?: boolean`; Institutions › Search and both Billing sub-links have it. `NavigationBar` renders them as disabled entries with the label, in the dropdown and in the mobile accordion.

The public menu: Features, How it works, Source code (`REPOSITORY_URL`, external), Tutorials (`comingSoon`), and the highlighted action. "Contact" is replaced by "Source code", because there is no contact address to publish and the repository is where a judge looks.

`LoginForm`: the "Forgot my password" button opens the existing `Dialogo` with `auth.login.forgotPasswordNotice`. It no longer navigates.

## Pages

**Home.** `LandingContent` renders: a hero (`h1` with `text-title md:text-metric`, a sentence in `text-body`, two `Button`s as links), `#features` (six cards of an icon, a title and a sentence), `#how-it-works` (three numbered steps) and nothing else. The icons are Lucide (`MessageSquareReply`, `FileSearch`, `UserRoundCheck`, `ChartColumn`, `Building2`, `Smartphone`; the steps use `Send`, `MessageCircleQuestion`, `Bot`). The sizes and the typefaces are the tokens of the typography spec.

**Legal.** The content is in the dictionaries as `legal.terms` and `legal.privacy`, each with `title`, `updated` and a list of `{ heading, body }` sections. `LegalDocument` numbers them. The text is short and plain, says that this is a prototype for the Kiroween hackathon, and does not claim a legal review.

**Not found.** `NotFoundContent` shows the `Ghost` icon, `notFound.title`, `notFound.text`, the product line and two buttons. It is a server component that takes the dictionary and the locale.

## Roadmap

`lib/comingSoon.ts` is not needed: the items are the ones with `comingSoon: true` in `menuItems.ts` and `publicMenuLinks.ts`. A test lists the paths of the menus, resolves them against the folders of `app/[lang]`, and requires that a path with no page is marked `comingSoon`. The README and the description get the same list when they are written.

## Testing

- `lib/i18n/config.test.ts`: `/` redirects to `/{locale}`.
- `Menu.test.tsx`: a Coming soon item is not a link, has the label, `aria-disabled` and an accessible name that says "coming soon"; an external link opens in a new tab with `rel`; an anchor becomes `/{locale}#id`; the logo leads to `/{locale}`.
- `publicMenuLinks.test.ts`, `menuItems.test.ts`: the new lists and flags.
- `menuRoutes.test.ts`: every internal path of the menus has a page in `app/[lang]`, or is `comingSoon`.
- `NavigationBar.test.tsx`: the Billing and Search entries are disabled with the label.
- `LoginForm.test.tsx`: the forgot-password button opens the dialog and does not navigate.
- `LandingContent.test.tsx`, `LegalDocument.test.tsx`, `NotFoundContent.test.tsx`: content in both languages, one `h1`, the anchors, the buttons.
- The two dictionary tests and the hard-coded text test cover the texts.
- In a browser: `/` redirects to `/pt` or `/en`, `/pt/terms` and `/pt/privacy` answer 200, an unknown address answers 404 with the ghost page in its language, no horizontal scroll at 360 px and 1920 px.
