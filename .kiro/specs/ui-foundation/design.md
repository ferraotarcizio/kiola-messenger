# Design Document

## Overview

Plain React/Next.js components with Tailwind classes. Variants are props, not separate components. Server-only code (session reading, footer) is kept apart from client components.

## Architecture

```
frontend/src/
  components/common/    Button, TextField, Dropdown, Checkbox, Confirmation, Snackbar, ListItems, Menu
  components/dashboard/ DashboardMenu (client), Footer (server)
  components/login/     UsersTest (development only)
  helpers/              menuItems.ts, testUsers.ts
  lib/auth/getSession.ts  server-only session reader
  app/globals.css       theme tokens
  app/api/auth/logout/route.ts
```

## Components and Interfaces

- `Button({ variant, loading, disabled })`: a loading button is disabled and shows a spinner.
- `TextField`: a discriminated union (`multiline: true` renders a `<textarea>`).
- `Dropdown({ options, compact })`: wraps a native `<select>`. `compact` uses `h-8`, `rounded-lg` and the button font.
- `Confirmation({ open, text, onConfirm, onCancel, loading })`: the card stops click propagation so only the backdrop cancels.
- `Snackbar({ open, message, type, onClose, duration = 4000 })`: rendered in a portal on `body`, centred with a full-viewport flex wrapper.
- `ListItems<T>({ items, getKey, columns, getActions, emptyMessage, pagination, onPrevious, onNext })`: `columns` is `{ label, render }[]`. On desktop a CSS grid with one column per entry; on mobile each field is a "Label: value" line.
- `getMenuItemsForRole(role)` returns `MenuItem[]` (`simple` or `grouped`). `DashboardMenu` splits the list into centred items and the Log out item.
- `getSession()` decodes the JWT payload (base64url) without verifying the signature, because the secret only exists on the backend and the data is used for display only.

## Design Decisions

- **Separate dashboard menu.** The public `Menu` (login and register pages) has a different prop shape, so the dashboard menu is its own component.
- **Tailwind v4.** No `tailwind.config.ts`. Tokens live in `globals.css`.
- **Test users in one module.** Adding a seeded account needs one edit. The module contains plaintext passwords and is only imported by components gated on `NODE_ENV !== "production"`.
- **Scrollable panel.** `UsersTest` uses `max-h-60 overflow-y-auto overscroll-contain` so a long list never scrolls the page.

## Error Handling

- `getSession()` returns `null` on any failure; the footer then renders the user-less variant.
- Logout failures still redirect to `/login`.
