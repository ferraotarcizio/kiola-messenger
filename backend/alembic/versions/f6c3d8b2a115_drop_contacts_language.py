"""drop contacts.language

Revision ID: f6c3d8b2a115
Revises: e5b2c7a91d34
Create Date: 2026-11-21 20:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f6c3d8b2a115"
down_revision: Union[str, Sequence[str], None] = "e5b2c7a91d34"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_column("contacts", "language")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column("contacts", sa.Column("language", sa.String(length=10), nullable=True))
