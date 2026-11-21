# Design Document

## Overview

A small `billing` backend module (model, schemas, service, router) and a frontend list page with an add dialog. Admin actions use PATCH like the operator routes.

## Components and Interfaces

Backend (`backend/app/modules/billing/`):

- `models.py`: `Country(id, name, code, currency_name, currency_code, status)` with a relationship to institutions.
- `service.py`: `list_countries(only_active)`, `get_country_by_id`, `create_country`, `set_country_status`.
- `router.py`: `GET /billing/countries` (uses `Security.optional_role()`), `POST /billing/countries`, `PATCH .../reactivate`, `PATCH .../deactivate`. Admin routes use `Security.permission("admin_major")`.

Frontend:

- `app/dashboard/countries/list/page.tsx`, `AddCountryDialog` and `CountrySelector` in `components/admin/countries/`, `helpers/worldCountries.ts` (adapter over `world-countries`).
- `lib/api/billing.ts` and the route handlers under `app/api/billing/countries/**`.

## Data Models

`countries(id, name, code VARCHAR(2), currency_name VARCHAR(50), currency_code VARCHAR(3), status)`. `institutions.country_id` is a foreign key to `countries.id`.

## Design Decisions

- **Unpaginated list.** The registration form needs the complete list.
- **One handler for public and admin reads.** The proxy attaches the JWT when present, so `admin_major` receives inactive countries too.
- **Country by id.** The earlier free-text country column was replaced by a foreign key, with a migration, and the registration service checks that the country exists.
- **Standalone scripts.** A script that touches `Institution` must import `app.modules.billing.models` first, or SQLAlchemy cannot resolve the `Country` relationship.

## Error Handling

Unknown ids return "Country not found!". The 401 envelope is returned by `Security.permission` and by the route handlers when there is no session.
