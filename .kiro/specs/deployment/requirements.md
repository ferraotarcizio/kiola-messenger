# Requirements Document

## Introduction

Kiola Messenger gets a public deployment that the Kiroween judges can open and test: the frontend on Vercel, and the backend on one Ubuntu VPS (x86_64, 4 vCPU, 8 GB; the AWS free plan was tried first and its account verification did not finish in time) with Docker Compose. A reverse proxy (Caddy) is the only public entry of the VM and gets a free HTTPS certificate for a DuckDNS name. The stack is simple to start, restarts by itself, keeps its data in volumes, and keeps the database and the other internal services off the internet. A guide with every command takes a person from an empty VM to a running application. Demo accounts that are already verified replace the email registration for the judges.

## Glossary

- **VM**: the Ubuntu VPS that runs the backend stack.
- **Stack**: the services of `docker-compose.prod.yml`.
- **Edge**: Caddy, the reverse proxy. It is the only service that publishes ports.
- **API host**: the DuckDNS name of the VM, for example `kiola-messenger.duckdns.org`.
- **Demo accounts**: a platform administrator (`admin_major`) and three demo institutions (health, agriculture and education), each with one administrator (`admin`) and two operators (`operator`), created already verified by a script. The owner tests with two institutions and gives the third one to the judges.
- **Secret**: a value that must not be in the repository (keys, passwords, tokens).

## Requirements

### Requirement 1: Public addresses

**User Story:** As a judge, I want to open the application from a link and have it work.

#### Acceptance Criteria

1. THE frontend SHALL be served by Vercel over HTTPS, built from the `frontend` folder of the repository.
2. THE backend SHALL answer on `https://<API host>` with a certificate that browsers accept. The API SHALL be under `/api/v1`, the health check at `/health` and the provider webhooks at their current paths.
3. WHEN the frontend calls the backend from the browser or from its server routes THEN the call SHALL use `NEXT_PUBLIC_API_BASE_URL` (`https://<API host>/api/v1`), and the backend SHALL accept the browser calls of the Vercel origin (CORS), and no other origin.
4. THE certificate SHALL be requested and renewed by the Edge by itself.

### Requirement 2: One command to start the backend

**User Story:** As the owner, I want to start and update the backend with Docker Compose on a single VM.

#### Acceptance Criteria

1. `docker-compose.prod.yml` SHALL define the Edge, the API, the worker, the AI worker, the RAG worker, beat, PostgreSQL with pgvector, Redis and MinIO. It SHALL NOT define pgAdmin or Mailpit.
2. THE images SHALL build for `linux/amd64` (the VPS) and for `linux/arm64`, and every third-party image SHALL have an `arm64` variant.
3. THE services SHALL run from the image built from the cloned repository. The code SHALL NOT be mounted from the host, so that a container always runs the code that was built.
4. THE command `docker compose -f docker-compose.prod.yml up -d --build` SHALL bring the whole stack up from an empty VM that has the `.env` file, with the database migrated (Requirement 5).

### Requirement 3: Only the Edge is public

**User Story:** As the owner, I want the database and the internal services to be unreachable from the internet.

#### Acceptance Criteria

1. THE Edge SHALL be the only service with published ports: 80 (certificate challenge and redirect to HTTPS) and 443.
2. PostgreSQL, Redis, MinIO and every worker SHALL be reachable only inside the Docker network, with no published port. The API SHALL be reachable only through the Edge.
3. THE Edge SHALL forward to the API and SHALL add the security headers `Strict-Transport-Security` and `X-Content-Type-Options`. It SHALL allow a request body large enough for a document upload (the limit of the API).
4. THE guide SHALL open only ports 22, 80 and 443 in the provider's cloud firewall when it has one, and SHALL say to restrict port 22 to the owner's address when it is known.

### Requirement 4: It stays up and keeps its data

**User Story:** As the owner, I want the application to survive a restart of the VM or of a container.

#### Acceptance Criteria

1. EVERY service SHALL have `restart: unless-stopped`.
2. PostgreSQL, Redis, MinIO and the API SHALL have a health check, and a service SHALL start only when what it depends on is healthy (`depends_on` with `condition: service_healthy`).
3. THE data of PostgreSQL, MinIO, the model cache (`hf_cache`) and the Edge (certificates) SHALL be in named volumes that survive `docker compose down`.
4. EVERY service SHALL have a memory limit, and the sum of the limits SHALL NOT exceed 12.5 GiB (the figures measured in development). The limits are ceilings: the models load on demand and the workers rarely run together. On the 8 GB instance the guide SHALL add a swap file for the peaks, and SHALL say how to lower the memory (`RAG_MODEL_RESIDENCY=single`) and what to do when a container is killed.
5. EVERY service SHALL rotate its logs (a size limit and a number of files), so that logs never fill the disk.

