"""API routes for the rag_infra module (prefix `/rag-infra`).

All routes are for institution Members (`admin` or `operator`). The institution id and the
user id come from the JWT only, never from the request.
"""

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.jwt import CallerIdentity, get_member_identity
from app.core.pagination import PaginationParams, pagination_params
from app.db.session import get_db
from app.integrations.embeddings.client import embed_question
from app.modules.rag_infra import service
from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.models import Document
from app.modules.rag_infra.schemas import (
    ChunkResult,
    DocumentDataResponse,
    DocumentListResponse,
    DocumentResponse,
    Envelope,
    ResponsesDataResponse,
    ResponsesRequest,
)

router = APIRouter(prefix="/rag-infra", tags=["rag-infra"])


def _error_message(exc: Exception) -> str:
    """Expected business errors keep their message; anything else uses the generic envelope."""
    if isinstance(exc, service.RagInfraError):
        return exc.message
    return f"Something went wrong: {exc}"


def _document_response(document: Document, group_name: str) -> DocumentResponse:
    return DocumentResponse(
        id=document.id,
        group_id=document.group_id,
        group_name=group_name,
        filename=document.filename,
        size_bytes=document.size_bytes,
        status=document.status,
        error=document.error,
        chunk_count=document.chunk_count,
        processed_chunks=document.processed_chunks,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.post("/upload-documents", response_model=DocumentDataResponse)
def upload_documents(
    group_id: str = Form(...),
    file: UploadFile = File(...),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> DocumentDataResponse:
    """Add a PDF to a group. The text is extracted and embedded in the background."""
    local = "upload_documents"
    try:
        # One byte more than the limit is enough to know the file is too large.
        content = file.file.read(service.MAX_DOCUMENT_BYTES + 1)
        document, group_name = service.upload_document(
            db, identity.institution_id, identity.user_id, group_id, file.filename, content
        )
        return DocumentDataResponse(
            success=True,
            message="Document received! It is being processed.",
            local=local,
            data=_document_response(document, group_name),
        )
    except Exception as exc:
        return DocumentDataResponse(success=False, message=_error_message(exc), local=local)
    finally:
        file.file.close()


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(
    group_id: str | None = Query(None),
    document_status: list[DocumentStatus] | None = Query(None, alias="status"),
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    """List one page of the institution's documents, newest first."""
    local = "document_list"
    try:
        rows, pagination = service.list_documents(
            db, identity.institution_id, params, group_id, document_status
        )
        return DocumentListResponse(
            success=True,
            message="Documents retrieved successfully!",
            local=local,
            data=[_document_response(document, group_name) for document, group_name in rows],
            pagination=pagination,
        )
    except Exception as exc:
        return DocumentListResponse(success=False, message=_error_message(exc), local=local)


@router.get("/documents/{document_id}", response_model=DocumentDataResponse)
def get_document(
    document_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> DocumentDataResponse:
    """Return one document with its processing progress."""
    local = "document_detail"
    try:
        document, group_name = service.get_document(db, identity.institution_id, document_id)
        return DocumentDataResponse(
            success=True,
            message="Document retrieved successfully!",
            local=local,
            data=_document_response(document, group_name),
        )
    except Exception as exc:
        return DocumentDataResponse(success=False, message=_error_message(exc), local=local)


@router.delete("/documents/{document_id}", response_model=Envelope)
def delete_document(
    document_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> Envelope:
    """Delete a document with its passages and its stored PDF."""
    local = "document_delete"
    try:
        service.delete_document(db, identity.institution_id, document_id)
        return Envelope(success=True, message="Document deleted successfully!", local=local)
    except Exception as exc:
        return Envelope(success=False, message=_error_message(exc), local=local)


@router.post("/responses", response_model=ResponsesDataResponse)
def responses(
    payload: ResponsesRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ResponsesDataResponse:
    """Return the passages of one group that best match a question (no LLM involved)."""
    local = "responses"
    try:
        # The group is checked first so that an unknown group never loads the model.
        group = service.get_group(db, identity.institution_id, payload.group_id)
        vector = embed_question(payload.question)
        results = service.search_response(
            db, identity.institution_id, group.id, payload.question, vector, payload.max_responses
        )
        return ResponsesDataResponse(
            success=True,
            message="Passages retrieved successfully!"
            if results
            else "No relevant passages found.",
            local=local,
            data=[ChunkResult(**result) for result in results],
        )
    except Exception as exc:
        return ResponsesDataResponse(success=False, message=_error_message(exc), local=local)
