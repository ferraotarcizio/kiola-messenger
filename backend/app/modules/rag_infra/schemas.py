"""Pydantic schemas for the rag_infra module."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.modules.messaging.schemas import DataResponse, Envelope, ListResponse
from app.modules.rag_infra.enums import DocumentStatus

__all__ = [
    "ChunkResult",
    "DocumentDataResponse",
    "DocumentListResponse",
    "DocumentResponse",
    "Envelope",
    "ResponsesDataResponse",
    "ResponsesRequest",
]

MAX_QUESTION_LENGTH = 1000
MAX_RESPONSES_LIMIT = 10


# --------------------------------------------------------------------------- requests
class ResponsesRequest(BaseModel):
    """Body of `POST /rag-infra/responses`. The question stays out of the URL and the logs."""

    group_id: str
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_LENGTH)
    ]
    max_responses: int = Field(default=5, ge=1, le=MAX_RESPONSES_LIMIT)


# --------------------------------------------------------------------------- responses
class DocumentResponse(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    group_name: str
    filename: str
    size_bytes: int
    status: DocumentStatus
    error: str | None = None
    chunk_count: int
    processed_chunks: int
    created_at: datetime
    updated_at: datetime


class ChunkResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    content: str
    # Cosine similarity of the embeddings (0 to 1).
    similarity: float
    # Share of the question's rare terms found in the passage; null for a semantic-only hit.
    lexical_coverage: float | None = None
    # The fusion score after the role factor. Without a reranker the results follow it.
    score: float
    # Where the passage comes from. Absent for documents added before the structure was kept.
    section: str | None = None
    page_start: int | None = None
    page_end: int | None = None
    role: str = "main"
    # The score of the reranker, when one is active.
    rerank_score: float | None = None


DocumentDataResponse = DataResponse[DocumentResponse]
DocumentListResponse = ListResponse[DocumentResponse]


class ResponsesDataResponse(BaseModel):
    success: bool
    message: str
    local: str
    data: list[ChunkResult] | None = None
