# Requirements Document

## Introduction

The web interface becomes bilingual: Portuguese of Portugal (pt-PT) and British English (en-GB). The language is part of the URL (`/pt/...` and `/en/...`). On a first visit it is chosen from the browser language, with English as the fallback. The user can change it with a language button in the navigation bar and on the public pages, and the choice is remembered. Only the frontend changes. Backend messages and emails stay in English, and SMS replies are not touched.

## Glossary

- **Locale**: `pt` or `en`. It is the first segment of the URL and the key of a dictionary.
- **Locale tag**: `pt-PT` or `en-GB`. It is used for `<html lang>` and for `Intl` formatting.
- **Dictionary**: the JSON file with every text of one locale.
- **Language cookie**: `kiola_locale`, written when the user picks a language with the button.
- **Backend text**: the `message` of the Kiola envelope and the text of the emails sent by the backend.
- **Frontend text**: any text written by the frontend itself (labels, placeholders, `aria-label`, titles, validation and feedback messages, chart legends, page metadata).

## Requirements

### Requirement 1: Supported languages and detection

**User Story:** As a visitor, I want the site to open in my language without having to look for a setting.

#### Acceptance Criteria

1. THE system SHALL support exactly two locales: `pt` (tag `pt-PT`) and `en` (tag `en-GB`).
2. WHEN a request has no locale in the URL THEN the system SHALL choose the locale in this order: a valid language cookie, then the `Accept-Language` header, then `en`.
3. WHEN reading `Accept-Language` THEN the system SHALL respect the quality values and take the first supported language in order of preference. Any tag whose primary language is `pt` (such as `pt-BR`, `pt-AO` or `pt-MZ`) SHALL give `pt`, and any tag whose primary language is `en` SHALL give `en`. Other languages SHALL be ignored, and when none is supported the result SHALL be `en`.
4. WHEN the language cookie holds a value that is not a supported locale THEN the system SHALL ignore it.

### Requirement 2: The locale in the URL

**User Story:** As a user, I want a link to keep the language it was shared in.

#### Acceptance Criteria

1. EVERY page route SHALL live under `/{locale}/...`, for example `/pt/login` and `/en/dashboard/contacts/list`.
2. WHEN a page path has no locale THEN the system SHALL redirect to the same path with the chosen locale (Requirement 1.2), keeping the query string. The path `/` SHALL redirect to `/{locale}/login`.
3. THE system SHALL NOT add a locale to `/api/**`, to `/_next/**` or to any path with a file extension.
4. EVERY internal link, redirect and `router.push` or `router.replace` call SHALL keep the active locale.
5. `<html lang>` SHALL be the locale tag of the page, and the page metadata (title and description) SHALL be in the language of the page.
6. THE session SHALL NOT depend on the locale. The `kiola_session` cookie and the `/api/**` routes SHALL work as before, and changing language SHALL NOT end the session.

### Requirement 3: Choosing the language

**User Story:** As a user, I want to change the language whenever I need to and be sure it stays changed.

#### Acceptance Criteria

1. THE navigation bar SHALL show a language button, on desktop and in the mobile menu. The button SHALL show a globe icon and the name of the OTHER language, written in that language: "English" on a Portuguese page and "Português" on an English page.
2. THE public pages (login, register and operator registration) SHALL show the same button in their menu.
3. THE language name on the button SHALL carry the `lang` attribute of its own language, and the accessible name of the button SHALL say what it does and contain the visible text: "Mudar o idioma para English" or "Switch language to Português".
4. WHEN the button is activated THEN the system SHALL write the language cookie (one year, `path=/`, `SameSite=Lax`) and SHALL open the same page, with the same path, query and hash, under the other locale. One activation SHALL be enough: there is no list to open.
5. THE button SHALL be a native `button`, so that Enter and Space activate it.

### Requirement 4: Dictionaries

**User Story:** As a developer, I want a missing translation to be caught before it reaches a user.

#### Acceptance Criteria

