# Countries Module Specification

## Overview

Billing module for countries and currencies management: backend (model,
API) and frontend (dashboard pages for adding and listing countries,
accessible from the "Países" menu item for `admin_major`).

## Backend

### Model: Country

| Column        | Type         | Description                          |
| ------------- | ------------ | ------------------------------------ |
| id            | UUID         | Auto-generated PK                    |
| name          | VARCHAR(150) | Country name (e.g., "Portugal")      |
| code          | VARCHAR(2)   | ISO 3166-1 alpha-2 code (e.g., "PT") |
| currency_name | VARCHAR(50)  | Currency name (e.g., "Euro")         |
| currency_code | VARCHAR(3)   | ISO 4217 code (e.g., "EUR")          |
| status        | ENUM         | `active` or `inactive`               |

### API Endpoints

#### GET /billing/countries

List all active countries. **Public endpoint, no role required.**

```json
{
  "success": true,
  "message": "Countries retrieved successfully!",
  "local": "list_countries",
  "data": [
    {
      "id": "uuid",
      "name": "Portugal",
      "code": "PT",
      "currency_name": "Euro",
      "currency_code": "EUR",
      "status": "active"
    }
  ]
}
```

#### POST /billing/countries

Add a new country. **Restricted to `admin_major` role.**

Request: `{ "name", "code", "currency_name", "currency_code" }`. Created
with `status = active`.

#### PATCH /billing/countries/{country_id}/reactivate

`inactive` → `active`. **Restricted to `admin_major` role.**

#### PATCH /billing/countries/{country_id}/deactivate

`active` → `inactive`. **Restricted to `admin_major` role.**

### Backend Files

- `backend/app/modules/billing/__init__.py`
- `backend/app/modules/billing/enums.py` - CountryStatus enum
- `backend/app/modules/billing/models.py` - Country model
- `backend/app/modules/billing/schemas.py` - CountryResponse, CountryListResponse, CountryCreateRequest, CountryDetailResponse
- `backend/app/modules/billing/service.py` - list_countries(), get_country_by_id(), create_country(), set_country_status()
- `backend/app/modules/billing/router.py` - GET/POST /billing/countries, PATCH .../reactivate, PATCH .../deactivate

### Backend Status

- [x] Model created
- [x] Router implemented (list, add, reactivate, deactivate)
- [x] Admin-only routes protected with `Security.permission("admin_major")`
- [x] Alembic migration created (`1bc79f618e73_create_countries_table_and_link_.py`)
- [x] Data populated

### Bug Fix: `countries` table never created

**Root causes found (2026-11-20):**

1. `alembic/env.py` never imported `app.modules.billing.models`, so
   `Country` was never registered on `Base.metadata` — Alembic autogenerate
   could not see it at all.
2. `Country.institutions = relationship(back_populates="country")` had no
   matching side on `Institution` (which only had a free-text
   `country: str` column, unrelated to the `Country` table), an invalid/
   inconsistent relationship configuration.

**Fix:**

- `alembic/env.py`: added `from app.modules.billing.models import Country`.
- `institutions/models.py`: replaced the free-text `country: str` column
  with a real FK `country_id -> countries.id` + `relationship(back_populates="institutions")`,
  completing the bidirectional relationship.
- `institutions/schemas.py`, `service.py`, `router.py`: renamed
  `institution_country: str` to `institution_country_id: str` (UUID of an
  existing `Country` row) throughout the registration flow.
- Generated and applied migration `1bc79f618e73`: creates `countries`,
  adds `institutions.country_id` (FK, named constraint
  `fk_institutions_country_id_countries`), drops `institutions.country`.
  Safe to apply as-is: `institutions` had 0 rows at migration time.
- Frontend: `types/auth.ts` (`institution_country_id`),
  `InstitutionDetailsForm.tsx` (country field is now a `Dropdown` populated
  from `GET /billing/countries` instead of a free-text field).

