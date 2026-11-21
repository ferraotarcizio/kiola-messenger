Confirmation Dialog — Task

Goal: reusable confirmation modal component, used anywhere a destructive or
important action needs explicit user confirmation before executing.

## Component

Location: `frontend/src/components/common/Confirmation.tsx`

- Not a route — a client component rendered conditionally by the caller
  (controlled via local state, e.g. `useState`), same pattern as other
  `common/` components (see `commons_elements.md`).
- Renders as a centered modal dialog over a dimmed backdrop.

### Props

- `open: boolean` — controls visibility.
- `text: string` — the confirmation message shown to the user (PT-pt).
- `onConfirm: () => void` — called when the user clicks "Confirmar".
- `onCancel: () => void` — called when the user clicks "Cancelar" or dismisses
  the dialog (backdrop click).
- `loading?: boolean` — disables both buttons and shows a spinner on
  "Confirmar" while the confirmed action is in flight (caller controls this,
  e.g. while an API call is pending).

### Composition

- Uses the existing `Button` component (`frontend/src/components/common/Button.tsx`):
  - "Cancelar" → `variant="text"`
  - "Confirmar" → `variant="action"`
- Backdrop: fixed, full-screen, semi-transparent (`bg-black/40`), closes on
  click (calls `onCancel`), click on the dialog card itself does not
  propagate/close.
- Dialog card: white, rounded, shadow, centered, displays `text` plus the two
  buttons right-aligned.

## Usage: Countries list page

Location: `frontend/src/app/dashboard/countries/list/page.tsx`

- Clicking "Ativar" or "Desativar" no longer calls the API directly. Instead:
  1. Store the target `Country` + intended action in local state
     (e.g. `pendingCountry`).
  2. Open `Confirmation` with the matching message:
     - Deactivating (`country.status === "active"`): "Este país será desativado."
     - Activating (`country.status !== "active"`): "Este país será ativado."
  3. `onConfirm` → runs the existing `handleToggleStatus(country)` logic, then
     closes the dialog.
  4. `onCancel` → closes the dialog, clears `pendingCountry`, no API call.
- `loading` prop on `Confirmation` reflects the existing per-row
  `loadingId === pendingCountry.id` state so the dialog shows a spinner while
  the request is in flight.

## Out of scope

- No changes to `Button.tsx` or `ListItems.tsx` behavior.
- No new API endpoints — reuses `deactivateCountry` / `reactivateCountry`.

## Status

- [x] `Confirmation.tsx` created (`open`, `text`, `onConfirm`, `onCancel`, `loading`)
- [x] Countries list page uses `Confirmation` for "Ativar" / "Desativar"