1. THERE SHALL be one JSON dictionary per locale, with the same structure, grouped by area of the product.
2. THE type of a dictionary SHALL come from the English file, so that a key that is missing in the Portuguese file fails type checking.
3. A text with values SHALL use named placeholders such as `{count}`. A text that depends on a quantity SHALL have a singular and a plural form, chosen with `Intl.PluralRules` for the locale tag.
4. Server Components SHALL read the dictionary with a server helper that takes the locale from the URL. Client Components SHALL read it with a hook. Only the dictionary of the active locale SHALL be sent to the browser.
5. A test SHALL fail when the two dictionaries have different keys, or when the same key has different placeholders in the two files.

### Requirement 5: Every screen is translated

**User Story:** As a user, I want no part of the interface to stay in the other language.

#### Acceptance Criteria

1. EVERY frontend text SHALL come from the dictionary. This covers pages, components, helpers and hooks, and includes `aria-label`, `title`, `alt`, placeholders, empty states, loading texts, confirmation dialogs, snackbars and form validation.
2. NO component, page, helper or hook SHALL hold hard-coded Portuguese or English text. A test SHALL fail when an accented Latin character appears in the source outside the dictionaries, the tests and an allow-list.
3. A helper that builds texts when its module loads (menu items, dashboard card titles, chart legends, document status labels) SHALL become a function that takes the dictionary.
4. THE brand name "Kiola Messenger" SHALL NOT be translated.
5. EVERY frontend text that is created when a request fails (network failure, service unavailable, invalid session) SHALL be translated.

### Requirement 6: Backend text, emails and SMS stay as they are

**User Story:** As the owner of the project, I want the evaluators to see English from the backend and the SMS flow unchanged.

#### Acceptance Criteria

1. WHEN the backend answers with a `message` THEN the frontend SHALL show it as received, in English, whatever the language of the page.
2. THE emails (verification code and operator invitation) SHALL stay in English, and no `locale` field SHALL be added to any request.
3. THE backend, the database and the SMS and AI behaviour SHALL NOT change.
4. THE frontend SHALL NOT decide anything by comparing the text of a translated message.

### Requirement 7: Formats follow the language

**User Story:** As a user, I want numbers and dates written the way I read them.

#### Acceptance Criteria

1. EVERY number, date and time SHALL be formatted with `Intl` and the locale tag of the page. No call SHALL have a fixed locale.
2. THE month labels of the charts SHALL come from the dictionary, in short form and with a fixed length: "Jan, Fev, Mar, Abr, Mai, Jun, Jul, Ago, Set, Out, Nov, Dez" in Portuguese and "Jan, Feb, Mar, Apr, May, Jun, Jul, Aug, Sep, Oct, Nov, Dec" in English.
3. THE text alternatives of the cards and charts (`aria-label` and `title`) SHALL be in the language of the page.
4. WHEN the user adds a country THEN the list SHALL show the Portuguese name in the Portuguese interface where the `world-countries` data has one, and the English name otherwise. The name that is saved SHALL NOT change.

### Requirement 8: Wording

**User Story:** As a user, I want text that sounds natural in my language.

#### Acceptance Criteria

1. THE Portuguese SHALL be pt-PT. Terms that are Brazilian today SHALL be replaced, for example "Senha" by "Palavra-passe", "Registrar" by "Registar" and "Esqueci minha senha" by "Esqueci-me da palavra-passe".
2. THE Portuguese SHALL keep the spelling already used in the project (before the 1990 Orthographic Agreement), for example "Contactos", "actualizado" and "Activos".
3. THE English SHALL be British, for example "organisation", "authorised" and "colour".
4. THE same concept SHALL have the same word everywhere in a language. The agreed terms are listed in the design.

### Requirement 9: Quality

**User Story:** As a developer, I want the change to be safe to merge.

#### Acceptance Criteria

1. THE existing tests that read visible text SHALL run with an explicit locale and keep their assertions' meaning.
2. THERE SHALL be tests for: choosing the locale (cookie, `Accept-Language`, fallback), adding and removing the locale from a path, the redirect decision, the formatters and the plural helper, the language button, the dictionary comparison and the hard-coded text check.
3. `tsc`, `eslint`, `vitest run` and `next build` SHALL pass, and the build SHALL generate both locales.
4. EVERY page SHALL open in both languages without a missing key or a layout break.
