# Design Document

## Overview

Three places hold all the typography, and no component repeats them:

```text
frontend/src/
  lib/fonts.ts          WHICH typefaces and weights are loaded (next/font)
  app/globals.css       WHAT each job uses: family tokens, weight tokens, size tokens, base rules
  app/[lang]/layout.tsx puts the font variables on <html> (one import, no next/font call)
```

To change a typeface, edit `fonts.ts` (the loader and its variable name stay) and, if the name of the variable changes, one line in `globals.css`. To change a weight or a size, edit one token. Components say what the text is (`<h2>`, `<button>`, `text-title`, `text-body`, `font-button`) and never how it looks.

## `lib/fonts.ts`

```ts
import { Gentium_Plus, Geist_Mono, Roboto_Slab, Space_Grotesk } from "next/font/google";

const subsets = ["latin", "latin-ext"];

export const titleFont  = Space_Grotesk({ variable: "--font-space-grotesk", subsets, weight: "600", display: "swap" });
export const buttonFont = Roboto_Slab({   variable: "--font-roboto-slab",   subsets, weight: "500", display: "swap" });
export const bodyFont   = Gentium_Plus({  variable: "--font-gentium-plus",  subsets, weight: ["400", "700"], display: "swap" });
export const monoFont   = Geist_Mono({    variable: "--font-geist-mono",    subsets: ["latin"] });

/** One class string for <html>: it only defines the CSS variables. */
export const fontVariables = [titleFont, buttonFont, bodyFont, monoFont].map((font) => font.variable).join(" ");
```

`next/font` needs its loaders at module scope with literal options, which is why the options are not computed. The module is imported by the root layout only. `Geist_Mono` stays because it is already loaded (`--font-mono`); nothing uses it today.

## `globals.css`

Font tokens in `:root` (the job, not the typeface):

```css
--family-title:  var(--font-space-grotesk), "Segoe UI", system-ui, sans-serif;
--family-button: var(--font-roboto-slab), Georgia, "Times New Roman", serif;
--family-body:   var(--font-gentium-plus), Georgia, "Times New Roman", serif;
--weight-title: 600;  --weight-button: 500;  --weight-body: 400;
```

Tailwind mapping in `@theme inline`: `--font-sans: var(--family-body)`, `--font-display: var(--family-title)`. Two custom utilities carry a family and its weight together:

```css
@utility font-title  { font-family: var(--family-title);  font-weight: var(--weight-title); }
@utility font-button { font-family: var(--family-button); font-weight: var(--weight-button); }
```

Base layer:

```css
body { font-family: var(--family-body); font-weight: var(--weight-body); }
h1, h2, h3, h4 { font-family: var(--family-title); font-weight: var(--weight-title); }
button { font-family: var(--family-button); font-weight: var(--weight-button); }
```

A `Link` or `a` that looks like a button (the items of the navigation bar) gets `font-button`. Form fields keep the body family because Tailwind's preflight makes them `font: inherit`.

Size tokens, 25% larger (the `@theme inline` lines that expose them do not change):

| Token | Before | After | Line height |
| --- | --- | --- | --- |
| `--text-title` | 1.25rem | 1.5625rem | 2.1875rem |
| `--text-body` | 1.0625rem | 1.328rem | 1.875rem |
| `--text-button` | 1.0625rem | 1.328rem | 1.875rem |
| `--text-caption` | 0.9375rem | 1.172rem | 1.5625rem |
| `--text-metric` | 2.75rem | 3.4375rem | 3.75rem |

The big number of a `NumberCard` is title text: it gets `font-title` next to `text-metric`.

## Moving the fixed sizes onto the tokens

56 uses of `text-xs`, `text-sm`, `text-base`, `text-lg` and `text-xl` go away. The rule is by role, not by size:

| Was | Becomes, for a button label | Becomes, for a title | Becomes otherwise |
| --- | --- | --- | --- |
| `text-xs`, `text-sm` | `text-button` | not applicable | `text-caption` |
| `text-base`, `text-lg` | `text-button` | `text-title` | `text-body` |
| `text-xl` | `text-button` | `text-title` | `text-title` |