### Follow-up: validate `institution_country_id` exists

**Requirement:** `POST /institutions/institution-registration` must
reject registration with a clear error when `institution_country_id` does
not match an existing `Country` row, instead of surfacing a raw FK/DB
error.

**Fix:**

- `institutions/service.py`: added `CountryDoesNotExistError`. In
  `create_institution()`, before inserting, calls
  `billing_service.get_country_by_id(db, institution_country_id)` and
  raises `CountryDoesNotExistError` if it returns `None`.
- `institutions/router.py`: catches `CountryDoesNotExistError` and returns
  `{"success": false, "message": "Country does not exist.", "local": "institution_registration"}`.
- Verified manually end-to-end: registration with a non-existent
  `institution_country_id` returns "Country does not exist.";
  registration with a real, active country succeeds and issues the JWT as
  expected.

**Related gotcha found while testing:** standalone scripts that import
only `app.modules.users.models` (e.g. ad-hoc shells, or the existing
`backend/scripts/seed_super_admin.py` pattern) can hit
`sqlalchemy.exc.InvalidRequestError: ... failed to locate a name ('Country')`
if they touch `Institution` without first importing
`app.modules.billing.models`. The deployed app is unaffected (`api_router.py`
imports all module routers, which transitively import all models), but any
new standalone script touching `Institution` must
`import app.modules.billing.models` (or import `app.api_router`) first.

## Frontend

### Scope

Reached from the dashboard menu (`admin_major` role → "Países" → "Adicionar"
/ "Listar", see `menu.md`). One page + one dialog:

1. `/dashboard/countries/list` — list of registered countries with
   activate/deactivate actions, and the entry point to add a country.
