Login Page — Task 7

Depends on: commons_elements.md (Button, TextField), login_route.md (backend),
registration_page.md (session Route Handler, pattern reuse)

Page location: frontend/src/app/login/page.tsx
This becomes the application's root/home route behaviour: `/` redirects to `/login`,
or `/login` is the first page a user sees (implementation detail: either make `/login`
the actual index page content, or redirect `/` -> `/login`).

Cleanup required:

- Remove the default create-next-app boilerplate content from frontend/src/app/page.tsx
  ("To get started, edit the page.tsx file...", Templates/Learning center links,
  "Deploy Now", "Documentation", Next.js/Vercel logos — all of it).

Page layout (app/login/page.tsx):

- LoginMenu on top (full width).
- Below it, a two-column layout:
  - Desktop (lg+): LoginForm card on the left (50%), LoginSideBar on the right (50%).
  - Mobile: LoginForm card first, LoginSideBar below it (stacked, full width).

Component: LoginMenu
Location: frontend/src/components/login/LoginMenu.tsx

- Logo (kiola_logo.png) aligned left.
- Nav links centered: "Funcionalidades", "Tutoriais", "Contacto".
- "Registrar" button on the right (desktop).
- Entire nav bar constrained to 60% of the viewport width, centered.
- Collapses into a hamburger menu (Menu/X icon toggle) below the `md` breakpoint;
  expanded mobile menu shows the same links + "Registrar" button, stacked.

Component: LoginSideBar
Location: frontend/src/components/login/LoginSideBar.tsx

- Brand/value-proposition panel: gradient background (primary -> primary-dark -> secondary),
  headline, 3 highlighted product capabilities (two-way SMS, document-grounded RAG answers,
  human escalation), copyright line.
- Purely presentational, no props, no API calls.

Component: LoginForm
Location: frontend/src/components/login/LoginForm.tsx

Layout (top to bottom):

- Logo (kiola_logo.png), centered, above the heading.
- Heading: "Bem-vindo de volta" + subtext.
- TextField (type="email"), label: "Email"
- TextField (type="password"), label: "Senha"
- Button (variant="primary"): "Entrar"
- Button (variant="text"): "Esqueci minha senha" (short, direct — password recovery
  flow not implemented yet, link/handler to be defined in a future task)

Flow:

- On submit -> call hooks/useLogin.ts -> POST /api/v1/users/login { email, password }
- On { success: true, access_token } -> POST /api/auth/session (reuse existing Route
  Handler from registration_page.md, no changes needed there) -> navigate to /dashboard
- On { success: false } -> show message.message inline, stay on the form

Supporting files:
frontend/src/hooks/useLogin.ts — calls lib/api/users.ts, manages loading/error state
frontend/src/lib/api/users.ts — add loginUser(email, password) alongside the
existing requestEmailVerification
frontend/src/types/auth.ts — add LoginRequest/LoginResponse types

Notes:

- Inline error/success messages shown to the end user are in Portuguese; code/comments
  remain in English, per project convention.
- "Esqueci minha senha" has no backend endpoint yet — button can be non-functional or
  link to a placeholder route for now; full password recovery is a future task.

## Status

- [x] `app/page.tsx` boilerplate removed; `/` redirects to `/login` (`proxy.ts`)
- [x] Login page layout (`app/login/page.tsx`); the top bar uses the shared `common/Menu` instead of a separate `LoginMenu`
- [x] `LoginSideBar.tsx`
- [x] `LoginForm.tsx`
- [x] `hooks/useLogin.ts`, `loginUser()` in `lib/api/users.ts` and the login types in `types/auth.ts`
