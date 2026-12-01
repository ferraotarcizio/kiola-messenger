# Design Document

## Overview

A new backend module `dashboard` answers one question: "what are my numbers?". It reads the existing tables and writes nothing. The frontend page asks the endpoint on the server, with the session token, and renders the cards of the `dashboard-cards` spec from the answer.

```text
backend/app/modules/dashboard/
  router.py      GET /dashboard/summary
  schemas.py     InstitutionSummary, PlatformSummary, DashboardResponse
  service.py     institution_summary(), platform_summary()

frontend/src/
  types/dashboard.ts                    (the shape of the summary)
  lib/api/dashboard.ts                  (server-side call of the endpoint)
  lib/dashboard.ts                      (summary -> props of the cards, and the colours)
  components/dashboard/DashboardOverview.tsx   (renders the cards of a summary)
  components/dashboard/DashboardContent.tsx    (async: token, call, error states)
  app/dashboard/page.tsx                (Suspense around DashboardContent)
```

The module follows the layout of the other business modules. No model and no migration change.

## The endpoint

`GET /dashboard/summary`, mounted in `api_router.py`, depends on `get_caller_identity`. That dependency already accepts `admin`, `operator` and `admin_major` (the three roles that have a profile) and answers the standard 401 to the rest. The router then picks the scope:

- `admin_major`: `platform_summary(db, now)`.
- `admin` and `operator`: `institution_summary(db, identity.institution_id, now)`.

`now` is `datetime.now(UTC)`, passed in so that a test can fix the date. The answer is `DashboardResponse` (the envelope with `data`), `local: "dashboard_summary"`. Business and unexpected errors use the envelope, with only the class name for unexpected ones, like the other routers.

## Schemas

`data` is one of two objects, told apart by `scope`:

```text
InstitutionSummary  scope: "institution", year: int
  conversations: { solved_this_year, unsolved_this_year, awaiting_attention }
  groups:        { active, inactive }
  contacts:      { active, inactive }
  messages:      { received: (int|null)[12], sent: (int|null)[12], failed: (int|null)[12] }
  documents:     int

PlatformSummary     scope: "platform"
  institutions:   { pending, approved, rejected, suspended }
  contacts_total, groups_total: int
  messages:       { received, sent, failed }          (three integers, all time)
```

`DashboardResponse.data` is `Annotated[InstitutionSummary | PlatformSummary, Field(discriminator="scope")] | None`.

## Queries

Every figure is a conditional aggregate (`count(*) FILTER (WHERE ...)`), so a table is read once whatever the number of rows.

**Institution scope (5 statements):**

1. Conversations: `SELECT count(*) FILTER (status = SOLVED AND last_message_at >= :year_start AND last_message_at < :next_year), count(*) FILTER (status = UNSOLVED AND last_message_at in the year), count(*) FILTER (status = UNSOLVED) FROM conversations WHERE institution_id = :id`.
2. Groups: `count(*) FILTER (status = ACTIVE)` and `FILTER (status <> ACTIVE)` from `groups` of the institution.
3. Contacts: `count(*) FILTER (is_active AND opted_out_at IS NULL)` and the opposite, from `contacts` of the institution.
4. Messages by month: `messages JOIN conversations ON conversations.id = messages.conversation_id WHERE conversations.institution_id = :id AND messages.created_at in the year`, grouped by `date_part('month', messages.created_at AT TIME ZONE 'UTC')`, with three `FILTER`s: `direction = INBOUND`; `direction = OUTBOUND AND delivery_status IN (SENT, DELIVERED)`; `delivery_status = FAILED`. At most 12 rows come back, and Python fills the months that have no row.
5. Documents: `count(*) FROM documents WHERE institution_id = :id AND status <> FAILED`.

The enums are stored by member name (`'SOLVED'`), and SQLAlchemy compares them by enum member, so no raw string is written.

**Platform scope (4 statements):** institutions grouped by `status`; one statement for `count(*)` of contacts and of groups (two scalar subqueries); and one for the three message counts over the whole `messages` table with the same three `FILTER`s.

**Months.** Months after the current one are `null`. The current month and the earlier ones are the count, or 0.

