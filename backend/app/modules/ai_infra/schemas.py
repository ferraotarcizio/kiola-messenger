"""Pydantic schemas for the ai_infra module.

The request models carry no Pydantic constraints on purpose: bad input (a blank name, a missing
key) must come back as ``success: false`` in the Envelope, not as a bare 422. The service
validates everything. The API key never appears in a response: it is shown as the mask.
"""
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.modules.ai_infra.enums import QueryOutcome
from app.modules.messaging.schemas import DataResponse, Envelope, ListResponse

# --------------------------------------------------------------------------- requests


class AIModelCreateRequest(BaseModel):
    display_name: str = ""
    model_name: str = ""
    api_key: str = ""
    base_url: str | None = None


class AIModelUpdateRequest(BaseModel):
    """Only fields present in the payload are applied (``model_fields_set``).

    A blank `api_key`, or one equal to the mask, keeps the stored key. A blank `base_url`
    goes back to the OpenAI default.
    """

    display_name: str | None = None
    model_name: str | None = None
    api_key: str | None = None
    base_url: str | None = None


class QueryRequest(BaseModel):
    """Body of `POST /ai-infra/query`. The institution comes from the JWT, never from here."""

    query: str = ""
    group_id: str = ""
    destination_number: str = ""


# --------------------------------------------------------------------------- responses


class AIModelResponse(BaseModel):
    id: uuid.UUID
    display_name: str
    model_name: str
    base_url: str | None
    api_key: str  # always the mask
    is_preferred: bool
    created_at: datetime


class QueryData(BaseModel):
    query: str
    institution_id: uuid.UUID
    group_id: uuid.UUID
    destination_number: str
    outcome: QueryOutcome
    replies: list[str]
    user_message: str | None = None
    escalation_note: str | None = None
    reason: str | None = None
    # The transcript in the OpenAI format, without the system message.
    messages: list[dict[str, Any]]


AIModelListResponse = ListResponse[AIModelResponse]
AIModelDetailResponse = DataResponse[AIModelResponse]
AIModelActionResponse = Envelope
QueryResponse = DataResponse[QueryData]
