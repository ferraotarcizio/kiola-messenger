# Design Document

## Overview

Two deployments that meet at one environment variable. Vercel builds `frontend/` and calls the backend at `NEXT_PUBLIC_API_BASE_URL`. The backend runs on one Ubuntu VPS as a Docker Compose stack, with Caddy in front. Nothing in the application code changes, except the two scripts that held personal credentials and the way demo data is created.

```text
Browser ──HTTPS──> Vercel (Next.js)  ──server routes──┐
   │                                                   │  https://<API host>/api/v1
   └─────────────── CORS calls (login, register) ──────┤
                                                       v
                    Ubuntu VPS (x86_64, 4 vCPU, 8 GB)
                    ┌──────────────────────────────────────────────┐
   80, 443 ───────> │ caddy ──> backend ──> db (pgvector)          │
                    │             │  └───> redis ──> worker, worker-ai,│
                    │             │            worker-rag, beat    │
                    │             └──────> minio                   │
                    └──────────────────────────────────────────────┘
                    (one Docker network; only caddy publishes ports)
```

New and changed files:

```text
docker-compose.prod.yml          the production stack (the development file is not touched)
deploy/Caddyfile                 the Edge
deploy/smoke_test.sh             checks from outside
backend/.env.production.example  every value, with placeholders and comments
backend/scripts/seed_demo.py     demo accounts and data (idempotent)
backend/scripts/seed_super_admin.py   reads its values from the environment (no personal data)
docs/deployment.md               the guide
frontend/src/helpers/testUsers.ts     the demo accounts (development panel only)
.gitignore                       allows backend/.env.production.example
```

## Compose file

One file, written for production and not as an override of the development one: the development file publishes every port, mounts the code, and has pgAdmin and Mailpit, and an override cannot remove those cleanly.

Started with a single environment file for both Compose and the containers:

```text
docker compose --env-file backend/.env -f docker-compose.prod.yml up -d --build
```

`--env-file` makes `backend/.env` the source of the `${...}` values used in the Compose file, and the services read the same file with `env_file`. The values are written once.

Rules that every service follows (a YAML anchor carries them):

- `restart: unless-stopped`, `logging` with the `json-file` driver (`max-size: 10m`, `max-file: 3`), and a `mem_limit`.
- No `ports` (except `caddy`), no host `volumes` for code.
- The password values are read as `${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}` and so on, so a missing one stops the start with a clear message. `DATABASE_URL`, `MINIO_ACCESS_KEY` and `MINIO_SECRET_KEY` are built in the Compose file from those variables, so the database user and the connection string cannot disagree.

Services and start order:

| Service | Image | Health check | Starts after |
| --- | --- | --- | --- |
| `db` | `pgvector/pgvector:pg18` | `pg_isready -U kiola -d kiola` | none |
| `redis` | `redis:7-alpine` | `redis-cli ping` | none |
| `minio` | `minio/minio` | `mc ready local` | none |
| `migrate` | the backend image, `alembic upgrade head`, `restart: "no"` | exit code | `db` healthy |
| `backend` | the backend image | `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"` | `migrate` completed, `redis`, `minio` healthy |
| `worker`, `beat` | the backend image | none (Celery) | `migrate` completed, `redis` healthy |
| `worker-rag`, `worker-ai` | the backend image | none (Celery) | `migrate` completed, `redis`, `minio` healthy |
| `caddy` | `caddy:2` | none | `backend` healthy |

The backend image is built once (`x-backend-image` anchor, as in development) with no `platform` set: the instance builds for its own architecture (x86_64), and a developer machine builds for its own.

`worker-ai` and `worker-rag` keep their development settings (queues, one task at a time, `--max-memory-per-child`, `RAG_MODEL_RESIDENCY=shared`), because they were measured.

## Memory budget

The limits below add up to about 12 GB because they are the figures measured in development, but they are ceilings, not usage. The models load on demand and free themselves when idle, and the AI worker and the ingestion worker rarely run together. The instance has 8 GB, so the guide adds a 4 GB swap file, makes `RAG_MODEL_RESIDENCY` a variable of the environment file (default `shared`, `single` frees each model after every search and needs less memory), and lists the symptom of a container killed for memory. This is a risk that only the first real run on the instance can settle.

| Service | Limit |
| --- | --- |
| `db` | 1 GB |
| `redis` | 256 MB |
| `minio` | 512 MB |
| `backend` | 2 GB (the embedding model is loaded here for a search) |
| `worker` | 512 MB |
| `beat` | 256 MB |
| `worker-rag` | 3 GB |
| `worker-ai` | 4 GB (`--max-memory-per-child` stays below it) |
| `caddy` | 128 MB |
| `migrate` | 512 MB, short-lived |
| Sum of the ceilings | about 12.2 GB |

The ceilings add up to a little more than the machine, on purpose: the AI worker and the RAG worker do not peak together in normal use, and a 4 GB swap file absorbs a peak. The numbers are measured again on the VM and changed in one place if needed.