A script lists every use with its element, a person decides the role of the ones that are not obvious (a `span` inside a button is button text, a `p` is body text, a `h1` to `h4` is a title). `font-bold` on a title or a button label is removed, because the weight comes from the token. `font-bold` on body text is kept where it stresses a word (it is 700, which is loaded). `font-medium` is removed (it would draw as 400) and `font-semibold` becomes `font-bold` or nothing, case by case.

## Contrast

Computed ratios of today's footer on white: secondary text 4.76, copyright 2.52, active badge 2.18, pending badge 4.76. Changes:

- `--color-neutral-500` goes from `#64748b` to `#475569` (7.6:1 on white). It is the secondary text colour everywhere, so the whole interface gets it.
- The copyright line moves from `text-neutral-400` to `text-neutral-500`.
- The active and approved badge moves from `text-green-500` to `text-green-800` (on `bg-green-50`), the pending badge from `text-yellow-700` to `text-yellow-800` (on `bg-yellow-50`).
- The footer uses `text-caption` for its lines and `text-body` for the user name.

`lib/contrast.ts` is not needed in the app. The test computes the ratio from the hex values of the Tailwind colours that the footer uses (a small table in the test), so that a colour change that lowers the contrast fails the test.

## Things that depend on text size

- **Navigation bar.** The labels grow 25% and the bar fits fewer items. It was measured again with the headless browser (natural width of the row, per role and language): about 1050 to 1220 px for the operator and the platform administrator, and about 1440 px for the seven items of the institution administrator without the word "Messenger" (about 1570 px with it). So `NavigationBar` has two sets of classes, chosen by the number of items: up to six items, the row from 1280 px and the word "Messenger" with it; more than six, the row from 1536 px and the word from 1600 px. Below its width the bar is the menu button. The container has no maximum width, because the row of the administrator is wider than the old 96 rem.
- **Buttons.** `Button` has `h-8`. A 1.328rem label needs a taller box, so the height becomes `min-h-10` with vertical padding and `whitespace-nowrap`, and nothing else in the component changes.
- **Charts.** `GraphCard` has fixed margins for the axes (`MARGIN`, `MIN_MONTH_WIDTH`, the position of the month labels). They were checked at the new caption size in the browser and fit. In `CircularCard` the legend rows wrap (the value and the percentage go to the next line when the name needs the room), and in `BarCard` the names under the bars wrap and are hyphenated, instead of being cut with an ellipsis, which hid "Activos" as "Acti..." at the new size.
- **Dialogs and tables.** Their widths are set in `rem` or in percent, so the text wraps inside them. They are looked at, not changed, unless something is cut.

## Tests

- `globals.test.ts`: the new size tokens and line heights, the family and weight tokens, the two utilities, the base layer rules, and that `layout.tsx` imports `fontVariables` from `@/lib/fonts` and has no `next/font` call.
- `fonts.test.ts`: reads `lib/fonts.ts` and checks the three typefaces, their weights (600, 500, 400 and 700), the subsets and `display: "swap"`.
- `typographyRules.test.ts` (scans the source like `hardCodedText.test.ts`): no `font-sans`, `font-serif`, `font-mono`, `font-family` or font name in a component; no `text-xs` to `text-2xl`; no `font-medium` or `font-semibold`; no `font-bold` on an element whose tag is `h1` to `h4` or `button`.
- `footerContrast.test.ts`: the contrast ratio of every text and background pair of the footer is at least 4.5:1, and `neutral-500` on white is at least 7:1.
- The headless browser measures the navigation bar for the three roles, both languages and ten widths (the script used for the previous change), and takes screenshots of the login page, the bar and the dashboard.

## Risks

- A typeface with a larger x-height or width (Roboto Slab) makes the buttons wider than the size alone suggests. That is why the bar is measured with the real typeface and not estimated.
- Gentium Plus is a book typeface. At 1.328rem it is as large as 21 px. If it looks too large next to Space Grotesk, the body token is the one line to change.
- `next build` downloads the three typefaces from Google Fonts. It fails offline, like it did with Inter.
