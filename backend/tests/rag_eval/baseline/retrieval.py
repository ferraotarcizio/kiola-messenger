"""Frozen copy of the retrieval of the first hybrid version (`service.search_response`).

The original function is split in two so that the benchmark can sweep the admission thresholds
without searching again: `candidates` runs the three statements and returns every fused
candidate with its cosine and lexical coverage, and `admit` applies the admission rule. Their
composition, `search_response`, behaves exactly like the original.

DO NOT EDIT. See `README.md` in this folder.
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.rag_infra.models import Document, DocumentChunk
from tests.rag_eval.baseline import search

DEFAULT_MIN_SIMILARITY = 0.50
DEFAULT_MIN_LEXICAL_COVERAGE = 0.60


def candidates(
    db: Session,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question: str,
    embedded_question: list[float],
) -> list[dict[str, Any]]:
    """Every fused candidate, best first, before the admission rule."""
    semantic = search.semantic_search(db, institution_id, group_id, embedded_question)
    lexical = search.lexical_search(db, institution_id, group_id, question)
    fused = search.fuse_rankings(
        [[hit.chunk_id for hit in semantic], [hit.chunk_id for hit in lexical]]
    )
    if not fused:
        return []

    distance = DocumentChunk.embedding.cosine_distance(embedded_question)
    rows = db.execute(
        select(
            DocumentChunk.id,
            DocumentChunk.document_id,
            Document.filename,
            DocumentChunk.content,
            (1 - distance).label("cosine"),
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.id.in_([chunk_id for chunk_id, _ in fused]),
            DocumentChunk.institution_id == institution_id,
            DocumentChunk.group_id == group_id,
        )
    ).all()
    details = {row.id: row for row in rows}
    coverage = {hit.chunk_id: hit.coverage for hit in lexical}

    result: list[dict[str, Any]] = []
    for chunk_id, score in fused:
        row = details.get(chunk_id)
        if row is None:
            continue
        chunk_coverage = coverage.get(chunk_id)
        result.append(
            {
                "chunk_id": row.id,
                "document_id": row.document_id,
                "filename": row.filename,
                "content": row.content,
                "similarity": round(float(row.cosine), 4),
                "lexical_coverage": None if chunk_coverage is None else round(chunk_coverage, 4),
                "score": round(score, 6),
            }
        )
    return result


def admit(
    found: list[dict[str, Any]],
    max_responses: int,
    min_similarity: float = DEFAULT_MIN_SIMILARITY,
    min_coverage: float = DEFAULT_MIN_LEXICAL_COVERAGE,
) -> list[dict[str, Any]]:
    """The admission rule: cosine at least `min_similarity` OR coverage at least `min_coverage`."""
    results: list[dict[str, Any]] = []
    for item in found:
        coverage = item["lexical_coverage"]
        if item["similarity"] < min_similarity and (coverage is None or coverage < min_coverage):
            continue
        results.append(item)
        if len(results) == max_responses:
            break
    return results


def search_response(
    db: Session,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question: str,
    embedded_question: list[float],
    max_responses: int = 5,
) -> list[dict[str, Any]]:
    return admit(
        candidates(db, institution_id, group_id, question, embedded_question), max_responses
    )
