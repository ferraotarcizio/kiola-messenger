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

Governments and NGOs send important messages by bulk SMS: vaccination dates, planting advice, school registration. SMS reaches a wide audience, but in most institutional campaigns, communication is one-way. A citizen who does not understand a message cannot ask, and the institution never learns what was unclear.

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
flowchart TB
    subgraph CITIZEN["01 · Citizen"]
        A(["Citizen's phone"])
    end

    subgraph SMS["02 · SMS communication"]
        B["SMS provider"]
        P["Twilio · Vonage · Infobip<br/>Telnyx · Virtual SMS"]
        P -.- B
    end

    subgraph KIOLA["03 · Kiola Messenger — AI processing"]
        C["FastAPI webhook<br/>Signature verification"]
        D["Message processing<br/>Campaign identification"]
        E["Celery queue"]
        F{"LLM with tool calling"}
        G[("Approved documents<br/>Hybrid RAG · pgvector")]

        C --> D --> E --> F
        F -- "Search" --> G
        G -- "Retrieved information" --> F
    end

    subgraph RESPONSE["04 · Response management"]
        H["Send SMS answer"]
        I["Escalate to<br/>human assistance"]
        J["Remain silent"]
        K["Operator inbox"]

        I --> K
    end

    A -- "SMS question" --> B
    B -- "Signed webhook" --> C

    F --> H
    F --> I
    F --> J

    H --> B
    K -- "Human response" --> B
    B -- "SMS reply" --> A

    %% Visual styling
    classDef citizen fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A,stroke-width:2px;
    classDef sms fill:#FEF3C7,stroke:#D97706,color:#78350F,stroke-width:2px;
    classDef backend fill:#CCFBF1,stroke:#0D9488,color:#134E4A,stroke-width:2px;
    classDef ai fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95,stroke-width:2px;
    classDef human fill:#FFEDD5,stroke:#EA580C,color:#7C2D12,stroke-width:2px;
    classDef silent fill:#E2E8F0,stroke:#64748B,color:#334155,stroke-width:1.5px;

    class A citizen;
    class B,P sms;
    class C,D,E backend;
    class F,G ai;
    class H backend;
    class I,K human;
    class J silent;
```

### Architectural design principles

The design choices that keep the AI safe to put in front of citizens:

- **Controlled AI responses:** tool-calling architecture with server-side validation of AI-generated responses.
- **SMS-aware communication:** automated enforcement of message length and response limits.
- **Multi-tenant isolation:** database-level restriction of information retrieval to the relevant institution and campaign.
- **Hybrid retrieval:** semantic search and BM25 keyword ranking, combined through Reciprocal Rank Fusion (RRF), with optional reranking.
- **Evidence-based responses:** answers grounded in approved institutional documents, with automatic escalation when sufficient information is unavailable.
- **Concurrency management:** safeguards against outdated responses and conflicts between automated and human-assisted conversations.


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
| Hosting | Vercel for the frontend, one Linux VM for the backend|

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

(On Windows PowerShell, write the command on one line.) 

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

Kiola Messenger includes 1,023 automated tests (667 backend and 356 frontend), covering application functionality, property-based testing, retrieval performance and localisation. The standard container-based execution skips 39 deployment-related tests that require access to the repository root.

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

- **Specs** (`.kiro/specs`): 20 specs, each with requirements, design and tasks, for every feature that touched more than one layer. Tasks cite the requirements they cover. Optional test tasks that were not written are left unchecked and say so.
- **Steering** (`.kiro/steering`): six files. Four are always on (product description, project rules, the API response envelope, the tech stack) and two run as slash commands: `/review-backend-n-plus-one` and `/scan-secrets`.
- **Hooks** (`.kiro/hooks`): ruff on every saved backend file and ESLint on every saved frontend file, in the IDE 1.0 `v1` format.
- **MCP** (`.kiro/settings/mcp.json`): `postgres` through a read-only role that cannot read password hashes or tokens, plus `twilio-docs` and `vonage-docs` for the provider adapters.
- **Property-based testing**: Hypothesis for chunking, rank fusion, hybrid ranking and search scoping.


## Licence

Kiola Messenger is licensed under the [MIT Licence](LICENSE).

Copyright © 2026 Tarcízio Ferrão.

Third-party models, libraries and services remain subject to their respective licences and terms of use.