"""create messaging tables

Revision ID: e5b2c7a91d34
Revises: d4f1a8b6c2e9
Create Date: 2026-11-21 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'e5b2c7a91d34'
down_revision: Union[str, Sequence[str], None] = 'd4f1a8b6c2e9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _created_at() -> sa.Column:
    return sa.Column(
        'created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False
    )


def _updated_at() -> sa.Column:
    return sa.Column(
        'updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False
    )


def upgrade() -> None:
    """Upgrade schema."""
    # Already created by c3a9d5e17f42; kept idempotent for safety.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # Enums are stored by member name (upper case) as VARCHAR, like the other modules.
    op.create_table(
        'groups',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column(
            'status',
            sa.Enum('ACTIVE', 'INACTIVE', name='groupstatus', native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        _created_at(),
        _updated_at(),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id']),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('id', 'institution_id', name='uq_groups_id_institution'),
    )
    op.create_index(
        'uq_groups_institution_lower_name',
        'groups',
        ['institution_id', sa.text('lower(name)')],
        unique=True,
    )
    op.create_index(
        'ix_groups_institution_status_name', 'groups', ['institution_id', 'status', 'name']
    )

    op.create_table(
        'contacts',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('phone', sa.String(length=16), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=True),
        sa.Column('language', sa.String(length=10), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('opted_out_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        _created_at(),
        _updated_at(),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id']),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('institution_id', 'phone', name='uq_contacts_institution_phone'),
        sa.UniqueConstraint('id', 'institution_id', name='uq_contacts_id_institution'),
    )
    op.create_index('ix_contacts_phone', 'contacts', ['phone'])
    op.create_index(
        'ix_contacts_full_name_trgm',
        'contacts',
        ['full_name'],
        postgresql_using='gin',
        postgresql_ops={'full_name': 'gin_trgm_ops'},
    )
    op.create_index(
        'ix_contacts_phone_trgm',
        'contacts',
        ['phone'],
        postgresql_using='gin',
        postgresql_ops={'phone': 'gin_trgm_ops'},
    )

    op.create_table(
        'group_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('group_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('contact_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column(
            'joined_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False
        ),
        sa.ForeignKeyConstraint(['group_id'], ['groups.id']),
        sa.ForeignKeyConstraint(['contact_id'], ['contacts.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('group_id', 'contact_id', name='uq_group_members_group_contact'),
    )
    op.create_index(
        'ix_group_members_contact_active_joined',
        'group_members',
        ['contact_id', 'is_active', 'joined_at'],
    )

    op.create_table(
        'broadcasts',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('group_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('sent_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('recipient_count', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('sent_count', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('delivered_count', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('failed_count', sa.Integer(), server_default=sa.text('0'), nullable=False),
        _created_at(),
        _updated_at(),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id']),
        sa.ForeignKeyConstraint(['sent_by'], ['users.id']),
        sa.ForeignKeyConstraint(
            ['group_id', 'institution_id'],
            ['groups.id', 'groups.institution_id'],
            name='fk_broadcasts_group_institution',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_broadcasts_institution_created',
        'broadcasts',
        ['institution_id', sa.text('created_at DESC')],
    )
    op.create_index('ix_broadcasts_group_id', 'broadcasts', ['group_id'])

    op.create_table(
        'conversations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('contact_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('group_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            'status',
            sa.Enum('SOLVED', 'UNSOLVED', name='conversationstatus', native_enum=False, length=20),
            server_default='SOLVED',
            nullable=False,
        ),
        sa.Column('assigned_user_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            'last_message_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        _created_at(),
        _updated_at(),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id']),
        sa.ForeignKeyConstraint(['assigned_user_id'], ['users.id']),
        sa.ForeignKeyConstraint(
            ['contact_id', 'institution_id'],
            ['contacts.id', 'contacts.institution_id'],
            name='fk_conversations_contact_institution',
        ),
        sa.ForeignKeyConstraint(
            ['group_id', 'institution_id'],
            ['groups.id', 'groups.institution_id'],
            name='fk_conversations_group_institution',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('contact_id', 'group_id', name='uq_conversations_contact_group'),
    )
    op.create_index(
        'ix_conversations_institution_status_last',
        'conversations',
        ['institution_id', 'status', 'last_message_at'],
    )
    op.create_index('ix_conversations_group_id', 'conversations', ['group_id'])

    op.create_table(
        'messages',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('conversation_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            'direction',
            sa.Enum('INBOUND', 'OUTBOUND', name='messagedirection', native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column(
            'sender_type',
            sa.Enum('CONTACT', 'PERSON', 'AI', name='sendertype', native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column('sender_user_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('broadcast_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('provider_message_id', sa.String(length=100), nullable=True),
        sa.Column(
            'delivery_status',
            sa.Enum(
                'PENDING',
                'SENT',
                'DELIVERED',
                'FAILED',
                name='deliverystatus',
                native_enum=False,
                length=20,
            ),
            nullable=True,
        ),
        sa.Column('error', sa.String(length=255), nullable=True),
        _created_at(),
        sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id']),
        sa.ForeignKeyConstraint(['sender_user_id'], ['users.id']),
        sa.ForeignKeyConstraint(['broadcast_id'], ['broadcasts.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint(
            "(sender_type = 'PERSON') = (sender_user_id IS NOT NULL)",
            name='ck_messages_sender_user',
        ),
        sa.CheckConstraint(
            "(direction = 'INBOUND') = (sender_type = 'CONTACT')",
            name='ck_messages_inbound_sender',
        ),
    )
    op.create_index(
        'ix_messages_conversation_created', 'messages', ['conversation_id', 'created_at']
    )
    op.create_index('ix_messages_provider_message_id', 'messages', ['provider_message_id'])
    op.create_index('ix_messages_broadcast_id', 'messages', ['broadcast_id'])


def downgrade() -> None:
    """Downgrade schema. pg_trgm is kept: users.full_name depends on it."""
    op.drop_index('ix_messages_broadcast_id', table_name='messages')
    op.drop_index('ix_messages_provider_message_id', table_name='messages')
    op.drop_index('ix_messages_conversation_created', table_name='messages')
    op.drop_table('messages')

    op.drop_index('ix_conversations_group_id', table_name='conversations')
    op.drop_index('ix_conversations_institution_status_last', table_name='conversations')
    op.drop_table('conversations')

    op.drop_index('ix_broadcasts_group_id', table_name='broadcasts')
    op.drop_index('ix_broadcasts_institution_created', table_name='broadcasts')
    op.drop_table('broadcasts')

    op.drop_index('ix_group_members_contact_active_joined', table_name='group_members')
    op.drop_table('group_members')

    op.drop_index('ix_contacts_phone_trgm', table_name='contacts')
    op.drop_index('ix_contacts_full_name_trgm', table_name='contacts')
    op.drop_index('ix_contacts_phone', table_name='contacts')
    op.drop_table('contacts')

    op.drop_index('ix_groups_institution_status_name', table_name='groups')
    op.drop_index('uq_groups_institution_lower_name', table_name='groups')
    op.drop_table('groups')
