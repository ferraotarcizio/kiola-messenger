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
- Africa's Talking (SMS gateway, sandbox initially)
- Docker / Docker Compose
- Oracle Cloud Infrastructure (OCI) — initial hosting
