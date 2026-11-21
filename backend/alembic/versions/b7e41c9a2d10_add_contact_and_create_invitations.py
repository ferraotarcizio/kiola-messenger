"""add contact to users and create invitations

Revision ID: b7e41c9a2d10
Revises: 44ccd0fe7568
Create Date: 2026-11-21 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7e41c9a2d10'
down_revision: Union[str, Sequence[str], None] = '44ccd0fe7568'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('users', sa.Column('contact', sa.String(length=30), nullable=True))
    op.create_table('invitations',
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('code_hash', sa.String(length=64), nullable=False),
    sa.Column('valid_till', sa.DateTime(timezone=True), nullable=False),
    sa.Column('status', sa.Enum('PENDING', 'USED', 'INACTIVE', name='verificationstatus', native_enum=False, length=20), nullable=False),
    sa.Column('institution_id', sa.UUID(), nullable=False),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code_hash')
    )
    op.create_index('ix_invitations_email', 'invitations', ['email'], unique=False)
    op.create_index(
        'uq_invitations_pending_email_institution',
        'invitations',
        ['email', 'institution_id'],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        'uq_invitations_pending_email_institution',
        table_name='invitations',
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    op.drop_index('ix_invitations_email', table_name='invitations')
    op.drop_table('invitations')
    op.drop_column('users', 'contact')
