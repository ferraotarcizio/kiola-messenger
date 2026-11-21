"""add status to admins

Revision ID: d4f1a8b6c2e9
Revises: c3a9d5e17f42
Create Date: 2026-11-21 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4f1a8b6c2e9'
down_revision: Union[str, Sequence[str], None] = 'c3a9d5e17f42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # The enum is stored by member name, so the server default is 'ACTIVE'.
    op.add_column(
        'admins',
        sa.Column(
            'status',
            sa.Enum('ACTIVE', 'INACTIVE', name='adminstatus', native_enum=False, length=20),
            server_default='ACTIVE',
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('admins', 'status')
