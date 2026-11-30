"""SQLAlchemy models for the rag_infra module."""

import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.rag_infra.enums import ChunkRole, DocumentStatus

# Fixed by the migration. Qwen3-Embedding-0.6B produces 1024 dimensions.
VECTOR_DIMENSIONS = 1024


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One PDF added to one group of one institution."""

    __tablename__ = "documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["groups.id", "groups.institution_id"],
            name="fk_documents_group_institution",
        ),
        # The same file cannot be added twice to a group.
        UniqueConstraint("group_id", "sha256", name="uq_documents_group_sha256"),
        # Target of the composite FK of document_chunks.
        UniqueConstraint(
            "id", "institution_id", "group_id", name="uq_documents_id_institution_group"
        ),
        Index("ix_documents_institution_created", "institution_id", text("created_at DESC"), "id"),
        # Used by the watchdog that fails documents stuck in `processing`.
        Index("ix_documents_status_updated", "status", "updated_at"),
        CheckConstraint(
            "processed_chunks >= 0 AND processed_chunks <= chunk_count",
            name="ck_documents_progress",
        ),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    group_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(DocumentStatus, native_enum=False, length=20),
        default=DocumentStatus.PENDING,
        nullable=False,
    )
    error: Mapped[str | None] = mapped_column(String(255), nullable=True)
    chunk_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    processed_chunks: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    embedding_model: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    # What the extractor found: the pages, the repeated page elements, the extractor used.
    meta: Mapped[dict] = mapped_column(
        "metadata", JSONB, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )


class DocumentChunk(UUIDPrimaryKeyMixin, Base):
    """A passage of a document with its embedding.

    `institution_id` and `group_id` repeat the document's values so that a search filters on this
    table alone. The composite FK keeps the copies equal to the document's values.
    """

    __tablename__ = "document_chunks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "institution_id", "group_id"],
            ["documents.id", "documents.institution_id", "documents.group_id"],
            ondelete="CASCADE",
            name="fk_document_chunks_document",
        ),
        UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_document_index"),
        # Target of the composite FK of document_chunk_terms.
        UniqueConstraint("id", "institution_id", "group_id", name="uq_document_chunks_id_scope"),
        Index("ix_document_chunks_institution_group", "institution_id", "group_id"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    group_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Number of words of `content`: the length that BM25 compares with the group's average.
    token_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    embedding: Mapped[list[float]] = mapped_column(Vector(VECTOR_DIMENSIONS), nullable=False)
    # The headings above the chunk (`A > B`), its first and last page, and what it is.
    section_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    role: Mapped[ChunkRole] = mapped_column(
        Enum(ChunkRole, native_enum=False, length=20),
        default=ChunkRole.MAIN,
        server_default=ChunkRole.MAIN.name,
        nullable=False,
    )


class DocumentChunkTerm(Base):
    """The inverted index: how many times a term (a word or a pair of words) is in a chunk.

    `institution_id` and `group_id` repeat the chunk's values, so a lexical search reads the
    index of one group alone. The composite FK keeps the copies equal to the chunk's values.
    """

    __tablename__ = "document_chunk_terms"
    __table_args__ = (
        ForeignKeyConstraint(
            ["chunk_id", "institution_id", "group_id"],
            ["document_chunks.id", "document_chunks.institution_id", "document_chunks.group_id"],
            ondelete="CASCADE",
            name="fk_document_chunk_terms_chunk",
        ),
        Index("ix_document_chunk_terms_scope_term", "institution_id", "group_id", "term"),
    )

    chunk_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    # A word is at most 40 characters, a pair of words at most 81.
    term: Mapped[str] = mapped_column(String(100), primary_key=True)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    group_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    tf: Mapped[int] = mapped_column(Integer, nullable=False)
