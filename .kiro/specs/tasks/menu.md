# Requirements Document

## Introduction

This feature replaces the dashboard's flat navigation menu with a
role-aware menu: the set of visible items (including grouped items with
dropdown sub-links) depends on the logged-in user's role, read from the
JWT session. It also introduces a "Sair" (logout) action available to
every role.

## Glossary

- **Role**: One of `operator`, `admin` (institution-level roles, from
  `MembershipRole`) or `admin_major` (platform-level role, from
  `AdminRole`), as carried in the `role` claim of the session JWT.
- **Grouped menu item**: A top-level menu entry with no direct destination
  of its own, that expands (dropdown) into two sub-links on hover/click
  (e.g. "Grupos" → "Criar" | "Listar").
- **Simple menu item**: A top-level menu entry that is a direct link (e.g.
  "Perfil", "Sair").
- **Session**: The decoded JWT claims obtained via the existing
  `getSession()` server-only utility (see `footer.md`).

## Requirements

### Requirement 6: "Sair" placement

**User Story:** As a user, I want "Sair" to always be in a fixed, predictable
spot, so that I can log out quickly regardless of role/menu length.

#### Acceptance Criteria

1. THE "Sair" item SHALL be rendered on the far right of the menu bar, with the same horizontal margin as the logo on the far left.
2. THE other menu items (simple and grouped) SHALL be rendered centered between the logo and "Sair".
3. "Sair" SHALL NOT be part of the centered item group or the role-based item list used for centering.
4. THE "Sair" button SHALL use the same subtle highlighted style as the public `Menu`'s `highlight` link (e.g. "Registrar"): bordered, light background, distinguishing it from the plain centered items.

### Requirement 1: Role-based menu composition

**User Story:** As a logged-in user, I want to see only the menu items
relevant to my role, so that I'm not shown actions I'm not permitted to use.

#### Acceptance Criteria

1. WHEN the session role is `operator`, THE dashboard menu SHALL show: "Perfil" (simple), "Grupos" (grouped: Criar | Listar), "Mensagens" (grouped: Recebidas | Enviadas), "Documentos" (grouped: Adicionar | Listar), "Sair" (simple).
2. WHEN the session role is `admin`, THE dashboard menu SHALL show: "Perfil" (simple), "Grupos" (grouped: Criar | Listar), "Mensagens" (grouped: Recebidas | Enviadas), "Documentos" (grouped: Adicionar | Listar), "Operadores" (grouped: Pesquisar | Listar), "Sair" (simple).
3. WHEN the session role is `admin_major`, THE dashboard menu SHALL show: "Perfil" (simple), "Países" (grouped: Adicionar | Listar), "Instituições" (grouped: Pesquisar | Listar), "Mensagens" (grouped: Recebidas | Enviadas), "Billing" (grouped: Receita | Cupons), "Sair" (simple).
4. THE "Sair" item SHALL be present in the menu regardless of role.
5. WHEN the session is absent or the role does not match any of the above, THE dashboard menu SHALL show only "Sair".

### Requirement 2: Grouped item dropdown behaviour

**User Story:** As a user, I want grouped menu items to reveal their
sub-links on interaction, so that the top-level menu stays compact.

#### Acceptance Criteria

1. WHEN the user clicks a grouped menu item, THE system SHALL toggle a dropdown showing its sub-links.
2. WHEN the user clicks outside an open dropdown, THE system SHALL close it.
3. THE dropdown SHALL render as a floating overlay anchored to its grouped item, not as a layout-shifting inline block.
4. EACH sub-link SHALL be rendered as a clickable link element, even though no destination route exists yet (href may point to a placeholder path).

### Requirement 3: Role retrieval

**User Story:** As a developer, I want the menu's role to come from the
server-decoded session, so that the client never has to parse the JWT
itself.

#### Acceptance Criteria

1. THE dashboard page (`app/dashboard/page.tsx`) SHALL call the existing `getSession()` server utility and pass the resulting `role` to the `Menu` component as a prop.
2. THE `Menu` component SHALL remain a client component and SHALL NOT call `getSession()` or access cookies directly.

### Requirement 4: Logout

**User Story:** As a logged-in user, I want a "Sair" action that ends my
session, so that I can securely log out from any role's menu.

#### Acceptance Criteria

1. THE system SHALL provide a `POST /api/auth/logout` Next.js route handler that clears the `kiola_session` cookie.
2. WHEN the user clicks "Sair", THE system SHALL call `POST /api/auth/logout` and then redirect to `/login`.

### Requirement 5: No destination routes required yet

**User Story:** As a developer, I want to add the menu structure without
needing to build every destination page, so that navigation and page
implementation can proceed independently.

#### Acceptance Criteria

1. THE sub-link and simple-item hrefs introduced by this feature SHALL be placeholder paths (e.g. `/dashboard/groups/create`) that are not required to resolve to an implemented page as part of this feature.
2. THIS feature SHALL NOT implement any destination page content for the new links.

## Status

- [x] Design (inline below, minimal feature)
- [x] Tasks
- [x] Implementation

## Design Notes

- `frontend/src/components/common/Menu.tsx` is used by the public pages
  (`login`, `register`) with a different prop shape (`links: MenuLink[]`,
  supports `highlight`). To avoid breaking those pages, the dashboard menu
  is a **new, separate component** instead of overloading `Menu`.
- `frontend/src/helpers/menuItems.ts`: `MenuItem` union (`SimpleMenuItem`
  | `GroupedMenuItem`) + `getMenuItemsForRole(role)` mapping
  `operator` / `admin` / `admin_major` / fallback → item lists, per
  Requirement 1.
- `frontend/src/components/dashboard/DashboardMenu.tsx` (client component):
  renders items from `getMenuItemsForRole(role)`. Grouped items render as a
  button that toggles an absolutely-positioned dropdown (closes on outside
  click, same pattern as the login page's `UsersTest`). The "Sair" item
  calls `POST /api/auth/logout` then redirects to `/login`.
- `frontend/src/app/api/auth/logout/route.ts`: `POST` handler that clears
  the `kiola_session` cookie (`maxAge: 0`).
- `frontend/src/app/dashboard/page.tsx`: now `async`, calls `getSession()`,
  renders `<DashboardMenu role={session?.role} />` instead of the previous
  static `MENU_LINKS` + `Menu`.
- All sub-link/simple-item hrefs are placeholder paths under
  `/dashboard/...`; no destination pages were created (Requirement 5).
- `DashboardMenu` splits `getMenuItemsForRole(role)` into `centerItems`
  (everything except "Sair") and `logoutItem` ("Sair"). Desktop: logo far
  left, `centerItems` centered via `flex-1 justify-center`, "Sair" rendered
  as its own button right after the centered block (`justify-between` on
  the nav bar gives it the same outer margin as the logo), styled with the
  same subtle highlight classes as the public `Menu`'s `highlight` link
  (bordered blue-300, bg-blue-50, text-blue-700). Mobile: "Sair" rendered
  last in the collapsed list with the same highlighted style
  (Requirement 6).
