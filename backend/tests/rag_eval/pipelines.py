"""The retrieval pipelines that the benchmark compares.

A pipeline has two halves that must stay consistent: `prepare` turns a PDF into chunks with their
terms (what ingestion stores), and `candidates` plus `admit` search them. The benchmark loads the
chunks into a scratch group, so every pipeline is measured through the same database and the same
embedding model.

`baseline` is the frozen engine of `tests/rag_eval/baseline/`. The proposed pipeline is added
here when the product code is revised (tasks 9 to 13).
"""

import uuid
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Protocol

from sqlalchemy.orm import Session

from tests.rag_eval.baseline import retrieval
from tests.rag_eval.baseline.chunking import extract_text, split_chunks
from tests.rag_eval.baseline.lexical import terms_of, tokenize


@dataclass(frozen=True)
class PreparedChunk:
    content: str  # stored and returned
    embed_text: str  # embedded (the same as `content` unless a context prefix is used)
    token_count: int
    terms: Counter[str]
    extra: dict[str, Any] = field(default_factory=dict)  # columns beyond those of the baseline


@dataclass(frozen=True)
class Admission:
    """The admission thresholds. `None` switches a condition off."""

    min_similarity: float | None = retrieval.DEFAULT_MIN_SIMILARITY
    min_coverage: float | None = retrieval.DEFAULT_MIN_LEXICAL_COVERAGE


class Pipeline(Protocol):
    name: str

    def prepare(self, data: bytes) -> list[PreparedChunk]: ...

    def candidates(
        self,
        db: Session,
        institution_id: uuid.UUID,
        group_id: uuid.UUID,
        question: str,
        vector: list[float],
    ) -> list[dict[str, Any]]: ...

    def admit(
        self, found: list[dict[str, Any]], max_responses: int, admission: Admission
    ) -> list[dict[str, Any]]: ...


class BaselinePipeline:
    """Plain `pypdf` text, every word pair a term, equal-weight RRF, cosine or coverage gate."""

    name = "baseline"

    def prepare(self, data: bytes) -> list[PreparedChunk]:
        prepared = []
        for content in split_chunks(extract_text(data)):
            tokens = tokenize(content)
            prepared.append(PreparedChunk(content, content, len(tokens), terms_of(tokens)))
        return prepared

    def candidates(
        self,
        db: Session,
        institution_id: uuid.UUID,
        group_id: uuid.UUID,
        question: str,
        vector: list[float],
    ) -> list[dict[str, Any]]:
        return retrieval.candidates(db, institution_id, group_id, question, vector)

    def admit(
        self, found: list[dict[str, Any]], max_responses: int, admission: Admission
    ) -> list[dict[str, Any]]:
        # An unset threshold cannot admit anything (2.0 is above any cosine and any coverage).
        # With both unset there is no gate at all, so every candidate is admitted.
        if admission.min_similarity is None and admission.min_coverage is None:
            return retrieval.admit(found, max_responses, -1.0, 2.0)
        similarity = 2.0 if admission.min_similarity is None else admission.min_similarity
        coverage = 2.0 if admission.min_coverage is None else admission.min_coverage
        return retrieval.admit(found, max_responses, similarity, coverage)


class ProposedPipeline:
    """The product code as it is now. Its settings are read from the environment at search time,
    so a sweep changes them between searches without loading the corpus again."""

    name = "proposed"

    def prepare(self, data: bytes) -> list[PreparedChunk]:
        from app.modules.rag_infra import lexical
        from app.modules.rag_infra.chunking import chunk_blocks
        from app.modules.rag_infra.enums import ChunkRole
        from app.modules.rag_infra.extraction import extract_document

        prepared = []
        for chunk in chunk_blocks(extract_document(data).blocks):
            indexed = chunk.content
            prepared.append(
                PreparedChunk(
                    chunk.content,
                    indexed,
                    len(lexical.tokenize(indexed)),
                    lexical.terms_of(indexed),
                    {
                        "section_path": chunk.section_path or None,
                        "page_start": chunk.page_start,
                        "page_end": chunk.page_end,
                        "role": ChunkRole[chunk.role.upper()],
                    },
                )
            )
        return prepared

    def candidates(
        self,
        db: Session,
        institution_id: uuid.UUID,
        group_id: uuid.UUID,
        question: str,
        vector: list[float],
    ) -> list[dict[str, Any]]:
        from app.modules.rag_infra import service

        return service.find_candidates(db, institution_id, group_id, question, vector)

    def admit(
        self, found: list[dict[str, Any]], max_responses: int, admission: Admission
    ) -> list[dict[str, Any]]:
        from app.modules.rag_infra import service

        if admission == Admission():
            # The default admission means "the thresholds of the product": RAG_MIN_* settings.
            return service.admit_candidates(found, max_responses)
        return service.apply_admission(
            found, max_responses, admission.min_similarity, admission.min_coverage
        )


PIPELINES: dict[str, type[Pipeline]] = {
    "baseline": BaselinePipeline,
    "proposed": ProposedPipeline,
}
