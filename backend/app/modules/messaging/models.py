"""SQLAlchemy models for the messaging module."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.messaging.enums import (
    ConversationStatus,
    DeliveryStatus,
    GroupStatus,
    MessageDirection,
    SenderType,
)

if TYPE_CHECKING:
    from app.modules.users.models import User


class Group(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A named set of contacts owned by one institution."""

    __tablename__ = "groups"
    __table_args__ = (
        # Target of the composite FKs of conversations and broadcasts.
        UniqueConstraint("id", "institution_id", name="uq_groups_id_institution"),
        # Case-insensitive unique name per institution.
        Index(
            "uq_groups_institution_lower_name",
            "institution_id",
            text("lower(name)"),
            unique=True,
        ),
        Index("ix_groups_institution_status_name", "institution_id", "status", "name"),
        # A sender address names exactly one group. NULLs may repeat.
        UniqueConstraint("sender_address", name="uq_groups_sender_address"),
        CheckConstraint(
            "sender_address ~ '^\\+[1-9][0-9]{7,14}$'",
            name="ck_groups_sender_address_e164",
        ),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[GroupStatus] = mapped_column(
        Enum(GroupStatus, native_enum=False, length=20),
        default=GroupStatus.ACTIVE,
        nullable=False,
    )
    # E.164 number used as the sender of outbound SMS and as the recipient of replies.
    sender_address: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    members: Mapped[list["GroupMember"]] = relationship(back_populates="group")


class Contact(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A citizen identified by an E.164 phone number. Unique per institution."""

    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("institution_id", "phone", name="uq_contacts_institution_phone"),
        # Target of the composite FK of conversations.
        UniqueConstraint("id", "institution_id", name="uq_contacts_id_institution"),
        # Inbound SMS resolution only knows the phone number.
        Index("ix_contacts_phone", "phone"),
        # Trigram GIN indexes: speed up ILIKE '%term%' searches.
        Index(
            "ix_contacts_full_name_trgm",
            "full_name",
            postgresql_using="gin",
            postgresql_ops={"full_name": "gin_trgm_ops"},
        ),
        Index(
            "ix_contacts_phone_trgm",
            "phone",
            postgresql_using="gin",
            postgresql_ops={"phone": "gin_trgm_ops"},
        ),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    phone: Mapped[str] = mapped_column(String(16), nullable=False)  # E.164
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    # Set by a STOP request. Applies to the whole institution.
    opted_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    memberships: Mapped[list["GroupMember"]] = relationship(back_populates="contact")


class GroupMember(UUIDPrimaryKeyMixin, Base):
    """Association between a Group and a Contact."""

    __tablename__ = "group_members"
    __table_args__ = (
        UniqueConstraint("group_id", "contact_id", name="uq_group_members_group_contact"),
        Index("ix_group_members_contact_active_joined", "contact_id", "is_active", "joined_at"),
    )

    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("groups.id"), nullable=False
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("contacts.id"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    group: Mapped["Group"] = relationship(back_populates="members")
    contact: Mapped["Contact"] = relationship(back_populates="memberships")


class Broadcast(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One send of a message body to a Group."""

    __tablename__ = "broadcasts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["groups.id", "groups.institution_id"],
            name="fk_broadcasts_group_institution",
        ),
        Index("ix_broadcasts_institution_created", "institution_id", text("created_at DESC")),
        Index("ix_broadcasts_group_id", "group_id"),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    group_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sent_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    recipient_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    sent_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    delivered_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    failed_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )

    # Read-only: the composite FK also contains institution_id, so rows are written by id.
    group: Mapped["Group"] = relationship(
        primaryjoin="Broadcast.group_id == Group.id",
        foreign_keys="[Broadcast.group_id]",
        viewonly=True,
    )
    sender: Mapped["User"] = relationship(foreign_keys="[Broadcast.sent_by]")


class Conversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The thread between one Contact and one Group."""

    __tablename__ = "conversations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["contact_id", "institution_id"],
            ["contacts.id", "contacts.institution_id"],
            name="fk_conversations_contact_institution",
        ),
        ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["groups.id", "groups.institution_id"],
            name="fk_conversations_group_institution",
        ),
        UniqueConstraint("contact_id", "group_id", name="uq_conversations_contact_group"),
        Index(
            "ix_conversations_institution_status_last",
            "institution_id",
            "status",
            "last_message_at",
        ),
        Index("ix_conversations_group_id", "group_id"),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    group_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[ConversationStatus] = mapped_column(
        Enum(ConversationStatus, native_enum=False, length=20),
        default=ConversationStatus.SOLVED,
        nullable=False,
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Why the AI escalated this conversation to a person. Cleared when it becomes SOLVED.
    escalation_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Read-only: both composite FKs contain institution_id, so rows are written by id.
    contact: Mapped["Contact"] = relationship(
        primaryjoin="Conversation.contact_id == Contact.id",
        foreign_keys="[Conversation.contact_id]",
        viewonly=True,
    )
    group: Mapped["Group"] = relationship(
        primaryjoin="Conversation.group_id == Group.id",
        foreign_keys="[Conversation.group_id]",
        viewonly=True,
    )
    assigned_user: Mapped["User | None"] = relationship(
        foreign_keys="[Conversation.assigned_user_id]"
    )
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        order_by=lambda: [Message.created_at, Message.id],
    )


class Message(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """One inbound or outbound SMS inside a Conversation."""

    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_conversation_created", "conversation_id", "created_at"),
        Index("ix_messages_provider_message_id", "provider_message_id"),
        Index("ix_messages_broadcast_id", "broadcast_id"),
        # sender_user_id is present exactly when a person (operator/admin) sent the message.
        CheckConstraint(
            "(sender_type = 'PERSON') = (sender_user_id IS NOT NULL)",
            name="ck_messages_sender_user",
        ),
        # Inbound messages come from the contact, and a contact never sends outbound ones.
        CheckConstraint(
            "(direction = 'INBOUND') = (sender_type = 'CONTACT')",
            name="ck_messages_inbound_sender",
        ),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=False
    )
    direction: Mapped[MessageDirection] = mapped_column(
        Enum(MessageDirection, native_enum=False, length=20), nullable=False
    )
    sender_type: Mapped[SenderType] = mapped_column(
        Enum(SenderType, native_enum=False, length=20), nullable=False
    )
    sender_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    broadcast_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("broadcasts.id"), nullable=True
    )
    # Provider message id and delivery tracking.
    provider_message_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    delivery_status: Mapped[DeliveryStatus | None] = mapped_column(
        Enum(DeliveryStatus, native_enum=False, length=20), nullable=True
    )
    error: Mapped[str | None] = mapped_column(String(255), nullable=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")
    sender_user: Mapped["User | None"] = relationship(foreign_keys="[Message.sender_user_id]")
    broadcast: Mapped["Broadcast | None"] = relationship()
