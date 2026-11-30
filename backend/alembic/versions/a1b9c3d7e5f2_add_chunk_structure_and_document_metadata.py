"""add the structure of a chunk (section path, pages, role) and the metadata of a document

Revision ID: a1b9c3d7e5f2
Revises: d7a3c9e5b214
Create Date: 2026-11-26 09:00:00.000000

Documents added before this revision have no section path, no pages and the role `main`, and their
chunks were cut without structure. They must be deleted and added again.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "a1b9c3d7e5f2"
down_revision: Union[str, Sequence[str], None] = "d7a3c9e5b214"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("document_chunks", sa.Column("section_path", sa.Text(), nullable=True))
    op.add_column("document_chunks", sa.Column("page_start", sa.Integer(), nullable=True))
    op.add_column("document_chunks", sa.Column("page_end", sa.Integer(), nullable=True))
    op.add_column(
        "document_chunks",
        sa.Column("role", sa.String(length=20), server_default="MAIN", nullable=False),
    )
    op.add_column(
        "documents",
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("documents", "metadata")
    op.drop_column("document_chunks", "role")
    op.drop_column("document_chunks", "page_end")
    op.drop_column("document_chunks", "page_start")
    op.drop_column("document_chunks", "section_path")
