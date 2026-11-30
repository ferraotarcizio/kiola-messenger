"""The three parts of the hybrid search: semantic ranking, lexical ranking and their fusion.

Every function is scoped to one institution and one group, and only reads chunks of `ready`
documents. Nothing here depends on a language, a type of document or a subject.
"""
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import ARRAY, Text, bindparam, select, text
from sqlalchemy.orm import Session

from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.models import Document, DocumentChunk
from tests.rag_eval.baseline.lexical import query_terms

# How many candidates each ranking contributes to the fusion.
CANDIDATES_PER_LIST = 20
# Reciprocal Rank Fusion: a chunk at position `r` in a list earns 1 / (RRF_K + r).
RRF_K = 60
# BM25 constants (the usual values).
BM25_K1 = 1.2
BM25_B = 0.75


@dataclass(frozen=True)
class SemanticHit:
    chunk_id: uuid.UUID
    cosine: float


@dataclass(frozen=True)
class LexicalHit:
    chunk_id: uuid.UUID
    bm25: float
    # Share (0 to 1) of the question's total term weight that the chunk contains.
    coverage: float


def semantic_search(
    db: Session,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    embedded_question: list[float],
    limit: int = CANDIDATES_PER_LIST,
) -> list[SemanticHit]:
    """The chunks of the group closest in meaning to the question, best first (one statement)."""
    distance = DocumentChunk.embedding.cosine_distance(embedded_question)
    stmt = (
        select(DocumentChunk.id, (1 - distance).label("cosine"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.institution_id == institution_id,
            DocumentChunk.group_id == group_id,
            Document.status == DocumentStatus.READY,
        )
        .order_by(distance, DocumentChunk.id)
        .limit(limit)
    )
    return [SemanticHit(row.id, float(row.cosine)) for row in db.execute(stmt).all()]


# BM25 over the inverted index, in one statement. The statistics (number of chunks, average
# length, how many chunks contain each term) come from the `ready` chunks of the group only, so
# a term is rare or common relative to this group and no word list is needed.
#
# `coverage` is the weight of the question's terms found in the chunk divided by the weight of all
# of them, but the divisor is never smaller than the weight of a term found in a single chunk.
# Without that floor, a question made only of common words ("the", "what is") would reach a
# coverage of 1 in every chunk that contains them.
_LEXICAL_SQL = text(
    """
    WITH scope AS (
        SELECT c.id, c.token_count
        FROM document_chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE c.institution_id = :institution_id
          AND c.group_id = :group_id
          AND d.status = :ready
    ),
    stats AS (
        SELECT count(*)::float8 AS n, GREATEST(avg(token_count), 1)::float8 AS avgdl FROM scope
    ),
    df AS (
        SELECT t.term, count(*)::float8 AS df
        FROM document_chunk_terms t
        JOIN scope s ON s.id = t.chunk_id
        WHERE t.institution_id = :institution_id
          AND t.group_id = :group_id
          AND t.term = ANY(:terms)
        GROUP BY t.term
    ),
    idf AS (
        SELECT df.term, ln(1 + (stats.n - df.df + 0.5) / (df.df + 0.5)) AS idf
        FROM df CROSS JOIN stats
    ),
    total AS (
        SELECT GREATEST(sum(idf), (SELECT ln(1 + (n - 0.5) / 1.5) FROM stats)) AS total FROM idf
    )
    SELECT t.chunk_id,
           sum(idf.idf * t.tf * (:k1 + 1)
               / (t.tf + :k1 * (1 - :b + :b * s.token_count::float8 / stats.avgdl))) AS bm25,
           sum(idf.idf) / total.total AS coverage
    FROM document_chunk_terms t
    JOIN idf ON idf.term = t.term
    JOIN scope s ON s.id = t.chunk_id
    CROSS JOIN stats
    CROSS JOIN total
    WHERE t.institution_id = :institution_id AND t.group_id = :group_id
    GROUP BY t.chunk_id, stats.avgdl, total.total
    ORDER BY bm25 DESC, t.chunk_id
    LIMIT :limit
    """
).bindparams(bindparam("terms", type_=ARRAY(Text)))


def lexical_search(
    db: Session,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question: str,
    limit: int = CANDIDATES_PER_LIST,
) -> list[LexicalHit]:
    """The chunks of the group that share the most informative terms with the question.

    The terms are the question's words and pairs of neighbouring words. A question without any
    word gives an empty list and no statement is run.
    """
    terms = query_terms(question)
    if not terms:
        return []
    rows = db.execute(
        _LEXICAL_SQL,
        {
            "institution_id": institution_id,
            "group_id": group_id,
            "ready": DocumentStatus.READY.name,
            "terms": terms,
            "k1": BM25_K1,
            "b": BM25_B,
            "limit": limit,
        },
    ).all()
    return [LexicalHit(row.chunk_id, float(row.bm25), float(row.coverage)) for row in rows]


def fuse_rankings(
    rankings: Sequence[Sequence[uuid.UUID]], k: int = RRF_K
) -> list[tuple[uuid.UUID, float]]:
    """Merge rankings with Reciprocal Rank Fusion. Returns `(chunk_id, score)`, best first.

    Only the position of a chunk in each list counts, so the scores of the lists (a cosine and a
    BM25 value) never have to be compared. A chunk found by several lists beats one found by
    one. Equal scores are ordered by id, so the result is always the same.
    """
    scores: dict[uuid.UUID, float] = defaultdict(float)
    for ranking in rankings:
        for position, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] += 1.0 / (k + position)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
