# Kiola Messenger — Product Structure

Monorepo with two top-level folders: `frontend/` and `backend/`.

## Assumptions (to revisit)

- Multi-tenancy: row-level isolation via `institution_id`.

## Top-Level Layout

```text
Kiola/
├── .kiro/
│   ├── steering/
│   └── specs/
├── frontend/
├── backend/
├── docker-compose.yml
├── .env.example
└── README.md
```

## frontend/ — Next.js + TypeScript + Tailwind CSS

```text
frontend/
├── src/
│   ├── app/            # App Router pages/routes
│   ├── components/     # Reusable React components
│   ├── lib/            # API clients, utils, helpers
│   ├── hooks/          # Custom React hooks (stateful reusable logic)
│   ├── types/          # TypeScript types (API contracts)
│   └── styles/         # Tailwind config / globals
├── public/
├── package.json
├── tsconfig.json
└── next.config.ts
```

## backend/ — Python + FastAPI

Feature-based modular monolith architecture.

```text
backend/
├── app/
│   ├── modules/             # Business domains (Django-like apps)
│   │   ├── users/
│   │   │   ├── router.py
│   │   │   ├── models.py
│   │   │   ├── schemas.py
│   │   │   ├── service.py
│   │   │   └── repository.py
│   │   ├── institutions/
│   │   ├── campaigns/
│   │   └── ...              # Additional business modules as needed
│   ├── core/                # Config, security, settings, DB session
│   ├── integrations/        # SMS, LLM, storage providers
│   ├── workers/             # Celery tasks (worker + beat)
│   └── main.py
├── alembic/
├── tests/
├── .env
├── .env.example
├── Dockerfile
└── requirements.txt
```

The `...` entry is illustrative, not a literal directory.

Each business module may contain its own `router.py`, `models.py`, `schemas.py`, `service.py`, and `repository.py`. Additional modules and files are created as needed.

## Infrastructure

- `docker-compose.yml` orchestrates: backend API, Celery worker, Celery beat, PostgreSQL (+ pgvector), Redis, MinIO.
- Redis acts as the Celery broker.
- Frontend is deployed separately on Vercel.
- Backend containers are deployed on an Oracle Cloud VM.

## Naming Convention

- New backend files must be placed in their corresponding business module or shared infrastructure directory.
- Backend: snake_case for files and modules.
- Frontend: kebab-case for files, PascalCase for component names.