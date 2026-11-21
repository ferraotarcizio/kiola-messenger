# Requirements Document

## Introduction

This feature adds a `Footer` component to the dashboard, displaying the
logged-in user's identity and institution context, legal links, and
copyright. The JWT is stored server-side only (httpOnly cookie), so a
server-side JWT extractor is required to expose the needed claims to the
page safely.

## Glossary

- **Session cookie**: The `kiola_session` httpOnly cookie set by
  `POST /api/auth/session`, containing the signed JWT access token.
- **JWT extractor**: A server-side utility that decodes the session cookie's
  JWT and returns its payload fields. Must run on the server (Server
  Component or Route Handler) because the cookie is httpOnly and
  inaccessible to client-side JavaScript.
- **Institution details**: The `institution_details` claim in the JWT
  (`id`, `name`, `status`), present only for "normal" role users tied to a
  single institution. Absent for `super` (platform admin) users.

## Requirements

### Requirement 1: Server-side JWT extraction

**User Story:** As a developer, I want a server-side utility that extracts
JWT claims from the session cookie, so that server-rendered components can
display user/institution info without exposing the raw token to the client.

#### Acceptance Criteria

1. THE system SHALL provide a server-only function that reads the `kiola_session` cookie and decodes its JWT payload.
2. WHEN the session cookie is missing or the JWT is invalid/expired, THE extractor SHALL return a null/empty result instead of throwing.
3. THE extractor SHALL expose at least: `name`, `role`, `institution_details` (nullable).
4. THE extractor SHALL NOT be importable from client components (`"use client"` files) — it SHALL only run in Server Components or Route Handlers.

### Requirement 2: Footer layout and content

**User Story:** As a logged-in user, I want to see my name, institution, and
its status in the dashboard footer, so that I always know which account and
institution context I'm operating in.

#### Acceptance Criteria

1. THE Footer SHALL render three horizontal sections: left, center, and right.
2. IN the left section, THE Footer SHALL display the user's name, and below it the institution name WHEN `institution_details` is present.
3. IN the left section, WHEN `institution_details` is absent (e.g. super admin), THE Footer SHALL display only the user's name, with no institution line.
4. IN the center section, THE Footer SHALL display the links "Termos" and "Privacidade" separated by a vertical bar ("Termos | Privacidade"), and below them a copyright line (e.g. "© {year} Kiola Messenger. Todos os direitos reservados.").
5. IN the right section, THE Footer SHALL display the institution's status (e.g. "Active") WHEN `institution_details` is present.
6. IN the right section, WHEN `institution_details` is absent, THE Footer SHALL render nothing (no placeholder text).

### Requirement 3: Footer placement

**User Story:** As a user, I want the footer to appear on dashboard pages,
so that this context is always visible while using the platform.

#### Acceptance Criteria

1. THE Footer SHALL be added to `frontend/src/app/dashboard/page.tsx`.
2. THE Footer SHALL NOT replace or duplicate the existing login page footer (`© {year} Kiola Messenger...` currently inline in `app/login/page.tsx`).

## Status

- [x] Design (inline below, minimal feature)
- [x] Tasks
- [x] Implementation

## Implementation Notes

- `frontend/src/lib/auth/getSession.ts` — server-only `getSession()`. Reads
  `kiola_session` cookie via `next/headers`, decodes the JWT payload
  (base64url, no signature verification — secret only exists on backend;
  display purposes only). Returns `{ name, role, institution_details } | null`.
- `frontend/src/components/dashboard/Footer.tsx` — async Server Component.
  Left: name + institution name (if present). Center: "Termos | Privacidade"
  - copyright line. Right: institution status, or nothing if no institution
    (super admin).
- `frontend/src/app/dashboard/page.tsx` — renders `<Footer />` below `<main>`.

## Design Notes

- New file `frontend/src/lib/auth/getSession.ts` (server-only): reads the
  `kiola_session` cookie via `next/headers`, decodes the JWT (no signature
  verification needed client-display-only, but we verify anyway using the
  same secret the backend uses is NOT available on frontend — so this
  extractor only **decodes** the payload without verifying the signature,
  since the frontend has no access to `JWT_SECRET_KEY`). Returns
  `{ name, role, institution_details } | null`.
- New file `frontend/src/components/dashboard/Footer.tsx` (Server
  Component): calls `getSession()` and renders the three sections.
- `frontend/src/app/dashboard/page.tsx`: renders `<Footer />` below `<main>`.
