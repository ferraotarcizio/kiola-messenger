Common Reusable Components — Task 4

Goal: shared, themeable UI building blocks used across all frontend pages.
React/Next.js convention: one component per concern, variants via props
(not one class per variant, unlike Flutter).

Location: frontend/src/components/common/

1. Button.tsx
   - Props: variant: "primary" | "text" | "action", disabled?, loading?, onClick, children
   - "primary": solid filled button (main CTA, e.g. "Registrar")
   - "text": no background, text-only (e.g. "Cancelar")
   - "action": icon/secondary action button
   - Single component, styled via Tailwind classes switched by `variant`.

2. TextField.tsx
   - Props: label?, hint?, type: "text" | "email" | "password" | "number" (default "text"),
     multiline?: boolean (renders <textarea> instead of <input>), error?, value, onChange
   - Single component covers text/email/password/number/textarea — no separate
     TextArea.tsx / NumberField.tsx files.

3. Dropdown.tsx
   - Props: label?, options: { value: string; label: string }[], value, onChange, error?
   - Wraps a native <select> (accessible by default, no extra dependency needed yet).

4. Checkbox.tsx
   - Props: label, checked, onChange, error?

Location: frontend/src/styles/

5. Theme configuration (NOT a .tsx component):
   - tailwind.config.ts: custom color palette (primary, secondary, error, success, neutral
     scale) under `theme.extend.colors`.
   - app/globals.css: CSS variables matching the Tailwind palette (for non-Tailwind contexts
     if ever needed).
   - app/layout.tsx: font setup via `next/font` (e.g. next/font/google), applied through the
     root layout's <body> className. No separate "fonts.tsx" component — this is Next.js
     convention, not a widget tree.

## Status

- [x] `Button.tsx` (variants `primary`, `text`, `action`, with `loading`)
- [x] `TextField.tsx` (text, email, password, number and multiline)
- [x] `Dropdown.tsx`
- [x] `Checkbox.tsx`
- [x] Theme: Tailwind v4 palette and font tokens in `app/globals.css` (no `tailwind.config.ts` is needed in v4), fonts in `app/layout.tsx`
