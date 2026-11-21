# Requirements Document

## Introduction

The platform admin (`admin_major`) manages the countries (with their currency) that institutions can choose when they register. Everyone, including visitors, can read the active countries. The country list feeds the country dropdown of the institution registration form.

## Glossary

- **Country**: a row with name, ISO 3166-1 alpha-2 code, currency name, ISO 4217 currency code and status (`active` or `inactive`).
- **Envelope**: the response shape `{success, message, local}`, extended with `data`.

## Requirements

### Requirement 1: List countries

**User Story:** As a visitor registering an institution, I want to choose from the available countries, so that my institution is linked to one.

#### Acceptance Criteria

1. WHEN `GET /billing/countries` is called THEN the system SHALL return the active countries ordered by name, without requiring a token.
2. WHEN the caller has the role `admin_major` THEN the system SHALL also return inactive countries.
3. THE endpoint SHALL NOT be paginated, because the registration dropdown needs every country.

### Requirement 2: Add a country

**User Story:** As a platform admin, I want to add a country, so that institutions from it can register.

#### Acceptance Criteria

1. WHEN `POST /billing/countries` is called by `admin_major` THEN the system SHALL create the country with status `active` and return it.
2. WHEN the caller is not `admin_major` THEN the system SHALL answer 401 `Unauthorised access.`.
3. THE add dialog SHALL list the countries of the world (package `world-countries`) in a "Select country" dropdown, and WHEN one is chosen SHALL fill name, country code, currency name and currency code. The filled fields SHALL stay editable.
4. WHEN creation succeeds THEN the page SHALL show a success message, add the country to the list and close the dialog. WHEN it fails THEN the page SHALL show the backend message and keep the dialog open.

### Requirement 3: Activate and deactivate

**User Story:** As a platform admin, I want to switch a country on or off, so that I control which countries are available.

#### Acceptance Criteria

1. WHEN `PATCH /billing/countries/{id}/deactivate` or `.../reactivate` is called by `admin_major` THEN the system SHALL set the status to `inactive` or `active` and return the updated country.
2. WHEN the country does not exist THEN the system SHALL answer "Country not found!".
3. WHEN a country is active THEN its row SHALL show the button Deactivate, otherwise Activate. Clicking it SHALL open `Confirmation`, then call the route and update the row.
4. WHEN a call fails THEN the page SHALL show the backend message and leave the row unchanged.

### Requirement 4: Institution registration uses countries

**User Story:** As an institution, I want my country validated, so that I cannot register with an invalid one.

#### Acceptance Criteria

1. THE institution SHALL reference its country by `country_id` (foreign key to `countries`).
2. WHEN `institution_country_id` does not match a country THEN registration SHALL answer "Country does not exist." instead of a database error.

### Requirement 5: Countries pages

**User Story:** As a platform admin, I want a page that lists the countries with their actions, so that I manage them in one place.

#### Acceptance Criteria

1. THE list page SHALL show Country, Code, Currency code and Currency name for each country, using `ListItems`.
2. THE admin routes SHALL be reached through Next.js route handlers that attach the JWT from the httpOnly cookie. THE public list SHALL be read through a handler that attaches the JWT only when present.
