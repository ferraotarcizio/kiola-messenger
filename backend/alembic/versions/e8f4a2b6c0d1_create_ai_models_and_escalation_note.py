"""create ai_models and conversations.escalation_note

Revision ID: e8f4a2b6c0d1
Revises: a1b9c3d7e5f2
Create Date: 2026-11-30 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "e8f4a2b6c0d1"
down_revision: Union[str, Sequence[str], None] = "a1b9c3d7e5f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The platform scope has institution_id NULL; coalescing it lets the unique indexes constrain it.
SCOPE = "coalesce(institution_id, '00000000-0000-0000-0000-000000000000'::uuid)"


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "ai_models",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("api_key", sa.Text(), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=True),
        sa.Column("is_preferred", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_ai_models_scope_lower_name",
        "ai_models",
        [sa.text(SCOPE), sa.text("lower(display_name)")],
        unique=True,
    )
    op.create_index(
        "uq_ai_models_scope_preferred",
        "ai_models",
        [sa.text(SCOPE)],
        unique=True,
        postgresql_where=sa.text("is_preferred"),
    )
    op.create_index(
        "ix_ai_models_scope_created",
        "ai_models",
        ["institution_id", "created_at", "id"],
    )
    op.add_column("conversations", sa.Column("escalation_note", sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("conversations", "escalation_note")
    op.drop_index("ix_ai_models_scope_created", table_name="ai_models")
    op.drop_index("uq_ai_models_scope_preferred", table_name="ai_models")
    op.drop_index("uq_ai_models_scope_lower_name", table_name="ai_models")
    op.drop_table("ai_models")
