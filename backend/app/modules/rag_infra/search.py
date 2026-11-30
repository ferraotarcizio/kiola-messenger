"""The three parts of the hybrid search: semantic ranking, lexical ranking and their fusion.

Every function is scoped to one institution and one group, and only reads chunks of `ready`
documents. Nothing here depends on a language, a type of document or a subject.
"""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import ARRAY, Boolean, Text, bindparam, select, text
from sqlalchemy.orm import Session

from app.modules.rag_infra import config
from app.modules.rag_infra.enums import DocumentStatus
from app.modules.rag_infra.lexical import build_lexical_query
from app.modules.rag_infra.models import Document, DocumentChunk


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
    limit: int | None = None,
) -> list[SemanticHit]:
    """The chunks of the group closest in meaning to the question, best first (one statement).

    `embedded_question` is the vector of the original question. Nothing derived from the question
    (terms, pairs) takes part in this ranking.
    """
    limit = config.candidates_per_list() if limit is None else limit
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
# Eligible terms. Words and compound identifiers are always used. A pair of neighbouring words is
# used only if it exists in the group and either holds a token with a digit ("artigo 2", when
# digits are protected) or both of its words are in at most :max_ratio of the chunks of the group.
# In a small group a pair of grammar words ("que e") is found in few chunks, so BM25 would call it
# rare and let it fill the ranking. The words of such a pair are common, and this is what the
# ratio looks at. Nothing here knows which words are grammar words: it is read from the group.
#
# `coverage` is the weight of the question's eligible terms found in the chunk divided by the
# weight of all of them. A word that no chunk of the group holds still counts in the divisor, with
# the weight of a term found in a single chunk, the highest a word of the group can have.
# If it did not count, a question such as "what is the capital of Australia" asked of a group
# that knows neither "capital" nor "Australia" would be judged by "what", "is", "the" and "of"
# alone, and a
# chunk holding some of them would reach a high coverage. A pair counts only if it exists, because
# it is extra evidence, not part of what the question asks for. The divisor is also never smaller
# than the weight of a term found in a single chunk: without that floor, a question made only of
# common words ("the", "what is") would reach a coverage of 1 in every chunk that contains them.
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
    doc_freq AS (
        SELECT t.term, count(*)::float8 AS df
        FROM document_chunk_terms t
        JOIN scope s ON s.id = t.chunk_id
        WHERE t.institution_id = :institution_id
          AND t.group_id = :group_id
          AND t.term = ANY(:terms)
        GROUP BY t.term
    ),
    pairs AS (
        SELECT p.term, p.left_word, p.right_word, p.has_digit
        FROM unnest(:pair_terms, :pair_left, :pair_right, :pair_digit)
             AS p(term, left_word, right_word, has_digit)
    ),
    eligible AS (
        SELECT q.term, COALESCE(f.df, 1) AS df
        FROM unnest(:terms) AS q(term)
        LEFT JOIN doc_freq f ON f.term = q.term
        WHERE NOT EXISTS (SELECT 1 FROM pairs p WHERE p.term = q.term)
        UNION ALL
        SELECT p.term, f.df
        FROM pairs p
        JOIN doc_freq f ON f.term = p.term
        JOIN doc_freq fl ON fl.term = p.left_word
        JOIN doc_freq fr ON fr.term = p.right_word
        CROSS JOIN stats
        WHERE (p.has_digit AND :protect_digits)
           OR (fl.df / stats.n <= :max_ratio AND fr.df / stats.n <= :max_ratio)
    ),
    idf AS (
        SELECT e.term, ln(1 + (stats.n - e.df + 0.5) / (e.df + 0.5)) AS idf
        FROM eligible e CROSS JOIN stats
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
).bindparams(
    bindparam("terms", type_=ARRAY(Text)),
    bindparam("pair_terms", type_=ARRAY(Text)),
    bindparam("pair_left", type_=ARRAY(Text)),
    bindparam("pair_right", type_=ARRAY(Text)),
    bindparam("pair_digit", type_=ARRAY(Boolean)),
)


def lexical_search(
    db: Session,
    institution_id: uuid.UUID,
    group_id: uuid.UUID,
    question: str,
    limit: int | None = None,
) -> list[LexicalHit]:
    """The chunks of the group that share the most informative terms with the question.

    The terms are the question's words, its compound identifiers and its pairs of neighbouring
    words that pass the eligibility test (see `_LEXICAL_SQL`). A question without any word gives
    an empty list and no statement is run.
    """
    query = build_lexical_query(question)
    if not query:
        return []
    pairs = query.pairs
    rows = db.execute(
        _LEXICAL_SQL,
        {
            "institution_id": institution_id,
            "group_id": group_id,
            "ready": DocumentStatus.READY.name,
            "terms": query.terms,
            "pair_terms": [pair.term for pair in pairs],
            "pair_left": [pair.left for pair in pairs],
            "pair_right": [pair.right for pair in pairs],
            "pair_digit": [pair.has_digit for pair in pairs],
            "protect_digits": config.pair_protect_digits(),
            "max_ratio": config.pair_max_df_ratio(),
            "k1": config.bm25_k1(),
            "b": config.bm25_b(),
            "limit": config.candidates_per_list() if limit is None else limit,
        },
    ).all()
    return [LexicalHit(row.chunk_id, float(row.bm25), float(row.coverage)) for row in rows]


def fuse_rankings(
    rankings: Sequence[Sequence[uuid.UUID]],
    weights: Sequence[float] | None = None,
    k: int | None = None,
) -> list[tuple[uuid.UUID, float]]:
    """Merge rankings with weighted Reciprocal Rank Fusion. Returns `(chunk_id, score)`, best first.

    A chunk at position `r` of a ranking with weight `w` earns `w / (k + r)`, and its score is the
    sum over the rankings that hold it. Only positions count, so the scores of the lists (a cosine
    and a BM25 value) never have to be compared. A ranking can only add to a score: a chunk that a
    ranking does not hold keeps what the others gave it. With equal weights this is plain RRF.
    Equal scores are ordered by id, so the result is always the same.
    """
    k = config.fusion_k() if k is None else k
    weights = [1.0] * len(rankings) if weights is None else list(weights)
    if len(weights) != len(rankings):
        raise ValueError("There must be one weight per ranking.")
    if any(weight < 0 for weight in weights):
        raise ValueError("A weight cannot be negative.")
    scores: dict[uuid.UUID, float] = defaultdict(float)
    for ranking, weight in zip(rankings, weights, strict=True):
        for position, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] += weight / (k + position)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
