# Requirements Document

## Introduction

The dashboard page shows the cards of the `dashboard-cards` spec with real numbers. What it shows depends on who is logged in: an `admin` or an `operator` sees the figures of their institution, and an `admin_major` sees the figures of the whole platform. One new backend endpoint computes all the numbers of the caller in a few aggregate queries, and the page renders the cards from its answer.

## Glossary

- **Summary**: the answer of `GET /dashboard/summary`: the numbers for one scope.
- **Scope**: `institution` (an `admin` or an `operator`, confined to their institution by the JWT) or `platform` (an `admin_major`, every institution).
- **Conversation status**: `SOLVED` or `UNSOLVED`, a property of the conversation and not of a message. `UNSOLVED` means a person has to attend it (the AI escalated it, the AI was unavailable, or an operator reopened it).
- **This year**: the current calendar year in UTC, from 1 January 00:00 to 1 January of the next year.
- **Envelope**: the response shape `{success, message, local}`, extended with `data`.

## Requirements

### Requirement 1: The endpoint and its scope

**User Story:** As a user of the dashboard, I want one request that gives the numbers I am allowed to see.

#### Acceptance Criteria

1. WHEN `GET /dashboard/summary` is called by an `admin` or an `operator` THEN the system SHALL return the summary of the `institution` scope, with `scope: "institution"`. The institution SHALL come from the JWT only.
2. WHEN it is called by an `admin_major` THEN the system SHALL return the summary of the `platform` scope, with `scope: "platform"`.
3. WHEN the token is missing, invalid, expired or of any other role THEN the system SHALL return the standard 401 with `local: "permission"`.
4. THE answer SHALL use the Kiola envelope with `local: "dashboard_summary"` and the numbers in `data`.
5. THE number of statements SHALL be constant (at most 5 for the institution scope and 4 for the platform scope), whatever the number of rows, and the endpoint SHALL NOT read rows one by one.
6. THE endpoint SHALL change nothing in the database.

### Requirement 2: Summary of an institution

**User Story:** As an admin or an operator, I want to see how my institution is doing.

#### Acceptance Criteria

1. `conversations.solved_this_year` and `conversations.unsolved_this_year` SHALL count the conversations of the institution with `last_message_at` this year, by status.
2. `conversations.awaiting_attention` SHALL count every conversation of the institution that is `UNSOLVED` now, from any year.
3. `groups.active` and `groups.inactive` SHALL count the groups of the institution by status.
4. `contacts.active` SHALL count the contacts that are active and have not opted out (`is_active` and no `opted_out_at`), and `contacts.inactive` SHALL count the others.
5. `messages` SHALL give, for each of the twelve months of this year, `received` (inbound messages), `sent` (outbound messages that the provider accepted, that is `SENT` or `DELIVERED`) and `failed` (outbound messages `FAILED`). Outbound messages that are still `PENDING` SHALL NOT be counted. A message belongs to the month of its `created_at` in UTC.
6. A month that has not started yet SHALL be `null` and not 0, so that a line stops at the current month instead of falling to 0. A month that has started and has no message SHALL be 0.
7. `documents` SHALL count the documents of the institution whose status is not `FAILED`.
8. `year` SHALL be the number of this year.
9. NOTHING of another institution SHALL be counted.

### Requirement 3: Summary of the platform

**User Story:** As the platform admin, I want to see the size of the whole platform.

#### Acceptance Criteria

1. `institutions` SHALL count every institution by status: `pending`, `approved`, `rejected` and `suspended`, and the four SHALL be present even when 0.
2. `contacts_total` and `groups_total` SHALL count every contact and every group of the platform.
3. `messages` SHALL give `received`, `sent` and `failed` for every institution, from the start, with the same definitions as in Requirement 2.5.

### Requirement 4: The page for an admin or an operator

**User Story:** As an admin or an operator, I want the dashboard to open on my numbers.

#### Acceptance Criteria

1. THE page SHALL render a `DashboardCards` with these cards, in this order:
   - `NumberCard` "Documentos" with `documents`.
   - `NumberCard` "Por atender" with `awaiting_attention`.
   - `BarCard` "Estado das conversas", `xLegend` "Valores deste ano", `yLegend` "Número de conversas", with the bars "Resolvidas" (green) and "Não resolvidas" (red).
   - `CircularCard` "Grupos", `totalNumber` the total of groups, with "Activos" (green) and "Inactivos" (grey).
   - `CircularCard` "Contactos", `totalNumber` the total of contacts, with "Activos" (green) and "Inactivos" (grey).
   - `GraphCard` "Mensagens por mês", `xLegend` "Meses", `yLegend` "Número de mensagens", with the series "Recebidas", "Enviadas" and "Falhadas".
2. THE spans on a screen of 1024 px or more SHALL be: the two `NumberCard` two columns each, the `BarCard` two columns, each `CircularCard` one column, and the `GraphCard` the whole row (four columns).
3. THE `BarCard` SHALL use the three first numbers of `conversations` as stated in Requirement 2.1, and its y legend says "conversas" because the status belongs to a conversation.

### Requirement 5: The page for the platform admin

**User Story:** As the platform admin, I want the dashboard to open on the numbers of the platform.

#### Acceptance Criteria

1. THE page SHALL render a `DashboardCards` with these cards, in this order:
   - `BarCard` "Instituições (N)", where N is the total of institutions, `xLegend` "Estado", `yLegend` "Número de instituições", with the bars "Pendentes", "Aprovadas", "Rejeitadas" and "Suspensas".
   - `NumberCard` "Contactos" with `contacts_total`.
   - `NumberCard` "Grupos" with `groups_total`.
   - `CircularCard` "Mensagens", `totalNumber` the sum of the three, with "Recebidas", "Enviadas" and "Falhadas".
2. THE spans on a screen of 1024 px or more SHALL be: the `BarCard` two columns, and each other card one column.

### Requirement 6: Colours, text and states of the page

**User Story:** As a user, I want a dashboard that is clear when something is missing or wrong.

#### Acceptance Criteria

1. THE colours SHALL be the same for the same meaning: green `#16a34a` for resolved, active and approved; red `#dc2626` for not resolved and failed; grey `#64748b` for inactive and suspended; amber `#d97706` for pending; rejected SHALL be a dark red `#991b1b`; received SHALL be `#0f766e`; sent SHALL be `#2563eb`.
2. EVERY text SHALL be in Portuguese and every number SHALL be formatted by the cards.
3. WHEN the endpoint answers with `success: false` or cannot be reached THEN the page SHALL show the message in a block with `role="alert"` and no cards.
4. WHEN the session has no token THEN the page SHALL show the message "Sessão inválida. Inicie sessão novamente.".
5. THE page SHALL decide what to draw from the `scope` of the summary, not from the claims decoded in the browser, because the backend is the authority.
6. THE page SHALL load the numbers when it opens and SHALL NOT refresh them by itself.
7. THE page SHALL show no visible title. It SHALL keep a heading "Dashboard" for screen readers only, and the loading text and the error block SHALL have the width of the cards container.