2. `AddCountryDialog` — centered modal (backdrop overlay) opened from the
   list page, either via its "Adicionar país" button or by navigating to
   `/dashboard/countries/list?action=add` (the menu's "Adicionar" sub-link).

### Requirement 1: Country selection autofill (Add dialog)

**User Story:** As an `admin_major` user, I want to pick a real-world
country from a dropdown and have the form fields autofilled, so that I
don't have to type ISO codes and currency data by hand.

#### Acceptance Criteria

1. "Adicionar País" SHALL be a centered modal dialog (backdrop overlay over the countries list), not a standalone page.
2. THE dialog's title SHALL be centered and use the same font size/weight as the "Registar instituição" title (`text-base font-bold`).
3. THE dialog SHALL render a "Selecionar país" dropdown listing all world countries (sourced from the `world-countries` npm package: common name, ISO 3166-1 alpha-2 code, primary ISO 4217 currency code + name).
4. WHEN the user selects a country from the dropdown, THE system SHALL autofill the `name`, `code`, `currency_name`, and `currency_code` fields of the add-country form with that country's data.
5. THE autofilled fields SHALL remain editable before submission.
6. THE form field labels SHALL be "Código do país" and "Código da moeda" (no ISO standard references in the visible label).
7. WHEN the user submits the form, THE system SHALL call `POST /billing/countries` (via a Next.js proxy route, see Requirement 3) with the current field values.
8. WHEN the creation succeeds, THE system SHALL show a success message, add the new country to the list, and close the dialog.
9. WHEN the creation fails, THE system SHALL show the backend's `message` as an error, without closing the dialog.
10. THE dialog SHALL be closable via an explicit close ("X") control, which also clears the `?action=add` query param.

### Requirement 2: Country listing with activate/deactivate actions

**User Story:** As an `admin_major` user, I want to see all registered
countries and toggle their status, so that I can manage which countries are
available for billing.

#### Acceptance Criteria

1. THE List Countries page SHALL call `GET /billing/countries` directly from the client (public endpoint, no proxy/auth needed) to populate the list.
2. THE page SHALL render the results using a reusable `ListItems` component that accepts a list of items and, per item, a set of action buttons.
3. EACH item row SHALL display: País (name), Code, Currency Code, Currency Name.
4. WHEN an item's status is `active`, ITS action buttons SHALL include "Desativar".
5. WHEN an item's status is `inactive`, ITS action buttons SHALL include "Ativar".
6. WHEN the user clicks "Desativar", THE system SHALL call `PATCH /billing/countries/{id}/deactivate` (via proxy route) and update that row's status/actions on success.
7. WHEN the user clicks "Ativar", THE system SHALL call `PATCH /billing/countries/{id}/reactivate` (via proxy route) and update that row's status/actions on success.
8. WHEN an action fails, THE system SHALL show the backend's `message` as an error without altering the row's displayed status.

### Requirement 3: Authenticated proxy routes

**User Story:** As a developer, I want admin-only billing actions proxied
through Next.js, so that the httpOnly session cookie's JWT can be attached
server-side without exposing it to client JavaScript.

#### Acceptance Criteria

1. THE system SHALL provide Next.js Route Handlers that: read the session cookie server-side via the existing session utility, forward the request to the FastAPI backend with `Authorization: Bearer <token>`, and return the backend's response unchanged.
2. THE system SHALL provide proxy routes for: `POST /api/billing/countries` (add), `PATCH /api/billing/countries/[id]/reactivate`, `PATCH /api/billing/countries/[id]/deactivate`.
3. THE public `GET /billing/countries` endpoint SHALL be called directly from client components against the backend base URL — no proxy route is required for it.

## Frontend Files

- `frontend/package.json` — add `world-countries` dependency.
- `frontend/src/helpers/worldCountries.ts` — thin adapter mapping
  `world-countries` entries to `{ name, code, currencyCode, currencyName }`.
- `frontend/src/types/billing.ts` — `Country`, `CountryStatus`,
  `CountryCreateRequest`, `CountryListResponse`, `CountryDetailResponse`.
- `frontend/src/lib/api/client.ts` — add `apiGet` helper (GET requests).
- `frontend/src/lib/api/billing.ts` — `listCountries()` (direct, public),
  `addCountry()`, `reactivateCountry()`, `deactivateCountry()` (call proxy
  routes under `/api/billing/...`).
- `frontend/src/app/api/billing/countries/route.ts` — `POST` proxy (add).
- `frontend/src/app/api/billing/countries/[id]/reactivate/route.ts` — `PATCH` proxy.
- `frontend/src/app/api/billing/countries/[id]/deactivate/route.ts` — `PATCH` proxy.
- `frontend/src/components/common/ListItems.tsx` — generic list renderer:
  `items`, a `renderFields(item)` and `renderActions(item)` pair (or
  columns + actions config), used by the countries list page (and
  reusable for future list pages).
- `frontend/src/components/dashboard/countries/CountrySelector.tsx` — wraps
  the existing `Dropdown` component with `world-countries` options and an
  `onSelect(country)` callback.
- `frontend/src/components/dashboard/countries/AddCountryDialog.tsx` —
  centered modal (fixed inset-0 backdrop), replaces the old standalone
  add page; receives `onClose` / `onCreated(country)`.
- `frontend/src/app/dashboard/countries/list/page.tsx` — List Countries
  page; renders `AddCountryDialog` when its "Adicionar país" button is
  clicked, or when loaded with `?action=add` (menu sub-link).
- `frontend/src/app/dashboard/countries/add/page.tsx` — **removed**
  (superseded by `AddCountryDialog`).
- `frontend/src/helpers/menuItems.ts` — "Países" → "Adicionar" sub-link
  now points to `/dashboard/countries/list?action=add` instead of a
  separate `/add` route.

## Frontend Status

- [x] `world-countries` dependency added
- [x] `CountrySelector` + `AddCountryDialog` (modal) implemented
- [x] Proxy routes implemented
- [x] `ListItems` + List Countries page implemented, with dialog entry point
