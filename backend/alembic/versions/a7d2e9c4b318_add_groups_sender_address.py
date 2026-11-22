"""add groups.sender_address

Revision ID: a7d2e9c4b318
Revises: f6c3d8b2a115
Create Date: 2026-11-22 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a7d2e9c4b318"
down_revision: Union[str, Sequence[str], None] = "f6c3d8b2a115"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("groups", sa.Column("sender_address", sa.String(length=16), nullable=True))
    # Unique per group. PostgreSQL allows many NULL values under a unique constraint.
    op.create_unique_constraint("uq_groups_sender_address", "groups", ["sender_address"])
    op.create_check_constraint(
        "ck_groups_sender_address_e164",
        "groups",
        r"sender_address ~ '^\+[1-9][0-9]{7,14}$'",
    )
    # Allocates sender addresses atomically (+9991 followed by 7 digits).
    op.execute("CREATE SEQUENCE group_sender_address_seq START 1 MAXVALUE 9999999 NO CYCLE")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP SEQUENCE group_sender_address_seq")
    op.drop_constraint("ck_groups_sender_address_e164", "groups", type_="check")
    op.drop_constraint("uq_groups_sender_address", "groups", type_="unique")
    op.drop_column("groups", "sender_address")
