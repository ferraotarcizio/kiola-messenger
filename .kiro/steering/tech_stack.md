---
inclusion: always
---

# Kiola Messenger — Technology Stack

Modular, containerized backend with a separately deployed web frontend. Designed for asynchronous SMS processing, institutional data isolation, document-based AI responses, and future migration to managed cloud services.

## Frontend

- Next.js
- TypeScript
- Tailwind CSS
- Vercel (hosting/deployment)

## Backend

- Python
- FastAPI
- PostgreSQL
- pgvector (vector storage and semantic similarity search for RAG)
- MinIO (S3-compatible object storage)
- Redis (Celery broker / caching)
- Celery Worker
- Celery Beat
- LLM API
- Embedding Model
- SMS providers, one adapter each (see `.kiro/specs/multi-providers/`):
  - Virtual provider, built in and used by the Test Kit (virtual phones, no real SMS)
  - Twilio (Trial account, the only one prepared for live testing)
  - Vonage, Infobip and Telnyx (built from the documented payloads, no live or automated tests yet)
- Docker / Docker Compose
- One Ubuntu VPS (x86_64, 8 GB) — hosting of the backend containers