**Indexes.** The conversations are read through `ix_conversations_institution_status_last (institution_id, status, last_message_at)`, which is the shape of the first query. Messages are reached through `ix_messages_conversation_created`. No index is added. The platform totals scan the whole `messages` table (see Known Limits).

## Frontend

**Data layer.** `lib/api/dashboard.ts` is server-only. `getDashboardSummary(token)` calls `{NEXT_PUBLIC_API_BASE_URL}/dashboard/summary` with `Authorization: Bearer`, `cache: "no-store"`, and returns the envelope. A network failure becomes `{ success: false, message: "O serviço não está disponível. Tente mais tarde." }`. `types/dashboard.ts` holds the shape of the summary.

**Mapping (`lib/dashboard.ts`).** Pure functions, so they can be tested without React:

- `COLORS`: the colours of Requirement 6.1, as hexadecimal values (a CSS variable in an SVG attribute is not reliable, so the values of `globals.css` are repeated here with a comment).
- `institutionCards(summary)`: the props of each card (titles, legends, items, series). Future months are `null` in the series, so the line stops.
- `platformCards(summary)`.
- `sum(...)`: the total used as `totalNumber`.

**`DashboardOverview`.** A synchronous component that takes the summary and returns `<DashboardCards ariaLabel="Resumo">` with the cards of its scope. The spans are `className`s such as `lg:col-span-2`. Being synchronous, it can be tested with Vitest.

**`DashboardContent`.** An `async` Server Component. It reads the token with `getSessionToken()` (dynamic API), calls `getDashboardSummary`, and returns `DashboardOverview` or the error block. It has to sit inside `Suspense`, because `cacheComponents` is on and reading `cookies()` would otherwise block the shell (the layout does the same). `app/dashboard/page.tsx` keeps the name `DashboardPage` and renders `<Suspense fallback={...}><DashboardContent /></Suspense>`. It shows no visible title, because the cards speak for themselves, and keeps an `h1` for screen readers (`sr-only`), since a page needs one. The loading text and the error block have the width of the cards container (60%, 85% and 99.6%).

## Design Decisions

- **One endpoint, one request.** The page needs about twenty numbers. One call with a handful of aggregate queries is cheaper than twenty calls and keeps the numbers of a page consistent with each other.
- **Aggregates in the database, not in Python.** `FILTER` counts read each table once, and the rule against reading row by row is met by construction.
- **The role is decided by the backend.** The page draws what `scope` says. The role decoded from the cookie is for display only, and a forged cookie cannot show platform numbers because the backend decides the scope from the verified JWT.
- **Server-side fetch, no new proxy.** The token is in an httpOnly cookie that the server can read, so the page does not need a route handler. The numbers are in the first HTML, and there is no loading state in the browser.
- **Conversations, not messages, for resolved and unsolved.** The status belongs to the conversation. The label of the axis says "conversas" so that the chart does not claim to count messages.
- **"Por atender" is every `UNSOLVED` conversation now.** The bar counts only this year, so the two numbers differ and answer two questions: "how was this year" and "what waits for a person now".
- **Future months are `null`.** A line that falls to 0 after the current month would look like a collapse.
- **Pending messages are left out.** They are not sent yet, so they are neither sent nor failed.
- **Institutions as a `BarCard`.** Four states compared side by side read better than one number, and the total goes in the title.
- **UTC for the year and the months.** The institution has no time zone, and UTC is the one clock all of them share. A message sent late on 31 December in Maputo (UTC+2) can fall in January in UTC only after 22:00 UTC, which is a small effect.

## Error Handling

- The backend answers business and unexpected errors in the envelope, and authorisation failures with the 401 `permission` envelope.
- The page shows `message` in a `role="alert"` block when `success` is false, and "Sessão inválida. Inicie sessão novamente." when there is no token.

## Known Limits

- The platform message totals count the whole `messages` table at every visit. That is cheap for now. When the table is large, the totals can be cached for a minute or kept in counters.
- Numbers are not refreshed while the page is open.
- `DashboardContent` and the page are `async` Server Components, which Vitest does not run. They are checked with `tsc`, `eslint` and `next build`, and what they decide is in `lib/dashboard.ts` and `DashboardOverview`, which are tested.
- The look of the page on a real screen is checked when it is opened.
