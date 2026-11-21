Institution Registration Page — Task 5

Depends on: commons_elements.md (Button, TextField, Checkbox components)
Depends on (backend): registration_routers.md (email verification),
registration_route.md (institution registration)

Page location: frontend/src/app/register/page.tsx

Step 1 — Email Verification (component)
Location: frontend/src/components/registration/EmailVerificationForm.tsx

- TextField (type="email"), hint: "Digite o seu email"
- Checkbox: "Aceito os Termos e Privacidade"
- On email valid (client-side format check) AND checkbox checked:
  -> render the Cloudflare Turnstile widget (visible, inactive until this point).
- Turnstile resolves automatically/interactively -> emits a token.
- Once a Turnstile token is received -> enable Button (variant="primary"):
  label "Obter código" (short label, as requested).
- On click -> call hooks/useEmailVerification.ts -> POST /api/v1/users/email-verification
  { email, turnstile_code }
- On { success: true } -> open VerificationCodeDialog (step 2).
- On { success: false } -> show message.message inline (field/form error), no dialog.

Step 2 — Verification Code Dialog
Location: frontend/src/components/registration/VerificationCodeDialog.tsx

- Dialog title: "Insira o código de verificação"
- 6 individual digit inputs (numeric only), OR a single TextField with maxLength=6 —
  implementation detail, either is acceptable; 6 separate boxes is the common UX pattern
  for verification codes.
- On all 6 digits filled -> show Button (variant="primary"): label "Continuar"
  (disabled/hidden until 6 digits are filled).
- On click "Continuar" -> close this dialog, open InstitutionDetailsForm (step 3),
  carrying email + verification_code forward in page-level state.
- No backend call happens in this step (the code is only verified server-side during
  the final institution-registration call in step 3).

Step 3 — Institution Details Form
Location: frontend/src/components/registration/InstitutionDetailsForm.tsx

Fields (institution profile fields deferred to a later "complete profile" flow —
contact/address are NOT collected here):

- full_name: TextField, required
- password: TextField (type="password"), required
- confirm_password: TextField (type="password"), required
- institution_name: TextField, required
- institution_type: Dropdown [government, ngo, healthcare, education, other], required
- institution_country: TextField, required
- institution_description: TextField (multiline), optional

- Button (variant="primary"): label "Registrar"
- On click -> call hooks/useInstitutionRegistration.ts ->
  POST /api/v1/institutions/institution-registration
  { full_name, email, password, confirm_password, verification_code,
  institution_name, institution_type, institution_country, institution_description }
  (email + verification_code come from step 1/2 page-level state, not re-entered by the user)

- On { success: true, access_token } -> call POST /api/auth/session (Next.js Route Handler)
  with { access_token } to set an httpOnly, Secure, SameSite=Lax cookie.
  Then navigate to /dashboard (details to be specified in a future task).
- On { success: false } -> show message.message inline, stay on this form.

Supporting files:

frontend/src/hooks/

- useEmailVerification.ts — calls lib/api/users.ts, manages loading/error state
- useInstitutionRegistration.ts — calls lib/api/institutions.ts, manages loading/error state

frontend/src/lib/api/

- client.ts — base fetch wrapper (baseURL from env, JSON headers, error normalization)
- users.ts — requestEmailVerification(email, turnstileCode)
- institutions.ts — registerInstitution(payload)

frontend/src/types/

- auth.ts — EmailVerificationRequest/Response, InstitutionRegistrationRequest/Response types

frontend/src/app/api/auth/session/route.ts

- POST handler: receives { access_token } from the client, sets it as an httpOnly,
  Secure, SameSite=Lax cookie on the response, returns { success: true }.
  This is the only place in the frontend allowed to persist the JWT — never localStorage,
  never component state alone.

frontend/.env.local / .env.example (new)

- NEXT_PUBLIC_API_BASE_URL — backend base URL (e.g. http://localhost:8000/api/v1)
- NEXT_PUBLIC_TURNSTILE_SITE_KEY — Cloudflare Turnstile site key (test key for now,
  same value as backend TURNSTILE_SITE_KEY)

## Status

- [x] Step 1: `EmailVerificationForm.tsx` (email, terms checkbox, Turnstile, "Obter código")
- [x] Step 2: `VerificationCodeDialog.tsx`
- [x] Step 3: `InstitutionDetailsForm.tsx` (the country field is now a dropdown of countries, see `countries.md`)
- [x] Hooks `useEmailVerification` and `useInstitutionRegistration`
- [x] `lib/api/client.ts`, `users.ts`, `institutions.ts` and the auth types
- [x] `app/api/auth/session/route.ts` (httpOnly cookie)
- [x] `frontend/.env.example`
