"""add document_chunk_terms (inverted index for the lexical search) and chunk token_count

Revision ID: d7a3c9e5b214
Revises: c4d8a1f2e6b7
Create Date: 2026-11-25 10:00:00.000000

Documents added before this revision have no terms, so the lexical search cannot find them.
They must be deleted and added again (the chunk cutting changed too).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "d7a3c9e5b214"
down_revision: Union[str, Sequence[str], None] = "c4d8a1f2e6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "document_chunks",
        sa.Column("token_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_unique_constraint(
        "uq_document_chunks_id_scope", "document_chunks", ["id", "institution_id", "group_id"]
    )

    op.create_table(
        "document_chunk_terms",
        sa.Column("chunk_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("term", sa.String(length=100), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tf", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chunk_id", "institution_id", "group_id"],
            ["document_chunks.id", "document_chunks.institution_id", "document_chunks.group_id"],
            name="fk_document_chunk_terms_chunk",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("chunk_id", "term"),
    )
    op.create_index(
        "ix_document_chunk_terms_scope_term",
        "document_chunk_terms",
        ["institution_id", "group_id", "term"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_document_chunk_terms_scope_term", table_name="document_chunk_terms")
    op.drop_table("document_chunk_terms")
    op.drop_constraint("uq_document_chunks_id_scope", "document_chunks", type_="unique")
    op.drop_column("document_chunks", "token_count")
