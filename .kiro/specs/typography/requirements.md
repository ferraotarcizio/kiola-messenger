# Requirements Document

## Introduction

The interface gets three typefaces with one job each, larger text, and text colours that are easy to read. Space Grotesk (600) sets the titles and the big card numbers, Roboto Slab (500) sets the text of buttons, and Gentium Plus (400) sets everything else. The typefaces, their weights and the sizes are defined in one place each, so that changing one is a change in one file and no component names a typeface or a weight.

## Glossary

- **Title text**: `h1` to `h4`, the titles of cards and dialogs, and the big number of a `NumberCard` (`text-metric`).
- **Button text**: the label of the `Button` component (every variant), of the items and sub-links of the navigation bar, of the language button and of the logout button, and of any native `<button>`.
- **Body text**: every other text, including form fields, tables, messages, the footer and chart axes.
- **Font token**: a CSS custom property in `globals.css` that names a typeface (`--family-title`, `--family-body`, `--family-button`) or a weight (`--weight-title`, `--weight-body`, `--weight-button`).
- **Size token**: `--text-title`, `--text-body`, `--text-button`, `--text-caption`, `--text-metric`, each with its line height.
- **Contrast ratio**: the WCAG 2.x ratio between a text colour and its background. The minimum for normal text is 4.5:1.

## Requirements

### Requirement 1: One typeface for each job

**User Story:** As a user, I want titles, buttons and text to be easy to tell apart.

#### Acceptance Criteria

1. Title text SHALL use Space Grotesk, weight 600.
2. Button text SHALL use Roboto Slab, weight 500.
3. Body text SHALL use Gentium Plus, weight 400. Weight 700 SHALL also be loaded, for the few places that need emphasis, so that the browser never fakes a bold.
4. Text in form fields (`input`, `textarea`, `select`) and placeholders SHALL be body text.
5. Each typeface SHALL load the `latin` and `latin-ext` subsets, so that the accents of Portuguese are drawn by the typeface and not by a fallback.
6. Each typeface SHALL have a generic fallback family (`sans-serif` or `serif`) that is used while it loads, with `display: swap`.

### Requirement 2: Typefaces and weights are defined once

**User Story:** As a developer, I want to change a typeface or a weight in one place.

#### Acceptance Criteria

1. The three typefaces SHALL be loaded in ONE module, `src/lib/fonts.ts`, which exports the font objects and the single class string that puts their CSS variables on `<html>`. The root layout SHALL import that string and SHALL NOT call `next/font` itself.
2. `globals.css` SHALL map the loaded variables to the font tokens (`--family-title`, `--family-body`, `--family-button`) and SHALL hold the weights (`--weight-title: 600`, `--weight-body: 400`, `--weight-button: 500`).
3. Tailwind SHALL expose them as `font-sans` (body), `font-display` and the utilities `font-title` and `font-button`. A utility that sets a typeface SHALL set its weight with it.
4. `h1` to `h4` SHALL get the title typeface and weight from the base layer, and `button` SHALL get the button typeface and weight from the base layer, so that most components need no class.
5. NO component SHALL name a typeface (`font-sans`, `font-serif`, `font-mono`, `font-family`, a font name). A test SHALL fail when one does.
6. NO component SHALL use `font-medium` or `font-semibold`, because Gentium Plus has only the weights 400 and 700. `font-bold` SHALL NOT be used on title text or on button text, because their weight comes from the tokens.

### Requirement 3: Larger text, from the tokens

**User Story:** As a user, I want text that is easy to read.

#### Acceptance Criteria

1. The size tokens SHALL be 25% larger than before: title 1.5625rem, body 1.328rem, button 1.328rem, caption 1.172rem and metric 3.4375rem, each with a line height in proportion (title 2.1875rem, body 1.875rem, button 1.875rem, caption 1.5625rem, metric 3.75rem).
2. EVERY text SHALL take its size from a size token. The utilities `text-xs`, `text-sm`, `text-base`, `text-lg`, `text-xl` and `text-2xl` SHALL NOT be used in a component. A test SHALL fail when one is.
3. The tokens SHALL be used by role: `text-title` for titles, `text-body` for body text, `text-button` for button text, `text-caption` for secondary and small text (hints, table captions, the footer, chart axes), `text-metric` for the number of a `NumberCard`.
4. Anything that is sized from the text size (chart margins, label widths, the number of columns that fit) SHALL still draw without clipping or overlapping at the new sizes.

### Requirement 4: Layout still fits

**User Story:** As a user, I want the larger text not to break the screens.

#### Acceptance Criteria

1. THE navigation bar SHALL show no wrapped text, no overlapping items and no horizontal scroll for any role, in both languages, at every width from 1024 px to 1920 px. Where the items no longer fit, the bar SHALL switch to the menu button at a larger width.
2. THE buttons SHALL keep their text on one line (`whitespace-nowrap`), and their height SHALL follow the larger text.
3. THE cards of the dashboard SHALL keep their text inside the card at 1024 px, 1280 px and 1920 px.

### Requirement 5: Text that is easy to read

**User Story:** As a user, I want clear contrast between the text and its background.

#### Acceptance Criteria

1. EVERY text of the footer SHALL have a contrast ratio of at least 4.5:1 with its background: the secondary text, the links, the copyright line and the status badge in each of its states.
2. THE secondary text colour (`neutral-500`) SHALL be dark enough to give at least 7:1 on white.
3. THE footer SHALL use the size tokens (`text-caption`, `text-body`) and no fixed size.
4. A test SHALL compute the contrast ratio of the text and background colours of the footer and fail when one is under 4.5:1.

### Requirement 6: Quality

**User Story:** As a developer, I want the change to be safe to merge.

#### Acceptance Criteria

1. THE tests of the size tokens and of the typefaces in `globals.test.ts` SHALL be updated to the new values and to the central module.
2. THERE SHALL be tests that fail when a component names a typeface, uses a fixed size utility, or uses `font-medium` or `font-semibold`.
3. `tsc`, `eslint`, `vitest run` and `next build` SHALL pass.
4. THE login page, the navigation bar and the dashboard SHALL be checked in a real browser at the widths of Requirement 4.
