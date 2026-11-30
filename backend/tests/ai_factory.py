"""Builders for the ai_infra tests: contacts, conversations, messages and models."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.modules.ai_infra.schemas import AIModelCreateRequest
from app.modules.ai_infra.service import create_model
from app.modules.messaging.enums import (
    ConversationStatus,
    DeliveryStatus,
    MessageDirection,
    SenderType,
)
from app.modules.messaging.models import (
    Broadcast,
    Contact,
    Conversation,
    GroupMember,
    Message,
)
from tests.rag_factory import make_tenant

__all__ = [
    "add_message",
    "make_broadcast",
    "make_conversation",
    "make_model",
    "make_tenant",
    "new_encryption_key",
    "setup_chat",
]

PHONE = "+258841234567"
SENDER_ADDRESS = "+258840000001"


def new_encryption_key() -> str:
    return Fernet.generate_key().decode()


def make_contact(db: Session, tenant: SimpleNamespace, phone: str = PHONE) -> Contact:
    contact = Contact(
        institution_id=tenant.institution.id,
        phone=phone,
        full_name="Citizen",
        created_by=tenant.user.id,
    )
    db.add(contact)
    db.commit()
    return contact


def make_conversation(
    db: Session,
    tenant: SimpleNamespace,
    contact: Contact,
    status: ConversationStatus = ConversationStatus.SOLVED,
) -> Conversation:
    """A member of the first group with its conversation."""
    db.add(GroupMember(group_id=tenant.group.id, contact_id=contact.id))
    conversation = Conversation(
        institution_id=tenant.institution.id,
        contact_id=contact.id,
        group_id=tenant.group.id,
        status=status,
    )
    db.add(conversation)
    db.commit()
    return conversation


def make_broadcast(db: Session, tenant: SimpleNamespace, body: str) -> Broadcast:
    broadcast = Broadcast(
        institution_id=tenant.institution.id,
        group_id=tenant.group.id,
        body=body,
        sent_by=tenant.user.id,
        recipient_count=1,
    )
    db.add(broadcast)
    db.commit()
    return broadcast


_clock = datetime(2026, 1, 1, tzinfo=UTC)


def add_message(
    db: Session,
    conversation: Conversation,
    direction: MessageDirection,
    body: str,
    *,
    minutes: int = 0,
    created_at: datetime | None = None,
    broadcast: Broadcast | None = None,
    sender_type: SenderType | None = None,
    sender_user_id: uuid.UUID | None = None,
) -> Message:
    """Add a message. `minutes` offsets a fixed clock so the order is explicit and stable."""
    inbound = direction == MessageDirection.INBOUND
    message = Message(
        conversation_id=conversation.id,
        direction=direction,
        sender_type=sender_type or (SenderType.CONTACT if inbound else SenderType.AI),
        sender_user_id=sender_user_id,
        body=body,
        broadcast_id=broadcast.id if broadcast else None,
        provider_message_id=uuid.uuid4().hex if inbound else None,
        delivery_status=None if inbound else DeliveryStatus.DELIVERED,
        created_at=created_at or _clock + timedelta(minutes=minutes),
    )
    db.add(message)
    db.commit()
    return message


def setup_chat(
    db: Session, group_names: tuple[str, ...] = ("Malaria Campaign",)
) -> SimpleNamespace:
    """A tenant with a contact in a conversation of the first group (SOLVED)."""
    tenant = make_tenant(db, group_names)
    contact = make_contact(db, tenant)
    conversation = make_conversation(db, tenant, contact)
    return SimpleNamespace(
        tenant=tenant,
        institution_id=tenant.institution.id,
        group=tenant.group,
        contact=contact,
        conversation=conversation,
        phone=contact.phone,
    )


def make_model(
    db: Session,
    scope: uuid.UUID | None,
    user_id: uuid.UUID,
    name: str = "Model A",
    *,
    api_key: str = "sk-test-key",
    base_url: str | None = None,
    model_name: str = "gpt-test",
):
    return create_model(
        db,
        scope,
        user_id,
        AIModelCreateRequest(
            display_name=name, model_name=model_name, api_key=api_key, base_url=base_url
        ),
    )
