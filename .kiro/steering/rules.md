---
inclusion: always
---

# Kiola Messenger — Rules

1. If any request is unclear or ambiguous, ask for clarification. Never guess what is wanted.
2. When asked to change existing logic, migrate fully to the new logic. Do not preserve backward compatibility — this is a new project, not yet in production.
3. Respect the project structure defined in `.kiro/specs/product/structure.md`. Only create new files in the appropriate folder, following its naming pattern.
4. All specs and code comments must be in English. Communicate with the user in Portuguese.
5. Avoid unnecessary PostgreSQL queries. Always use advanced queries (joins, eager loading, batching) to prevent N+1 problems.
6. Frontend: use the font tokens in `frontend/src/app/globals.css` for all text, and reuse `frontend/src/components/common/Button.tsx` plus the other components in `frontend/src/components/common` instead of creating new ones.
7. Before implementing any feature, create a concise spec folder `.kiro/specs/<feature>/` with `requirements.md`, `design.md` and `tasks.md` (English, UK spelling). Follow the examples in `.kiro/specs/admin-institutions/`. After implementation, mark all tasks as completed.
