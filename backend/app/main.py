"""Kiola Messenger — FastAPI application entrypoint."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api_router import api_router
from app.integrations.storage.client import ensure_bucket
from app.modules.providers.webhooks import router as webhooks_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Create the document bucket when it is missing. A storage outage must not stop the API."""
    try:
        ensure_bucket()
    except Exception:
        logger.warning("Object storage is not ready; the bucket will be checked on first upload.")
    yield


app = FastAPI(title="Kiola Messenger API", version="0.1.0", lifespan=lifespan)

allowed_origins = os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")
# Provider webhooks live outside /api/v1 and use the provider's authenticity check, not a JWT.
app.include_router(webhooks_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Simple health check endpoint."""
    return {"status": "ok"}
