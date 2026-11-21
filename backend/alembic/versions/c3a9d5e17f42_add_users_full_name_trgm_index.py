"""add trigram index on users.full_name

Revision ID: c3a9d5e17f42
Revises: b7e41c9a2d10
Create Date: 2026-11-21 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c3a9d5e17f42'
down_revision: Union[str, Sequence[str], None] = 'b7e41c9a2d10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_index(
        'ix_users_full_name_trgm',
        'users',
        ['full_name'],
        unique=False,
        postgresql_using='gin',
        postgresql_ops={'full_name': 'gin_trgm_ops'},
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        'ix_users_full_name_trgm',
        table_name='users',
        postgresql_using='gin',
        postgresql_ops={'full_name': 'gin_trgm_ops'},
    )