### Requirement 5: Database ready before the app

**User Story:** As the owner, I want the schema to be created without commands by hand.

#### Acceptance Criteria

1. A one-shot service SHALL run `alembic upgrade head` after the database is healthy, and the API and the workers SHALL start only after it ended successfully.
2. RUNNING it again on a database that is up to date SHALL change nothing and SHALL NOT fail.

### Requirement 6: Configuration and secrets

**User Story:** As the owner, I want no secret in the repository.

#### Acceptance Criteria

1. EVERY secret SHALL be in `backend/.env` on the VM, which is not versioned. The repository SHALL hold `backend/.env.production.example` with placeholders and a comment for each value, and the `.gitignore` SHALL allow that one file.
2. THE database, MinIO and token secrets SHALL NOT have the development defaults (`kiola`, `minioadmin`, `dev-signing-secret`). The guide SHALL show the command that generates each one, and the Compose file SHALL read them from the environment and SHALL refuse to start when one is missing.
3. THE values that depend on the host SHALL be set in that file: `CORS_ALLOWED_ORIGINS` (the Vercel origin), `PUBLIC_BASE_URL` (`https://<API host>`), `OPERATOR_INVITATION_URL` (the Vercel origin and `/register/operator`), `JWT_SECRET_KEY`, `PROVIDER_ENCRYPTION_KEY`, `SMS_WEBHOOK_SIGNING_SECRET`, and the Turnstile keys.
4. THE LLM key SHALL NOT be in any file: it is entered in the dashboard (AI models) and stored encrypted, as in development.
5. THE repository SHALL contain no personal email or password: the seed script and the development test panel use the demo accounts (Requirement 7).

### Requirement 7: Demo accounts and data

**User Story:** As a judge, I want to sign in at once and see the product with data.

#### Acceptance Criteria

1. A script SHALL create, already verified: a platform administrator (`admin_major`) and three approved institutions, each with its administrator (`admin`) and two operators (`operator`). The platform administrator's name, email and password, and one password for each institution, SHALL be read from the environment and SHALL NOT be written in the script. The emails of the institution accounts use the fictitious domain `kiola.demo`.
2. THE script SHALL also create a country and, for each institution, one group with a few contacts and its test kit, so that the dashboard, the lists and the test kit have something to show. The three institutions SHALL have different names, sectors, groups and contacts, so that the isolation between institutions can be seen.
3. RUNNING the script again SHALL create nothing twice and SHALL NOT change an existing password.
4. THE development test panel on the login page SHALL list the same demo accounts, and it SHALL stay hidden in production.
5. THE credentials of one institution (its administrator and two operators share one password) SHALL be given to the judges in the submission form. The other two institutions are for the owner's own tests, and the guide SHALL say which is which.

### Requirement 8: A guide that works from zero

**User Story:** As the owner, I want to follow one document and end with the application running.

#### Acceptance Criteria

1. `docs/deployment.md` SHALL be in English and SHALL give every command, in order: creating the VM (shape, image, network rules), the first login, system updates, Docker, firewall, swap, the DuckDNS name and its refresh, cloning a private repository with a read-only key, the `.env` file, the first start, the demo accounts, the Vercel project and its variables, and the final checks.
2. THE guide SHALL also give the commands to update (pull and rebuild), to read logs, to restart one service, to back up and restore the database, and to roll back.
3. THE guide SHALL list the failures that are expected, with the symptom and the fix: "insufficient instance capacity" when launching the instance, a certificate that is not issued (ports, DNS), `CORS` errors, a container killed for memory, and a build that runs out of disk.
4. A script `deploy/smoke_test.sh` SHALL check the deployed backend from outside: the health check, the redirect from HTTP to HTTPS, the CORS answer for the Vercel origin and for another origin, the refusal of the internal ports, and a sign-in with a demo account. It SHALL print one line for each check and exit with a code that is not 0 when one fails.

### Requirement 9: Verified before it is deployed

**User Story:** As the owner, I want to know the files are correct before I use the VM.

#### Acceptance Criteria

1. `docker compose -f docker-compose.prod.yml config` SHALL pass with the example environment, and a test SHALL check the Compose file for the rules above: only the Edge publishes ports, every service restarts, no host mount, no pgAdmin or Mailpit, and a limit and a log rotation on every service.
2. THE stack SHALL be started on the development machine with the Edge on a local name, the migration and the demo script SHALL run, and the smoke test SHALL pass against it.
3. THE `amd64` build is the one of the development machine and of the instance. THE `arm64` build SHALL also be attempted with `docker buildx` and QEMU where the machine allows it, and the result SHALL be reported as proven or not verified.
4. `pytest` of the backend (including the test of the seed script) and the checks of the frontend SHALL pass.