## Caddy

```text
{$API_HOST} {
    encode zstd gzip
    request_body { max_size <the upload limit of the API> }
    header {
        Strict-Transport-Security "max-age=31536000"
        X-Content-Type-Options "nosniff"
        -Server
    }
    reverse_proxy backend:8000
}
```

`API_HOST` comes from the environment file. Caddy asks Let's Encrypt for the certificate by itself (HTTP-01 on port 80) and renews it, and keeps it in the `caddy_data` volume. The DuckDNS name must point to the VM before the first start, or the challenge fails and Caddy retries.

## Network and firewall

- The provider's cloud firewall, when it has one, allows ingress for TCP 22, 80 and 443 only. Many VPS providers have none, and Ubuntu images have no host firewall rule that drops 80 or 443.
- DuckDNS: the guide gives the update URL and a cron line that refreshes the address every 5 minutes, so a changed public IP is followed.

## Demo data

`seed_super_admin.py` takes `SUPER_ADMIN_NAME`, `SUPER_ADMIN_EMAIL` and `SUPER_ADMIN_PASSWORD` from the environment and stops with a message if one is missing. It keeps its rule that an existing email is left alone. `seed_demo.py` is run as `docker compose ... exec backend python -m scripts.seed_demo` and reads `DEMO_PLATFORM_ADMIN_NAME`, `_EMAIL` and `_PASSWORD`, plus `DEMO_HEALTH_PASSWORD`, `DEMO_AGRICULTURE_PASSWORD` and `DEMO_EDUCATION_PASSWORD`. The three institutions are described in the script (name, type, group, contacts, and the emails `<sector>.admin@kiola.demo`, `<sector>.operator1@kiola.demo` and `<sector>.operator2@kiola.demo`), because they are fictitious and hold no personal data. The administrator and the two operators of an institution share its password, so the judges receive one password. Health is the institution given to the judges, and agriculture and education are for the owner's tests. It calls the same functions that the application uses to hash passwords and to create the institution, so the rows are the ones a real registration makes, but marked as verified. It looks each row up by email (or name for the institution, country and group) before it creates anything. The passwords are never printed or logged.

The development test panel (`testUsers.ts`) lists the same demo accounts with the demo passwords. It is already hidden when `NODE_ENV` is `production`. The demo passwords are not secrets by design, because they go to the judges.

## Vercel

Project root `frontend`, framework Next.js, default build command. Environment variables: `NEXT_PUBLIC_API_BASE_URL` (`https://<API host>/api/v1`) and `NEXT_PUBLIC_TURNSTILE_SITE_KEY`. The `kiola_session` cookie is `Secure` in production, which Vercel's HTTPS satisfies. The Vercel production domain is the value of `CORS_ALLOWED_ORIGINS` on the VM, so the guide says to deploy the frontend first, read its domain, then write it into the backend environment.

A Vercel preview URL is a different origin and is not allowed; only the production domain is.

## Risks

- **Cost and verification.** The AWS free plan was tried first, but its account verification did not finish in time, so the stack moved to a VPS billed monthly. An 8 GB plan costs between about 9 and 50 US dollars a month depending on the provider, and must run until 29 January 2027. The guide says to choose monthly billing and to delete the server afterwards.
- **Memory.** 8 GB is less than the sum of the service limits (see the memory budget). The mitigations are swap, `RAG_MODEL_RESIDENCY=single`, and the table of expected failures.
- **Delivery time.** Some providers verify a new account before they deliver a server. The guide lists one that delivers at once as the alternative.
- **First request after idle.** The first search after a quiet period loads the embedding model (a few seconds). This is the same as in development.
- **Email.** The deployment has no SMTP, so the registration that sends a code does not complete. The demo accounts are the way in. The task that sends the email fails in the worker log and does not stop the API.
- **DuckDNS** is a free service. If it is down at judging time the HTTPS name does not resolve. The guide keeps the IP as a way to check the VM directly.

## Testing

- `backend/tests/test_deployment_compose.py` reads `docker-compose.prod.yml` as YAML and checks: only `caddy` has `ports` (80 and 443); every service has `restart`, `mem_limit` and `logging`; no service mounts `./backend`; no `pgadmin`, `mailpit`; `db`, `redis`, `minio` and `backend` have a health check; `backend`, the workers and `beat` depend on `migrate` completing.
- `backend/tests/test_seed_demo.py` runs the script twice against the test database: the first run creates the platform administrator, the three institutions with their administrators and operators, the country, the groups and the contacts, verified; the second creates nothing and keeps the password hashes; a missing variable stops it with a message; and the accounts can sign in through the login route.
- `backend/tests/test_seed_super_admin.py` checks the environment variables.
- A frontend test checks that `testUsers.ts` has no email outside the demo domain.
- A hook-free scan (the `scan-secrets` hook of the project) is run on the final tree.
- The smoke test runs against the stack started locally, with the Edge on a local name and HTTP only.
