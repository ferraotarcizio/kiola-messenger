"""create rag_infra tables (documents, document_chunks)

Revision ID: c4d8a1f2e6b7
Revises: b8e5f1a3c9d2
Create Date: 2026-11-23 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import pgvector.sqlalchemy
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c4d8a1f2e6b7"
down_revision: Union[str, Sequence[str], None] = "b8e5f1a3c9d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Enums are stored by member name (upper case) as VARCHAR, like the other modules.
    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "PROCESSING",
                "READY",
                "FAILED",
                name="documentstatus",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("error", sa.String(length=255), nullable=True),
        sa.Column("chunk_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("processed_chunks", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("embedding_model", sa.String(length=255), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["groups.id", "groups.institution_id"],
            name="fk_documents_group_institution",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("group_id", "sha256", name="uq_documents_group_sha256"),
        sa.UniqueConstraint(
            "id", "institution_id", "group_id", name="uq_documents_id_institution_group"
        ),
        sa.CheckConstraint(
            "processed_chunks >= 0 AND processed_chunks <= chunk_count",
            name="ck_documents_progress",
        ),
    )
    op.create_index(
        "ix_documents_institution_created",
        "documents",
        ["institution_id", sa.text("created_at DESC"), "id"],
    )
    op.create_index("ix_documents_status_updated", "documents", ["status", "updated_at"])

    op.create_table(
        "document_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", pgvector.sqlalchemy.Vector(dim=1024), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id", "institution_id", "group_id"],
            ["documents.id", "documents.institution_id", "documents.group_id"],
            name="fk_document_chunks_document",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_id", "chunk_index", name="uq_document_chunks_document_index"
        ),
    )
    op.create_index(
        "ix_document_chunks_institution_group",
        "document_chunks",
        ["institution_id", "group_id"],
    )


def downgrade() -> None:
    """Downgrade schema. The vector extension is kept: other tables may use it later."""
    op.drop_index("ix_document_chunks_institution_group", table_name="document_chunks")
    op.drop_table("document_chunks")
    op.drop_index("ix_documents_status_updated", table_name="documents")
    op.drop_index("ix_documents_institution_created", table_name="documents")
    op.drop_table("documents")
