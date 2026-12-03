<div align="center">

<img src="frontend/public/kiola_logo.png" alt="Kiola Messenger logo" width="96" />

# Kiola Messenger

**Turn one-way SMS announcements into two-way conversations, answered by AI using your approved documents.**

[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB.svg)
![Next.js 16](https://img.shields.io/badge/Next.js-16-000000.svg)
![Built with Kiro](https://img.shields.io/badge/built%20with-Kiro%20IDE-8A4FFF.svg)

[Live app](https://kiola-messenger.vercel.app) · [Deployment guide](docs/deployment.md) · [Specs](.kiro/specs) · [Roadmap](#roadmap)

<!-- Add after submission: Devpost page and demo video links -->

</div>

---

Governments and NGOs send important messages by bulk SMS: vaccination dates, planting advice, school registration. SMS reaches everybody, but it only goes one way. A citizen who does not understand a message cannot ask, and the institution never learns what was unclear.

**Kiola keeps SMS, the one channel that reaches people without a smartphone or internet, and makes it a conversation.** A citizen replies to a campaign message with a question. Kiola finds the right institution and campaign, searches only that institution's approved documents, and answers in an SMS. When the documents do not answer the question, it does not guess: it tells the citizen that the question was forwarded, and a person takes over with a note on what was missing.

> Kiola Messenger is a submission to the **Kiroween Hackathon 2026** (category: Frankenstein). It was built with the **Kiro IDE**, and the [`.kiro`](.kiro) directory holds the specs, steering files, hooks and MCP configuration that drove the build.

## Contents

- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Run it locally](#run-it-locally)
- [Tests](#tests)
- [Deployment](#deployment)
- [Project structure](#project-structure)
- [Built with Kiro](#built-with-kiro)
- [For the Kiroween judges](#for-the-kiroween-judges)
- [Roadmap](#roadmap)
- [Licence](#licence)

## What it does

| For | Features |
| --- | --- |
| **Institutions** | Groups (a group is a campaign) and contacts, with bulk import of up to 200 contacts at a time. Broadcasts with delivery tracking (sent, delivered, failed). PDF documents per group as the only knowledge the AI may use. |
| **Citizens** | Reply by plain SMS and get an answer in the same conversation, in their own language. `STOP` opts them out of every message from that institution. |
| **Operators** | An inbox of conversations, marked solved or unsolved. When the AI escalates, the conversation arrives with a note. While a person has it, the AI stays silent. |
| **Administrators** | Roles (platform admin, institution admin, operator), SMS provider setup with copyable webhook URLs, AI model setup with encrypted keys, operator invitations, and a dashboard with conversation, contact and message counters. |
| **Everyone** | A Portuguese and English interface, and a **Test Kit**: virtual phones next to the operator view, so the whole loop can be tried without a real SMS account. |

Every institution is isolated from the others: its contacts, groups, documents and AI models are never visible to another one.

## How it works

```mermaid
flowchart LR
    citizen(["Citizen's phone"]) -- "SMS reply" --> provider["SMS provider<br/>Twilio, Vonage, Infobip, Telnyx<br/>or the built-in Virtual provider"]
    provider -- "signed webhook" --> api["FastAPI webhook<br/>verify signature"]
    api --> record["Record the message<br/>handle STOP"]
    record -- "Celery queue: ai" --> worker["AI worker"]
    worker --> llm{"LLM with three tools"}
    llm -- "search_official_responses" --> search[("PostgreSQL + pgvector<br/>hybrid search")]
    llm -- "respond_to_user" --> provider
    llm -- "scale_to_specialist" --> inbox["Operator inbox<br/>with a note"]
    llm -- "stay_silent" --> end1(["No reply"])
    provider -- "SMS answer" --> citizen
```

The design choices that keep the AI safe to put in front of citizens:

- **The model never talks to the citizen directly.** It has three tools: `respond_to_user`, `scale_to_specialist` and `stay_silent`. Plain text is rejected and counted as an invalid attempt.
- **SMS limits are enforced by the server**, not by the prompt: at most 160 characters per message and 4 messages per answer. An invalid call goes back to the model with the reason, and three invalid attempts escalate to a person.
- **Retrieval is scoped by code.** Every search filters by the institution and group of the stored message. The tools have no parameter for either, so the model cannot ask for another institution's documents.
- **Hybrid retrieval**: semantic search (pgvector, cosine) and keyword search (BM25 over an inverted index in PostgreSQL), merged with Reciprocal Rank Fusion, with an optional cross-encoder reranker. A passage is admitted only if its cosine similarity reaches `RAG_MIN_SIMILARITY` (0.50) or its lexical coverage reaches `RAG_MIN_LEXICAL_COVERAGE` (0.60).
- **No answer without evidence.** If no passage is admitted, the model is instructed to escalate instead of using general knowledge.
- **Races are handled.** If an operator replies, or a newer message arrives, while the LLM is thinking, the answer is discarded. The conversation is checked again under a row lock before anything is stored.
- **Failures escalate quietly.** If the LLM is unavailable or times out, the conversation goes to a person with a note, and the citizen is not sent a half-answer.
- **Secrets stay secret.** Provider and LLM keys are encrypted at rest (Fernet), webhooks are verified by signature, and a model's base URL must be `https` and public.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, hosted on Vercel |
| API | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Data | PostgreSQL with pgvector and pg_trgm, Redis, MinIO (S3-compatible, for documents) |
| Background work | Celery with three workers (default, AI, document ingestion) and Celery Beat |
| AI | Any OpenAI-compatible chat API with tool calling, chosen per institution in the interface. Embeddings run locally with `Qwen/Qwen3-Embedding-0.6B`. Optional local reranker |
| SMS | One adapter per provider (Virtual, Twilio, Vonage, Infobip, Telnyx) behind a neutral message format |
| Packaging | Docker and Docker Compose. Caddy for HTTPS in production |
| Hosting | Vercel for the frontend, one Linux VM for the backend (the guide uses an AWS EC2 instance; any Ubuntu VPS with 8 GB works the same way) |

## Run it locally

You need **Docker** (with Compose), **Node.js 20 or later** and **Git**. The AI models run on the CPU, so **8 GB of RAM** is comfortable.

**1. Get the code and create the environment file**

```bash
git clone https://github.com/ferraotarcizio/kiola-messenger.git
cd kiola-messenger
cp backend/.env.example backend/.env
```

**2. Generate the two secrets** that the example leaves empty. Each command prints a `NAME=value` line: in `backend/.env`, replace the existing empty `JWT_SECRET_KEY=` and `PROVIDER_ENCRYPTION_KEY=` lines with them.

```bash
docker compose run --rm backend python -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(32))"
docker compose run --rm backend python -c "from cryptography.fernet import Fernet; print('PROVIDER_ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
```

**3. Start the backend** (the first build installs PyTorch and takes a few minutes), then create the tables:

```bash
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

**4. Create the demo accounts.** This creates a platform administrator and three demo institutions (health, agriculture, education), each with an administrator, two operators, a group with contacts and its Test Kit. The values below are **development passwords** that match the "Test users" panel of the login page. Use your own for anything public.

```bash
docker compose exec \
  -e DEMO_PLATFORM_ADMIN_NAME="Demo Platform Admin" \
  -e DEMO_PLATFORM_ADMIN_EMAIL="platform@kiola.demo" \
  -e DEMO_PLATFORM_ADMIN_PASSWORD="Platform@Demo26" \
  -e DEMO_HEALTH_PASSWORD="Health@Demo26" \
  -e DEMO_AGRICULTURE_PASSWORD="Agriculture@Demo26" \
  -e DEMO_EDUCATION_PASSWORD="Education@Demo26" \
  backend python -m scripts.seed_demo
```

(On Windows PowerShell, write the command on one line.) Running it again creates nothing twice.

**5. Start the frontend**

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open <http://localhost:3000>. In development the login page has a **Test users** button that fills in the demo credentials.

**6. Try the whole loop**

1. Sign in as the **platform administrator** and open **AI models → Add**. Enter a name, the model, your API key and the `https` base URL of any OpenAI-compatible provider, and mark it as preferred. One model serves every institution that has none of its own. The key is stored encrypted, and there is no key in any file.
2. Sign in as `health.admin@kiola.demo`, open **Documents → Add**, choose the group **Group Test 1**, and upload a PDF (up to 3 MB, up to 3 per group). Wait for the status `ready`. The first run downloads the embedding model (about 1.5 GB), so the first answer is slow.
3. Open **Messages → Test**. Send a broadcast to the group, then reply from a virtual phone with a question the document answers. The AI answers by SMS. Ask something the document does not cover and the conversation escalates to the operator view with a note.

The virtual phones belong to the groups **Group Test 1** and **Group Test 2**, so the document must be in one of them.

**Local services**

| Service | Address |
| --- | --- |
| Frontend | <http://localhost:3000> |
| API and interactive docs | <http://localhost:8000/docs> |
| pgAdmin | <http://localhost:5050> |
| Mailpit (development email) | <http://localhost:8025> |
| MinIO console | <http://localhost:9001> |

More detail on each endpoint is in [`docs/development_endpoints.md`](docs/development_endpoints.md).

## Tests

```bash
# Backend (inside the container)
docker compose exec backend pip install -r requirements-dev.txt
docker compose exec backend python -m pytest tests -q

# Frontend
cd frontend
npm run test:run
npx tsc --noEmit
npm run lint
```

There are more than 1,000 automated tests: 667 for the backend and 356 for the frontend. They include property-based tests (Hypothesis) for the retrieval layer, a retrieval benchmark in `backend/tests/rag_eval`, and guard tests that fail if text is hard-coded in the interface or a menu link has no page. Inside the container, 39 backend tests that read `docker-compose.prod.yml` are skipped because the container cannot see the repository root, so the plain command above reports 628 passed. To run them too, copy `docker-compose.prod.yml`, `deploy/Caddyfile`, `backend/.env.production.example` and `.gitignore` to `/repo` in the container and set `KIOLA_REPO_ROOT=/repo`.

## Deployment

The frontend runs on **Vercel** and the backend on one Linux VM with Docker Compose, with **Caddy** in front for a free HTTPS certificate on a DuckDNS name. The guide uses an AWS EC2 instance (`m7i-flex.large`, 8 GB); any Ubuntu VPS with the same memory works the same way. [`docs/deployment.md`](docs/deployment.md) takes you from an empty instance to a running application, with the update, backup, restore and rollback commands and a table of expected failures. [`deploy/smoke_test.sh`](deploy/smoke_test.sh) checks the result from outside (health, HTTPS redirect, CORS, closed internal ports, and a sign-in).

## Project structure

```text
kiola-messenger/
├── frontend/                 Next.js app (App Router, English and Portuguese dictionaries)
│   └── src/{app, components, lib, helpers, types}
├── backend/
│   ├── app/
│   │   ├── modules/          users, institutions, messaging, providers, ai_infra, rag_infra, dashboard, admin, billing
│   │   ├── integrations/     llm, embeddings, reranker, multi_providers, storage, email, turnstile
│   │   ├── workers/          Celery tasks (AI answering, document ingestion, sending)
│   │   └── core/ db/         settings, security, sessions
│   ├── alembic/              database migrations
│   ├── scripts/              seed scripts for the demo accounts
│   └── tests/                unit, property-based and benchmark tests
├── deploy/                   Caddyfile and the smoke test
├── docs/                     deployment guide and development endpoints
├── .kiro/                    specs, steering files, hooks and MCP configuration
├── docker-compose.yml        development stack
└── docker-compose.prod.yml   production stack
```

## Built with Kiro

Everything was built in the **Kiro IDE**, and the work is in [`.kiro`](.kiro):

- **Specs** (`.kiro/specs`): 19 specs, each with requirements, design and tasks, for every feature that touched more than one layer. Tasks cite the requirements they cover. Optional test tasks that were not written are left unchecked and say so.
- **Steering** (`.kiro/steering`): six files. Four are always on (product description, project rules, the API response envelope, the tech stack) and two run as slash commands: `/review-backend-n-plus-one` and `/scan-secrets`.
- **Hooks** (`.kiro/hooks`): ruff on every saved backend file and ESLint on every saved frontend file, in the IDE 1.0 `v1` format.
- **MCP** (`.kiro/settings/mcp.json`): `postgres` through a read-only role that cannot read password hashes or tokens, plus `twilio-docs` and `vonage-docs` for the provider adapters.
- **Property-based testing**: Hypothesis for chunking, rank fusion, hybrid ranking and search scoping.

## For the Kiroween judges

The live app is at <https://kiola-messenger.vercel.app>. Sign-in credentials are in the **private field of the Devpost submission form**, not in this repository. The two-minute test is in the project description on Devpost, and the same steps are in [Try the whole loop](#run-it-locally) above: open **Messages → Test**, send a broadcast, reply from a virtual phone with a question, then with one the documents do not cover.

The SMS channel in the demo is simulated by the Test Kit, which runs the same webhook, queue, retrieval and LLM path as a real provider. The Twilio, Vonage, Infobip and Telnyx adapters are written against the providers' documented payloads. Vonage, Infobip and Telnyx have no live or automated tests yet.

## Roadmap

Planned and not built yet. The interface shows several of these as "Coming soon".

- Analytics on recurring questions and information gaps. The escalation notes are already stored per conversation, so the data is there; the aggregation is not.
- A confirmation SMS for `STOP`, notifications to operators when a conversation escalates, and assigning conversations to an operator in the interface.
- OCR, and document formats other than PDF.
- Automated and live tests for the Vonage, Infobip and Telnyx adapters, and automated tests for isolation between institutions.
- A shared number per institution, so a reply to an older campaign is routed correctly.
- Tutorials, institution search, billing, and password reset by email.

## Licence

[MIT](LICENSE) © 2026 Tarcízio Ferrão.

The embedding model `Qwen/Qwen3-Embedding-0.6B` and the optional reranker are downloaded from Hugging Face and used under their own licences. The SMS providers' APIs are used under their terms.
