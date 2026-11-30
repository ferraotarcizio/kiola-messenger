"""Business logic for the messaging module.

Every function receives the caller's `institution_id` (taken from the JWT, never from the
request) and filters by it. Write functions commit on success and roll back before raising.
Lists use a fixed number of queries (joins / eager loading / batch inserts), never one per row.
"""

import logging
import re
import string
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import and_, exists, func, insert, literal, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, contains_eager, joinedload

from app.core.crypto import CryptoConfigurationError, CryptoDecryptionError
from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.integrations.multi_providers.base import (
    OutboundMessage,
    ProviderError,
    sanitise_error,
)
from app.integrations.multi_providers.http import make_client
from app.modules.institutions.enums import MembershipStatus
from app.modules.institutions.models import Institution, InstitutionMembership
from app.modules.messaging.enums import (
    ConversationStatus,
    DeliveryStatus,
    GroupStatus,
    MessageDirection,
    SenderType,
)
from app.modules.messaging.models import (
    Broadcast,
    Contact,
    Conversation,
    Group,
    GroupMember,
    Message,
)
from app.modules.providers.models import Provider
from app.modules.providers.runtime import (
    ProviderCredentialsUnavailableError,
    ProviderRuntime,
    ResolvedProvider,
)
from app.modules.providers.urls import webhook_urls
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

SEND_PENDING_SMS_TASK = "send_pending_sms_task"  # registered in app/workers/sms_tasks.py

PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")  # E.164
MAX_BODY_LENGTH = 1600  # about ten SMS segments
MAX_PROVIDER_MESSAGE_ID_LENGTH = 100  # size of messages.provider_message_id
PREVIEW_LENGTH = 120
MAX_BULK_ROWS = 200
SMS_SEND_CHUNK_SIZE = 10  # outbound messages handed to the provider per transaction
STOP_KEYWORDS = frozenset({"stop", "stopall", "unsubscribe"})
_GENERIC_PROVIDER_ERROR = "Provider error."  # stored when a provider error has no text

# Allowed delivery transitions. Any other report is ignored (idempotent).
_DELIVERY_TRANSITIONS: dict[DeliveryStatus, frozenset[DeliveryStatus]] = {
    DeliveryStatus.PENDING: frozenset(
        {DeliveryStatus.SENT, DeliveryStatus.DELIVERED, DeliveryStatus.FAILED}
    ),
    DeliveryStatus.SENT: frozenset({DeliveryStatus.DELIVERED, DeliveryStatus.FAILED}),
}
# Contribution of a message status to (sent_count, delivered_count, failed_count).
# `sent_count` includes delivered messages.
_COUNTER_CONTRIBUTION: dict[DeliveryStatus, tuple[int, int, int]] = {
    DeliveryStatus.PENDING: (0, 0, 0),
    DeliveryStatus.SENT: (1, 0, 0),
    DeliveryStatus.DELIVERED: (1, 1, 0),
    DeliveryStatus.FAILED: (0, 0, 1),
}


# --------------------------------------------------------------------------- errors


class MessagingError(Exception):
    """Base class of expected business errors. `message` is returned in the envelope."""

    message = "Messaging error."

    def __init__(self, message: str | None = None) -> None:
        if message is not None:
            self.message = message
        super().__init__(self.message)


class GroupNotFoundError(MessagingError):
    message = "Group not found!"


class ContactNotFoundError(MessagingError):
    message = "Contact not found!"


class ConversationNotFoundError(MessagingError):
    message = "Conversation not found!"


class BroadcastNotFoundError(MessagingError):
    message = "Broadcast not found!"


class MessageNotFoundError(MessagingError):
    message = "Message not found!"


class DuplicateGroupNameError(MessagingError):
    message = "A group with this name already exists."


class DuplicateContactError(MessagingError):
    message = "A contact with this phone number already exists."


class InvalidInputError(MessagingError):
    message = "Invalid input."


class InvalidGroupStatusError(MessagingError):
    message = "Group cannot change to this status from its current status."


class GroupInactiveError(MessagingError):
    message = "Group is inactive."


class NoEligibleRecipientsError(MessagingError):
    message = "The group has no eligible recipients."


class ContactNotMessageableError(MessagingError):
    message = "Contact is inactive or has opted out."


class AssigneeNotMemberError(MessagingError):
    message = "User is not a member of this institution."


class NoConversationForPhoneError(MessagingError):
    message = "No conversation found for this message."


class InvalidDeviceError(MessagingError):
    message = "Unknown device."


class UnknownSenderAddressError(MessagingError):
    # Also used for an address of another institution, so its existence is not revealed.
    message = "Unknown sender address."


class ReplyNotRecordedError(MessagingError):
    message = "The reply was not recorded."


class TestKitError(MessagingError):
    message = "The Test Kit could not be prepared. Try again."
    __test__ = False  # not a pytest test class, despite the "Test" prefix


# --------------------------------------------------------------------------- helpers


def format_sender_address(n: int) -> str:
    """Format a sequence number as a sender address in the fictitious +9991 range."""
    return f"+9991{n:07d}"


def validate_sender_address(value: str) -> str:
    """Return the sender address if it is valid E.164, otherwise raise InvalidInputError."""
    if not isinstance(value, str) or not PHONE_PATTERN.match(value):
        raise InvalidInputError("Sender address must be in E.164 format.")
    return value


@contextmanager
def _write(db: Session) -> Iterator[None]:
    """Commit on success, roll back before re-raising on any failure."""
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def _dispatch_send(
    *,
    broadcast_id: uuid.UUID | None = None,
    message_id: uuid.UUID | None = None,
    message_ids: list[uuid.UUID] | None = None,
) -> None:
    """Queue the Celery task that sends pending messages. Call it only after the commit.

    The task is sent by name, so this module never imports `app.workers.sms_tasks` (no import
    cycle). `retry=False` makes an unreachable broker fail fast. Any failure is logged and
    swallowed: the messages stay PENDING and the request still succeeds.
    `message_ids` sends several messages in one task, in the order of their creation.
    """
    kwargs = {
        "broadcast_id": str(broadcast_id) if broadcast_id is not None else None,
        "message_id": str(message_id) if message_id is not None else None,
        "message_ids": [str(item) for item in message_ids] if message_ids else None,
    }
    try:
        celery_app.send_task(SEND_PENDING_SMS_TASK, kwargs=kwargs, retry=False)
    except Exception:
        logger.exception("Could not dispatch %s; messages stay PENDING.", SEND_PENDING_SMS_TASK)


def _parse_uuid(value: Any, error: type[MessagingError]) -> uuid.UUID:
    """Parse a UUID; a malformed value raises the same 'not found' error as an unknown id."""
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise error() from None


def _clean_text(value: str | None, field: str, max_length: int) -> str:
    """Trim a required text value and validate it is not blank or too long."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise InvalidInputError(f"{field} must not be blank.")
    if len(cleaned) > max_length:
        raise InvalidInputError(f"{field} must not exceed {max_length} characters.")
    return cleaned


def _clean_optional(value: str | None, field: str, max_length: int) -> str | None:
    """Trim an optional text value; blank becomes None."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise InvalidInputError(f"{field} must not exceed {max_length} characters.")
    return cleaned


def _clean_body(body: str | None) -> str:
    return _clean_text(body, "Message body", MAX_BODY_LENGTH)


def _now() -> datetime:
    return datetime.now(UTC)


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _get_group(
    db: Session, institution_id: uuid.UUID, group_id: Any, *, lock: str | None = None
) -> Group:
    """Load a group of the institution. `lock` is None, 'update' or 'share'."""
    gid = _parse_uuid(group_id, GroupNotFoundError)
    stmt = select(Group).where(Group.id == gid, Group.institution_id == institution_id)
    if lock == "update":
        stmt = stmt.with_for_update()
    elif lock == "share":
        stmt = stmt.with_for_update(read=True)
    group = db.scalars(stmt).first()
    if group is None:
        raise GroupNotFoundError()
    return group


def _get_contact(
    db: Session, institution_id: uuid.UUID, contact_id: Any, *, lock: bool = False
) -> Contact:
    cid = _parse_uuid(contact_id, ContactNotFoundError)
    stmt = select(Contact).where(Contact.id == cid, Contact.institution_id == institution_id)
    if lock:
        stmt = stmt.with_for_update()
    contact = db.scalars(stmt).first()
    if contact is None:
        raise ContactNotFoundError()
    return contact


def _get_conversation_row(
    db: Session, institution_id: uuid.UUID, conversation_id: Any, *, lock: bool = False
) -> Conversation:
    cid = _parse_uuid(conversation_id, ConversationNotFoundError)
    stmt = select(Conversation).where(
        Conversation.id == cid, Conversation.institution_id == institution_id
    )
    if lock:
        stmt = stmt.with_for_update()
    conversation = db.scalars(stmt).first()
    if conversation is None:
        raise ConversationNotFoundError()
    return conversation


def _messages_stmt() -> Any:
    """Base SELECT for messages with sender user, conversation and contact loaded."""
    return (
        select(Message)
        .join(Message.conversation)
        .join(Conversation.contact)
        .options(
            contains_eager(Message.conversation).contains_eager(Conversation.contact),
            joinedload(Message.sender_user),
        )
    )


# --------------------------------------------------------------------------- groups


def create_group(
    db: Session,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    name: str,
    description: str | None,
) -> Group:
    """Create an active group. Names are unique per institution, ignoring case."""
    name = _clean_text(name, "Group name", 255)
    description = _clean_optional(description, "Description", 5000)

    with _write(db):
        duplicate = db.scalar(
            select(Group.id)
            .where(
                Group.institution_id == institution_id,
                func.lower(Group.name) == func.lower(name),
            )
            .limit(1)
        )
        if duplicate is not None:
            raise DuplicateGroupNameError()

        group = Group(
            institution_id=institution_id,
            name=name,
            description=description,
            status=GroupStatus.ACTIVE,
            created_by=user_id,
        )
        db.add(group)
        try:
            db.flush()
        except IntegrityError:
            raise DuplicateGroupNameError() from None
    return group


def get_group(db: Session, institution_id: uuid.UUID, group_id: Any) -> Group:
    """One group of the institution (name and description for the group screens)."""
    return _get_group(db, institution_id, group_id)


def list_groups(
    db: Session,
    institution_id: uuid.UUID,
    params: PaginationParams,
    status: GroupStatus | None = None,
) -> tuple[list[tuple[Group, int]], PageInfo]:
    """One page of groups with their active member count, in one query."""
    member_count = (
        select(func.count(GroupMember.id))
        .where(GroupMember.group_id == Group.id, GroupMember.is_active.is_(True))
        .correlate(Group)
        .scalar_subquery()
    )
    stmt = select(Group, member_count).where(Group.institution_id == institution_id)
    if status is not None:
        stmt = stmt.where(Group.status == status)
    limit, offset = get_window(params)
    stmt = stmt.order_by(Group.name, Group.id).limit(limit).offset(offset)

    rows = [(row[0], row[1]) for row in db.execute(stmt).all()]
    return build_page(rows, params)


def update_group(
    db: Session, institution_id: uuid.UUID, group_id: Any, changes: dict[str, Any]
) -> Group:
    """Update name and/or description. Only the keys present in `changes` are applied."""
    with _write(db):
        group = _get_group(db, institution_id, group_id, lock="update")

        if "name" in changes:
            name = _clean_text(changes["name"], "Group name", 255)
            duplicate = db.scalar(
                select(Group.id)
                .where(
                    Group.institution_id == institution_id,
                    func.lower(Group.name) == func.lower(name),
                    Group.id != group.id,
                )
                .limit(1)
            )
            if duplicate is not None:
                raise DuplicateGroupNameError()
            group.name = name
        if "description" in changes:
            group.description = _clean_optional(changes["description"], "Description", 5000)
        try:
            db.flush()
        except IntegrityError:
            raise DuplicateGroupNameError() from None
    return group


def _change_group_status(
    db: Session,
    institution_id: uuid.UUID,
    group_id: Any,
    current: GroupStatus,
    target: GroupStatus,
    action: str,
) -> Group:
    with _write(db):
        group = _get_group(db, institution_id, group_id, lock="update")
        if group.status != current:
            raise InvalidGroupStatusError(f"Group cannot be {action} from its current status.")
        group.status = target
    return group


def deactivate_group(db: Session, institution_id: uuid.UUID, group_id: Any) -> Group:
    return _change_group_status(
        db, institution_id, group_id, GroupStatus.ACTIVE, GroupStatus.INACTIVE, "deactivated"
    )


def reactivate_group(db: Session, institution_id: uuid.UUID, group_id: Any) -> Group:
    return _change_group_status(
        db, institution_id, group_id, GroupStatus.INACTIVE, GroupStatus.ACTIVE, "reactivated"
    )


# --------------------------------------------------------------------------- contacts


def create_contact(
    db: Session,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    phone: str,
    full_name: str | None,
    notes: str | None,
) -> Contact:
    """Create an active contact. The phone must be E.164 and unique per institution."""
    if not PHONE_PATTERN.match(phone or ""):
        raise InvalidInputError("Phone must be in E.164 format.")
    full_name = _clean_optional(full_name, "Full name", 255)
    notes = _clean_optional(notes, "Notes", 5000)

    with _write(db):
        duplicate = db.scalar(
            select(Contact.id)
            .where(Contact.institution_id == institution_id, Contact.phone == phone)
            .limit(1)
        )
        if duplicate is not None:
            raise DuplicateContactError()

        contact = Contact(
            institution_id=institution_id,
            phone=phone,
            full_name=full_name,
            notes=notes,
            is_active=True,
            created_by=user_id,
        )
        db.add(contact)
        try:
            db.flush()
        except IntegrityError:
            raise DuplicateContactError() from None
    return contact


def list_contacts(
    db: Session,
    institution_id: uuid.UUID,
    params: PaginationParams,
    group_id: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> tuple[list[Contact], PageInfo]:
    """One page of contacts, filtered by active group membership, status and name/phone."""
    stmt = select(Contact).where(Contact.institution_id == institution_id)
    if group_id is not None:
        gid = _parse_uuid(group_id, GroupNotFoundError)
        stmt = stmt.where(
            exists().where(
                GroupMember.contact_id == Contact.id,
                GroupMember.group_id == gid,
                GroupMember.is_active.is_(True),
            )
        )
    if is_active is not None:
        stmt = stmt.where(Contact.is_active.is_(is_active))
    if search is not None and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Contact.full_name.ilike(pattern, escape="\\"),
                Contact.phone.ilike(pattern, escape="\\"),
            )
        )
    limit, offset = get_window(params)
    stmt = (
        stmt.order_by(Contact.full_name.asc().nulls_last(), Contact.id).limit(limit).offset(offset)
    )
    return build_page(list(db.scalars(stmt).all()), params)


def update_contact(
    db: Session, institution_id: uuid.UUID, contact_id: Any, changes: dict[str, Any]
) -> Contact:
    """Update contact fields. Only the keys present in `changes` are applied.

    `opted_out_at` may only be set to None (clears an opt-out).
    """
    with _write(db):
        contact = _get_contact(db, institution_id, contact_id, lock=True)

        if "full_name" in changes:
            contact.full_name = _clean_optional(changes["full_name"], "Full name", 255)
        if "notes" in changes:
            contact.notes = _clean_optional(changes["notes"], "Notes", 5000)
        if "is_active" in changes:
            if changes["is_active"] is None:
                raise InvalidInputError("is_active must be true or false.")
            contact.is_active = changes["is_active"]
        if "opted_out_at" in changes:
            contact.opted_out_at = None
    return contact


def _bulk_result(
    index: int,
    status: str,
    contact_id: uuid.UUID | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    return {"index": index, "status": status, "contact_id": contact_id, "message": message}


def create_contacts_bulk(
    db: Session,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    rows: list[dict[str, Any]],
    group_id: Any = None,
) -> list[dict[str, Any]]:
    """Create many contacts at once and, optionally, add them to an active group.

    One result per row, in request order. Invalid and duplicate rows never block the valid
    ones. Duplicates (already in the institution, or repeated in the request) are still added
    to the group. Statements are constant: group, existing phones, batch insert, membership
    upsert (plus one extra select only when a concurrent request wins a race).
    """
    if not rows:
        raise InvalidInputError("At least one contact is required.")
    if len(rows) > MAX_BULK_ROWS:
        raise InvalidInputError(f"A request can have at most {MAX_BULK_ROWS} contacts.")

    with _write(db):
        group: Group | None = None
        if group_id is not None:
            group = _get_group(db, institution_id, group_id, lock="share")
            if group.status != GroupStatus.ACTIVE:
                raise GroupInactiveError()

        results: list[dict[str, Any] | None] = [None] * len(rows)
        first_seen: dict[str, dict[str, Any]] = {}  # phone -> cleaned fields of its first row
        repeated: list[tuple[int, str]] = []  # (row index, phone) repeated inside the request

        for index, row in enumerate(rows):
            phone = row.get("phone") or ""
            if not PHONE_PATTERN.match(phone):
                results[index] = _bulk_result(
                    index, "invalid", message="Phone must be in E.164 format."
                )
                continue
            try:
                fields = {
                    "full_name": _clean_optional(row.get("full_name"), "Full name", 255),
                    "notes": _clean_optional(row.get("notes"), "Notes", 5000),
                }
            except InvalidInputError as exc:
                results[index] = _bulk_result(index, "invalid", message=exc.message)
                continue
            if phone in first_seen:
                repeated.append((index, phone))
            else:
                first_seen[phone] = {"index": index, "phone": phone, **fields}

        contact_ids: dict[str, uuid.UUID] = {}  # phone -> contact id (existing or created)
        if first_seen:
            existing = db.execute(
                select(Contact.id, Contact.phone).where(
                    Contact.institution_id == institution_id, Contact.phone.in_(list(first_seen))
                )
            ).all()
            for contact_id, phone in existing:
                contact_ids[phone] = contact_id
                results[first_seen[phone]["index"]] = _bulk_result(
                    first_seen[phone]["index"], "duplicate", contact_id, "Contact already exists."
                )

            to_insert = [item for phone, item in first_seen.items() if phone not in contact_ids]
            if to_insert:
                created = db.execute(
                    pg_insert(Contact)
                    .values(
                        [
                            {
                                "id": uuid.uuid4(),
                                "institution_id": institution_id,
                                "phone": item["phone"],
                                "full_name": item["full_name"],
                                "notes": item["notes"],
                                "is_active": True,
                                "created_by": user_id,
                            }
                            for item in to_insert
                        ]
                    )
                    .on_conflict_do_nothing(constraint="uq_contacts_institution_phone")
                    .returning(Contact.id, Contact.phone)
                ).all()
                for contact_id, phone in created:
                    contact_ids[phone] = contact_id
                    index = first_seen[phone]["index"]
                    results[index] = _bulk_result(index, "created", contact_id)

                # A concurrent request created the phone first: report it as a duplicate.
                lost = [item["phone"] for item in to_insert if item["phone"] not in contact_ids]
                if lost:
                    for contact_id, phone in db.execute(
                        select(Contact.id, Contact.phone).where(
                            Contact.institution_id == institution_id, Contact.phone.in_(lost)
                        )
                    ).all():
                        contact_ids[phone] = contact_id
                        index = first_seen[phone]["index"]
                        results[index] = _bulk_result(
                            index, "duplicate", contact_id, "Contact already exists."
                        )

        for index, phone in repeated:
            results[index] = _bulk_result(
                index, "duplicate", contact_ids.get(phone), "Phone is repeated in the request."
            )

        if group is not None and contact_ids:
            db.execute(
                pg_insert(GroupMember)
                .values(
                    [
                        {"id": uuid.uuid4(), "group_id": group.id, "contact_id": contact_id}
                        for contact_id in set(contact_ids.values())
                    ]
                )
                .on_conflict_do_update(
                    constraint="uq_group_members_group_contact", set_={"is_active": True}
                )
            )

    return [result for result in results if result is not None]


def opt_out_contact(db: Session, institution_id: uuid.UUID, contact_id: Any) -> Contact:
    """Record an opt-out (STOP). It applies to every group of the institution."""
    with _write(db):
        contact = _get_contact(db, institution_id, contact_id, lock=True)
        if contact.opted_out_at is None:
            contact.opted_out_at = _now()
    return contact


# --------------------------------------------------------------------------- group members


def add_group_members(
    db: Session, institution_id: uuid.UUID, group_id: Any, contact_ids: list[str]
) -> int:
    """Add contacts to an active group in one batch (all or nothing). Returns the count.

    Existing members are kept and re-activated when they were inactive.
    """
    ids = {_parse_uuid(value, ContactNotFoundError) for value in contact_ids}
    if not ids:
        raise InvalidInputError("At least one contact is required.")

    with _write(db):
        group = _get_group(db, institution_id, group_id, lock="share")
        if group.status != GroupStatus.ACTIVE:
            raise GroupInactiveError()

        found = db.scalar(
            select(func.count(Contact.id)).where(
                Contact.id.in_(ids), Contact.institution_id == institution_id
            )
        )
        if found != len(ids):
            raise ContactNotFoundError()

        stmt = pg_insert(GroupMember).values(
            [{"id": uuid.uuid4(), "group_id": group.id, "contact_id": cid} for cid in ids]
        )
        db.execute(
            stmt.on_conflict_do_update(
                constraint="uq_group_members_group_contact", set_={"is_active": True}
            )
        )
    return len(ids)


def remove_group_member(
    db: Session, institution_id: uuid.UUID, group_id: Any, contact_id: Any
) -> None:
    """Deactivate a membership. The conversation and its messages are kept."""
    cid = _parse_uuid(contact_id, ContactNotFoundError)
    with _write(db):
        group = _get_group(db, institution_id, group_id)
        result = db.execute(
            update(GroupMember)
            .where(GroupMember.group_id == group.id, GroupMember.contact_id == cid)
            .values(is_active=False)
        )
        if result.rowcount == 0:
            raise ContactNotFoundError()


def list_group_members(
    db: Session, institution_id: uuid.UUID, group_id: Any, params: PaginationParams
) -> tuple[list[GroupMember], PageInfo]:
    """One page of the group's members with their contact, in one query."""
    group = _get_group(db, institution_id, group_id)
    limit, offset = get_window(params)
    stmt = (
        select(GroupMember)
        .join(GroupMember.contact)
        .options(contains_eager(GroupMember.contact))
        .where(GroupMember.group_id == group.id)
        .order_by(Contact.full_name.asc().nulls_last(), Contact.id)
        .limit(limit)
        .offset(offset)
    )
    return build_page(list(db.scalars(stmt).all()), params)


# --------------------------------------------------------------------------- conversations


def _get_or_create_conversations(
    db: Session, institution_id: uuid.UUID, group_id: uuid.UUID, contact_ids: list[uuid.UUID]
) -> dict[uuid.UUID, uuid.UUID]:
    """Return {contact_id: conversation_id}, creating the missing conversations in one batch.

    Does not commit: the caller owns the transaction.
    """
    if not contact_ids:
        return {}
    db.execute(
        pg_insert(Conversation)
        .values(
            [
                {
                    "id": uuid.uuid4(),
                    "institution_id": institution_id,
                    "contact_id": contact_id,
                    "group_id": group_id,
                    "status": ConversationStatus.SOLVED,
                }
                for contact_id in contact_ids
            ]
        )
        .on_conflict_do_nothing(constraint="uq_conversations_contact_group")
    )
    rows = db.execute(
        select(Conversation.contact_id, Conversation.id).where(
            Conversation.group_id == group_id, Conversation.contact_id.in_(contact_ids)
        )
    ).all()
    return {contact_id: conversation_id for contact_id, conversation_id in rows}


def get_or_create_conversations(
    db: Session, institution_id: uuid.UUID, group_id: Any, contact_ids: list[str]
) -> dict[uuid.UUID, uuid.UUID]:
    """Public, validated and committed variant of the batch get-or-create."""
    with _write(db):
        group = _get_group(db, institution_id, group_id)
        ids = list({_parse_uuid(value, ContactNotFoundError) for value in contact_ids})
        found = db.scalar(
            select(func.count(Contact.id)).where(
                Contact.id.in_(ids), Contact.institution_id == institution_id
            )
        )
        if found != len(ids):
            raise ContactNotFoundError()
        return _get_or_create_conversations(db, institution_id, group.id, ids)


def list_conversations(
    db: Session,
    institution_id: uuid.UUID,
    params: PaginationParams,
    status: ConversationStatus | None = None,
    group_id: str | None = None,
    assigned_user_id: str | None = None,
) -> tuple[list[tuple[Conversation, str | None]], PageInfo]:
    """One page of conversations (newest activity first) with contact, group and preview."""
    preview = (
        select(func.left(Message.body, PREVIEW_LENGTH))
        .where(Message.conversation_id == Conversation.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
        .correlate(Conversation)
        .scalar_subquery()
    )
    stmt = (
        select(Conversation, preview)
        .join(Conversation.contact)
        .join(Conversation.group)
        .options(contains_eager(Conversation.contact), contains_eager(Conversation.group))
        .where(Conversation.institution_id == institution_id)
    )
    if status is not None:
        stmt = stmt.where(Conversation.status == status)
    if group_id is not None:
        stmt = stmt.where(Conversation.group_id == _parse_uuid(group_id, GroupNotFoundError))
    if assigned_user_id is not None:
        stmt = stmt.where(
            Conversation.assigned_user_id == _parse_uuid(assigned_user_id, AssigneeNotMemberError)
        )
    limit, offset = get_window(params)
    stmt = (
        stmt.order_by(Conversation.last_message_at.desc(), Conversation.id.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = [(row[0], row[1]) for row in db.execute(stmt).all()]
    return build_page(rows, params)


def get_conversation(db: Session, institution_id: uuid.UUID, conversation_id: Any) -> Conversation:
    """The whole conversation (all messages and their sender users) in one query."""
    cid = _parse_uuid(conversation_id, ConversationNotFoundError)
    stmt = (
        select(Conversation)
        .options(
            joinedload(Conversation.contact),
            joinedload(Conversation.group),
            joinedload(Conversation.assigned_user),
            joinedload(Conversation.messages).joinedload(Message.sender_user),
        )
        .where(Conversation.id == cid, Conversation.institution_id == institution_id)
    )
    conversation = db.scalars(stmt).unique().first()
    if conversation is None:
        raise ConversationNotFoundError()
    return conversation


def _conversation_with_relations(
    db: Session, institution_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation:
    """Reload a conversation with contact and group (used after a write)."""
    conversation = db.scalars(
        select(Conversation)
        .options(joinedload(Conversation.contact), joinedload(Conversation.group))
        .where(Conversation.id == conversation_id, Conversation.institution_id == institution_id)
    ).first()
    if conversation is None:
        raise ConversationNotFoundError()
    return conversation


def set_conversation_status(
    db: Session, institution_id: uuid.UUID, conversation_id: Any, status: ConversationStatus
) -> Conversation:
    """Set the conversation status. Used by Members and, later, by the AI flow.

    AI rules: escalating sets UNSOLVED, resolving sets SOLVED, and an "already forwarded"
    answer must not call this function (the status stays unchanged).
    """
    with _write(db):
        conversation = _get_conversation_row(db, institution_id, conversation_id, lock=True)
        conversation.status = status
        if status == ConversationStatus.SOLVED:
            # The note explains an escalation, so it ends with it.
            conversation.escalation_note = None
        conversation_pk = conversation.id
    return _conversation_with_relations(db, institution_id, conversation_pk)


def assign_conversation(
    db: Session, institution_id: uuid.UUID, conversation_id: Any, assigned_user_id: str | None
) -> Conversation:
    """Assign the conversation to a Member of the institution, or clear the assignment."""
    with _write(db):
        conversation = _get_conversation_row(db, institution_id, conversation_id, lock=True)
        if assigned_user_id is None:
            conversation.assigned_user_id = None
        else:
            user_id = _parse_uuid(assigned_user_id, AssigneeNotMemberError)
            is_member = db.scalar(
                select(InstitutionMembership.id)
                .where(
                    InstitutionMembership.user_id == user_id,
                    InstitutionMembership.institution_id == institution_id,
                    InstitutionMembership.status == MembershipStatus.ACTIVE,
                )
                .limit(1)
            )
            if is_member is None:
                raise AssigneeNotMemberError()
            conversation.assigned_user_id = user_id
        conversation_pk = conversation.id
    return _conversation_with_relations(db, institution_id, conversation_pk)


# --------------------------------------------------------------------------- messages


def reply_to_conversation(
    db: Session, institution_id: uuid.UUID, user_id: uuid.UUID, conversation_id: Any, body: str
) -> Message:
    """Store an outbound reply from the caller (pending delivery)."""
    body = _clean_body(body)
    with _write(db):
        conversation = _get_conversation_row(db, institution_id, conversation_id, lock=True)
        contact = db.get(Contact, conversation.contact_id)
        if contact is None or not contact.is_active or contact.opted_out_at is not None:
            raise ContactNotMessageableError()

        now = _now()
        message = Message(
            conversation_id=conversation.id,
            direction=MessageDirection.OUTBOUND,
            sender_type=SenderType.PERSON,
            sender_user_id=user_id,
            body=body,
            delivery_status=DeliveryStatus.PENDING,
            created_at=now,
        )
        db.add(message)
        conversation.last_message_at = now
        db.flush()
        message_id = message.id
    _dispatch_send(message_id=message_id)
    return get_message(db, institution_id, message_id)


def get_message(db: Session, institution_id: uuid.UUID, message_id: Any) -> Message:
    """One message with its sender user and contact loaded."""
    mid = _parse_uuid(message_id, MessageNotFoundError)
    stmt = _messages_stmt().where(Message.id == mid, Conversation.institution_id == institution_id)
    message = db.scalars(stmt).first()
    if message is None:
        raise MessageNotFoundError()
    return message


def list_messages(
    db: Session,
    institution_id: uuid.UUID,
    params: PaginationParams,
    direction: MessageDirection | None = None,
    conversation_id: str | None = None,
    group_id: str | None = None,
) -> tuple[list[Message], PageInfo]:
    """One page of messages (newest first) with sender user and contact, in one query."""
    stmt = _messages_stmt().where(Conversation.institution_id == institution_id)
    if direction is not None:
        stmt = stmt.where(Message.direction == direction)
    if conversation_id is not None:
        stmt = stmt.where(
            Message.conversation_id == _parse_uuid(conversation_id, ConversationNotFoundError)
        )
    if group_id is not None:
        stmt = stmt.where(Conversation.group_id == _parse_uuid(group_id, GroupNotFoundError))
    limit, offset = get_window(params)
    stmt = stmt.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit).offset(offset)
    return build_page(list(db.scalars(stmt).all()), params)


# --------------------------------------------------------------------------- broadcasts


def create_broadcast(
    db: Session, institution_id: uuid.UUID, user_id: uuid.UUID, group_id: Any, body: str
) -> Broadcast:
    """Send a message to every eligible member of an active group, in one transaction.

    Eligible: active membership, active contact, not opted out. A fixed number of statements
    is used whatever the group size. After the commit, a Celery task is queued to send the
    messages through the institution's preferred provider; until it runs (or if the broker is
    down) they stay PENDING.
    """
    body = _clean_body(body)
    with _write(db):
        group = _get_group(db, institution_id, group_id, lock="share")
        if group.status != GroupStatus.ACTIVE:
            raise GroupInactiveError()

        contact_ids = list(
            db.scalars(
                select(Contact.id)
                .join(GroupMember, GroupMember.contact_id == Contact.id)
                .where(
                    GroupMember.group_id == group.id,
                    GroupMember.is_active.is_(True),
                    Contact.is_active.is_(True),
                    Contact.opted_out_at.is_(None),
                    Contact.institution_id == institution_id,
                )
            ).all()
        )
        if not contact_ids:
            raise NoEligibleRecipientsError()

        conversations = _get_or_create_conversations(db, institution_id, group.id, contact_ids)

        now = _now()
        broadcast = Broadcast(
            institution_id=institution_id,
            group_id=group.id,
            body=body,
            sent_by=user_id,
            recipient_count=len(contact_ids),
        )
        db.add(broadcast)
        db.flush()

        conversation_ids = [conversations[contact_id] for contact_id in contact_ids]
        db.execute(
            insert(Message),
            [
                {
                    "id": uuid.uuid4(),
                    "conversation_id": conversation_id,
                    "direction": MessageDirection.OUTBOUND,
                    "sender_type": SenderType.PERSON,
                    "sender_user_id": user_id,
                    "body": body,
                    "broadcast_id": broadcast.id,
                    "delivery_status": DeliveryStatus.PENDING,
                    "created_at": now,
                }
                for conversation_id in conversation_ids
            ],
        )
        db.execute(
            update(Conversation)
            .where(Conversation.id.in_(conversation_ids))
            .values(last_message_at=func.greatest(Conversation.last_message_at, now))
        )
        broadcast_id = broadcast.id
    _dispatch_send(broadcast_id=broadcast_id)
    return _get_broadcast_row(db, institution_id, broadcast_id)


def _get_broadcast_row(db: Session, institution_id: uuid.UUID, broadcast_id: Any) -> Broadcast:
    bid = _parse_uuid(broadcast_id, BroadcastNotFoundError)
    broadcast = db.scalars(
        select(Broadcast)
        .options(joinedload(Broadcast.group), joinedload(Broadcast.sender))
        .where(Broadcast.id == bid, Broadcast.institution_id == institution_id)
    ).first()
    if broadcast is None:
        raise BroadcastNotFoundError()
    return broadcast


def list_broadcasts(
    db: Session,
    institution_id: uuid.UUID,
    params: PaginationParams,
    group_id: str | None = None,
) -> tuple[list[Broadcast], PageInfo]:
    """One page of broadcasts (newest first) with group and sender, in one query.

    With `group_id`, only the broadcasts of that group (unknown or foreign group: not found).
    """
    stmt = (
        select(Broadcast)
        .options(joinedload(Broadcast.group), joinedload(Broadcast.sender))
        .where(Broadcast.institution_id == institution_id)
    )
    if group_id is not None:
        group = _get_group(db, institution_id, group_id)
        stmt = stmt.where(Broadcast.group_id == group.id)
    limit, offset = get_window(params)
    stmt = (
        stmt.order_by(Broadcast.created_at.desc(), Broadcast.id.desc()).limit(limit).offset(offset)
    )
    return build_page(list(db.scalars(stmt).all()), params)


def get_broadcast(
    db: Session, institution_id: uuid.UUID, broadcast_id: Any, params: PaginationParams
) -> tuple[Broadcast, list[Message], PageInfo]:
    """A broadcast with one page of its recipient messages (two queries)."""
    broadcast = _get_broadcast_row(db, institution_id, broadcast_id)
    limit, offset = get_window(params)
    stmt = (
        _messages_stmt()
        .where(Message.broadcast_id == broadcast.id)
        .order_by(Contact.full_name.asc().nulls_last(), Message.id)
        .limit(limit)
        .offset(offset)
    )
    messages, page = build_page(list(db.scalars(stmt).all()), params)
    return broadcast, messages, page


def apply_delivery_report(
    db: Session,
    institution_id: uuid.UUID,
    provider_message_id: str,
    status: DeliveryStatus,
    error: str | None = None,
) -> Message:
    """Apply a provider delivery report. Idempotent and safe against reordering.

    The lookup is confined to `institution_id`: provider message ids are only unique per
    provider, so a report of one institution must never touch another institution's message.
    It is not checked against the institution's preferred provider.

    Only PENDING -> SENT/DELIVERED/FAILED and SENT -> DELIVERED/FAILED are applied; any other
    report is a no-op. Broadcast counters change by the difference of contributions, so they
    always equal the sum over the broadcast's messages.
    """
    with _write(db):
        message = db.scalars(
            select(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                Message.provider_message_id == provider_message_id,
                Message.direction == MessageDirection.OUTBOUND,
                Conversation.institution_id == institution_id,
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
            .with_for_update(of=Message)
        ).first()
        if message is None:
            raise MessageNotFoundError()

        current = message.delivery_status
        if current is None or status not in _DELIVERY_TRANSITIONS.get(current, frozenset()):
            return message

        message.delivery_status = status
        message.error = None
        if status == DeliveryStatus.FAILED and error:
            message.error = error.strip()[:255] or None

        if message.broadcast_id is not None:
            old = _COUNTER_CONTRIBUTION[current]
            new = _COUNTER_CONTRIBUTION[status]
            db.execute(
                update(Broadcast)
                .where(Broadcast.id == message.broadcast_id)
                .values(
                    sent_count=Broadcast.sent_count + (new[0] - old[0]),
                    delivered_count=Broadcast.delivered_count + (new[1] - old[1]),
                    failed_count=Broadcast.failed_count + (new[2] - old[2]),
                )
            )
    return message


def _apply_send_outcomes(db: Session, outcomes: list[dict[str, Any]]) -> None:
    """Persist the outcomes of one send chunk with a fixed number of statements.

    One bulk UPDATE by primary key for the messages, and one UPDATE of the counters per
    broadcast in the chunk (exactly one when the task is filtered by a broadcast, and none
    for replies). Every message leaves PENDING here, so its old contribution is (0, 0, 0).
    Does not commit: the caller owns the transaction.
    """
    db.execute(
        update(Message),
        [
            {
                "id": outcome["id"],
                "provider_message_id": outcome["provider_message_id"],
                "delivery_status": outcome["status"],
                "error": outcome["error"],
            }
            for outcome in outcomes
        ],
    )

    totals: dict[uuid.UUID, list[int]] = {}
    for outcome in outcomes:
        if outcome["broadcast_id"] is None:
            continue
        sent, delivered, failed = _COUNTER_CONTRIBUTION[outcome["status"]]
        counters = totals.setdefault(outcome["broadcast_id"], [0, 0, 0])
        counters[0] += sent
        counters[1] += delivered
        counters[2] += failed
    for broadcast_id, (sent, delivered, failed) in totals.items():
        db.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id)
            .values(
                sent_count=Broadcast.sent_count + sent,
                delivered_count=Broadcast.delivered_count + delivered,
                failed_count=Broadcast.failed_count + failed,
            )
        )


def _send_one(
    row: Any,
    runtime: ProviderRuntime,
    resolved_by_provider: dict[uuid.UUID | None, ResolvedProvider | None],
    status_urls: dict[uuid.UUID, str | None],
    client: httpx.Client,
) -> tuple[DeliveryStatus, str | None, str | None]:
    """Send one message of a chunk. Returns (status, provider_message_id, error).

    The preferred provider comes from the columns of the chunk row, so no query is made. The
    resolved provider is memoised per provider id for the chunk (None marks credentials that are
    unavailable), so credentials are decrypted at most once per provider per task run.
    """
    if not row.is_active or row.opted_out_at is not None:
        return DeliveryStatus.FAILED, None, ContactNotMessageableError.message

    credentials: Mapping[str, str] = {}
    try:
        if row.provider_id not in resolved_by_provider:
            resolved_by_provider[row.provider_id] = None  # a failed resolution stays None
            resolved_by_provider[row.provider_id] = runtime.resolve(
                row.provider_id, row.provider_type, row.credentials
            )
        resolved = resolved_by_provider[row.provider_id]
        if resolved is None:
            raise ProviderCredentialsUnavailableError
        credentials = resolved.credentials

        # Only the Virtual provider uses the group sender address; real providers use the
        # sender stored in their own credentials. Only real providers get a status callback.
        if resolved.is_virtual:
            from_, status_url = row.sender_address, None
        else:
            if row.provider_id not in status_urls:
                urls = webhook_urls(row.provider_type, row.provider_id)
                status_urls[row.provider_id] = urls.status if urls is not None else None
            from_, status_url = None, status_urls[row.provider_id]

        result = resolved.adapter.send(
            OutboundMessage(to=row.phone, body=row.body, from_=from_, status_url=status_url),
            credentials,
            client,
        )
    except (ProviderError, CryptoConfigurationError, CryptoDecryptionError) as exc:
        # `str(exc)` of a provider error is already sanitised; masking again is cheap insurance.
        error = sanitise_error(str(exc), credentials) or _GENERIC_PROVIDER_ERROR
        return DeliveryStatus.FAILED, None, error

    status = DeliveryStatus.DELIVERED if result.delivered else DeliveryStatus.SENT
    return status, result.message_id, None


def send_pending_messages(
    db: Session,
    *,
    broadcast_id: uuid.UUID | None = None,
    message_id: uuid.UUID | None = None,
    message_ids: list[uuid.UUID] | None = None,
    client: httpx.Client | None = None,
) -> int:
    """Send the PENDING outbound messages through each institution's preferred provider.

    Returns how many messages were processed. Messages are handled in chunks of
    SMS_SEND_CHUNK_SIZE, each in its own transaction. A chunk is one joined SELECT (message,
    conversation, contact, group, institution and the institution's preferred provider)
    locked with FOR UPDATE OF messages SKIP LOCKED, so two tasks never send the same message.
    The preference is therefore read at send time, once per chunk and without extra queries
    (a change of preference between commit and send takes effect). Filter by `broadcast_id`,
    `message_id` or `message_ids` (all given means all must match). Messages are sent in the
    order `(created_at, id)`, so the parts of one AI answer leave in order. `client` is the HTTP client for real
    providers; when omitted, one is created for the run and closed at the end.

    - Inactive or opted-out contacts are not sent: the message becomes FAILED.
    - A provider-accepted message stores the provider message id and becomes DELIVERED when the
      provider reports final delivery (Virtual), otherwise SENT.
    - A ProviderError fails only that message, with a sanitised error cut to 255 characters.
    - Missing or undecryptable credentials (including a missing encryption key) fail only the
      messages of that real provider with a fixed text. Virtual messages are unaffected.

    Every selected message leaves PENDING in the same transaction, so the loop ends. The number
    of statements per chunk is constant (see `_apply_send_outcomes`), whatever the chunk content.
    Any other exception rolls the chunk back and propagates; its messages stay PENDING.
    """
    stmt = (
        select(
            Message.id,
            Message.body,
            Message.broadcast_id,
            Group.sender_address,
            Contact.phone,
            Contact.is_active,
            Contact.opted_out_at,
            Provider.id.label("provider_id"),
            Provider.type.label("provider_type"),
            Provider.credentials.label("credentials"),
        )
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(Contact, Contact.id == Conversation.contact_id)
        .join(Group, Group.id == Conversation.group_id)
        .join(Institution, Institution.id == Conversation.institution_id)
        # Also matching the institution keeps a preference that points to another
        # institution's provider from ever resolving to it (it falls back to Virtual).
        .outerjoin(
            Provider,
            and_(
                Provider.id == Institution.preferred_provider_id,
                Provider.institution_id == Institution.id,
            ),
        )
        .where(
            Message.delivery_status == DeliveryStatus.PENDING,
            Message.direction == MessageDirection.OUTBOUND,
        )
    )
    if broadcast_id is not None:
        stmt = stmt.where(Message.broadcast_id == broadcast_id)
    if message_id is not None:
        stmt = stmt.where(Message.id == message_id)
    if message_ids:
        stmt = stmt.where(Message.id.in_(message_ids))
    stmt = (
        stmt.order_by(Message.created_at, Message.id)
        .limit(SMS_SEND_CHUNK_SIZE)
        .with_for_update(skip_locked=True, of=Message)
    )

    runtime = ProviderRuntime()  # caches decrypted credentials for this run
    status_urls: dict[uuid.UUID, str | None] = {}
    http_client = client if client is not None else make_client()
    total = 0
    try:
        while True:
            with _write(db):
                rows = db.execute(stmt).all()
                if not rows:
                    return total  # leaving the block ends the (read-only) transaction

                resolved_by_provider: dict[uuid.UUID | None, ResolvedProvider | None] = {}
                outcomes: list[dict[str, Any]] = []
                for row in rows:
                    status, provider_message_id, error = _send_one(
                        row, runtime, resolved_by_provider, status_urls, http_client
                    )
                    outcomes.append(
                        {
                            "id": row.id,
                            "broadcast_id": row.broadcast_id,
                            "provider_message_id": provider_message_id,
                            "status": status,
                            "error": error,
                        }
                    )

                _apply_send_outcomes(db, outcomes)
                total += len(outcomes)
    finally:
        if client is None:
            http_client.close()


# --------------------------------------------------------------------------- inbound


def _is_stop_request(body: str) -> bool:
    normalised = body.strip().casefold().rstrip(string.punctuation + string.whitespace)
    return normalised in STOP_KEYWORDS


def record_inbound_message(
    db: Session,
    institution_id: uuid.UUID,
    provider_id: uuid.UUID | None,
    from_phone: str,
    to_address: str,
    body: str,
    provider_message_id: str,
) -> tuple[Conversation, Message, bool]:
    """Store an inbound SMS in the right conversation. Returns (conversation, message, duplicate).

    Everything is confined to `institution_id`. The caller (the webhook) has already checked
    that the provider exists and belongs to the institution, so the message is accepted from
    any registered provider and the institution's preferred provider is never consulted.
    The resolution mode depends on the type of provider that received the message:

    - Virtual (`provider_id is None`): address rule. `to_address` must be the sender address
      of a group of the institution (`Group.sender_address`). The contact is the one of the
      institution whose phone equals `from_phone`, and the conversation is the one of that
      contact and group. A missing conversation is created only when the contact is an active
      member of the group. No match raises NoConversationForPhoneError (there is no fallback).
    - Real provider (`provider_id` set): the conversation of the most recent outbound message
      (by created_at, id, whatever its status and provider) sent to a contact of the
      institution with that phone. `to_address` is not used. Two groups of the same
      institution cannot be told apart by one real number: the latest outbound message wins.
      No such message raises NoConversationForPhoneError.

    Recording is idempotent by `provider_message_id` (inbound direction, same institution): a
    repeat returns the stored message with duplicate=True and changes nothing (no
    `last_message_at`, no opt-out). The conversation status is never changed here. A STOP body
    opts the contact out. The number of statements is constant, whatever the number of groups,
    contacts or messages.
    """
    body = (body or "").strip()
    if not body:
        raise InvalidInputError("Message body must not be blank.")
    provider_message_id = (provider_message_id or "").strip()
    if not provider_message_id:
        raise InvalidInputError("Message id must not be blank.")
    if len(provider_message_id) > MAX_PROVIDER_MESSAGE_ID_LENGTH:
        raise InvalidInputError(
            f"Message id must not exceed {MAX_PROVIDER_MESSAGE_ID_LENGTH} characters."
        )
    if not PHONE_PATTERN.match(from_phone or ""):
        raise NoConversationForPhoneError()
    to_address = (to_address or "").strip()

    with _write(db):
        conversation_id: uuid.UUID | None = None

        if provider_id is None:
            # Virtual: group, contact, conversation and membership in one joined query.
            resolved = db.execute(
                select(
                    Group.id.label("group_id"),
                    Contact.id.label("contact_id"),
                    Conversation.id.label("conversation_id"),
                    GroupMember.is_active.label("member_active"),
                )
                .select_from(Group)
                .outerjoin(
                    Contact,
                    and_(
                        Contact.institution_id == Group.institution_id,
                        Contact.phone == from_phone,
                    ),
                )
                .outerjoin(
                    Conversation,
                    and_(Conversation.contact_id == Contact.id, Conversation.group_id == Group.id),
                )
                .outerjoin(
                    GroupMember,
                    and_(GroupMember.group_id == Group.id, GroupMember.contact_id == Contact.id),
                )
                .where(
                    Group.sender_address == to_address,
                    Group.institution_id == institution_id,
                )
            ).first()

            if resolved is not None:
                if resolved.conversation_id is not None:
                    conversation_id = resolved.conversation_id
                elif resolved.contact_id is not None and resolved.member_active:
                    conversation_id = _get_or_create_conversations(
                        db, institution_id, resolved.group_id, [resolved.contact_id]
                    )[resolved.contact_id]
        else:
            # Real provider: latest outbound message to this phone within the institution.
            conversation_id = db.scalar(
                select(Message.conversation_id)
                .join(Conversation, Conversation.id == Message.conversation_id)
                .join(Contact, Contact.id == Conversation.contact_id)
                .where(
                    Conversation.institution_id == institution_id,
                    Contact.phone == from_phone,
                    Message.direction == MessageDirection.OUTBOUND,
                )
                .order_by(Message.created_at.desc(), Message.id.desc())
                .limit(1)
            )

        if conversation_id is None:
            raise NoConversationForPhoneError()

        # Lock the conversation (and load its contact) so concurrent deliveries serialise.
        conversation, contact = db.execute(
            select(Conversation, Contact)
            .join(Contact, Contact.id == Conversation.contact_id)
            .where(Conversation.id == conversation_id)
            .with_for_update(of=Conversation)
        ).one()

        # Dedupe by provider message id and direction within the institution (ids are only
        # unique per provider), so a retry still dedupes when a newer outbound message moved
        # a real-provider resolution to another conversation of the same institution.
        existing = db.scalars(
            select(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                Message.provider_message_id == provider_message_id,
                Message.direction == MessageDirection.INBOUND,
                Conversation.institution_id == institution_id,
            )
            .order_by(Message.created_at, Message.id)
            .limit(1)
        ).first()
        if existing is not None:
            if existing.conversation_id != conversation.id:
                conversation = db.get(Conversation, existing.conversation_id) or conversation
            return conversation, existing, True

        now = _now()
        message = Message(
            conversation_id=conversation.id,
            direction=MessageDirection.INBOUND,
            sender_type=SenderType.CONTACT,
            body=body,
            provider_message_id=provider_message_id,
            created_at=now,
        )
        db.add(message)
        conversation.last_message_at = now

        if contact.opted_out_at is None and _is_stop_request(body):
            contact.opted_out_at = now
        db.flush()
    return conversation, message, False

# --------------------------------------------------------------------------- AI answering

AI_ANSWER_TASK = "answer_inbound_message_task"  # registered in app/workers/ai_tasks.py
AI_QUEUE = "ai"
HISTORY_DEFAULT_LIMIT = 10
MAX_ESCALATION_NOTE_LENGTH = 500


@dataclass(frozen=True)
class HistoryTurn:
    """One message of the conversation. `role` is `user` (the contact) or `assistant`."""

    role: str
    content: str


@dataclass(frozen=True)
class ConversationHistory:
    """What the AI needs to know about a conversation (see `get_history`)."""

    group_title: str
    initial_message: str | None
    turns: list[HistoryTurn]


@dataclass(frozen=True)
class AIInbound:
    """An inbound message and the facts that decide whether the AI answers it."""

    message_id: uuid.UUID
    institution_id: uuid.UUID
    group_id: uuid.UUID
    phone: str
    body: str
    created_at: datetime
    # None when the AI must answer. Otherwise the reason it must not (for the log).
    skip_reason: str | None


def _before_clause(before_message_id: uuid.UUID) -> Any:
    """Messages that come strictly before `before_message_id`, in the order `(created_at, id)`."""
    created = select(Message.created_at).where(Message.id == before_message_id).scalar_subquery()
    return tuple_(Message.created_at, Message.id) < tuple_(created, literal(before_message_id))


def get_history(
    db: Session,
    institution_id: uuid.UUID,
    group_id: Any,
    phone: str,
    before_message_id: uuid.UUID | None = None,
    limit: int = HISTORY_DEFAULT_LIMIT,
) -> ConversationHistory:
    """The group title, the initial message and the last `limit` turns of one conversation.

    The initial message is the latest broadcast message of the conversation (None if there is
    none) and is not repeated as a turn. Inbound messages are `user` turns and outbound ones
    (AI or person) are `assistant` turns, oldest first. `before_message_id` leaves that message
    and every later one out. The phone is only unique per institution, so the institution id is
    part of every predicate. Three statements, whatever the number of messages.
    Raises `GroupNotFoundError` when the group does not belong to the institution.
    """
    gid = _parse_uuid(group_id, GroupNotFoundError)
    row = db.execute(
        select(Group.name, Conversation.id.label("conversation_id"))
        .select_from(Group)
        .outerjoin(
            Contact,
            and_(Contact.institution_id == Group.institution_id, Contact.phone == phone),
        )
        .outerjoin(
            Conversation,
            and_(Conversation.contact_id == Contact.id, Conversation.group_id == Group.id),
        )
        .where(Group.id == gid, Group.institution_id == institution_id)
    ).first()
    if row is None:
        raise GroupNotFoundError()
    if row.conversation_id is None:
        return ConversationHistory(group_title=row.name, initial_message=None, turns=[])
    scope = [Message.conversation_id == row.conversation_id]
    if before_message_id is not None:
        scope.append(_before_clause(before_message_id))
    initial = db.execute(
        select(Message.id, Message.body)
        .where(*scope, Message.broadcast_id.is_not(None))
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    ).first()
    turns_stmt = select(Message.direction, Message.body).where(*scope)
    if initial is not None:
        turns_stmt = turns_stmt.where(Message.id != initial.id)
    recent = db.execute(
        turns_stmt.order_by(Message.created_at.desc(), Message.id.desc()).limit(max(limit, 0))
    ).all()
    turns = [
        HistoryTurn(
            role="user" if direction == MessageDirection.INBOUND else "assistant", content=body
        )
        for direction, body in reversed(recent)
    ]
    return ConversationHistory(
        group_title=row.name,
        initial_message=initial.body if initial is not None else None,
        turns=turns,
    )


def load_ai_inbound(db: Session, message_id: uuid.UUID) -> AIInbound | None:
    """Load an inbound message with the facts that decide whether the AI answers it (one query).

    The AI stays out when the contact is inactive or opted out, the group is not active, the
    conversation is UNSOLVED (a person has it), a later inbound message exists (its own task
    answers) or an outbound message already follows it (answered, or a person replied).
    Returns None when the id is not an inbound message.
    """
    later = aliased(Message)
    followed = aliased(Message)
    row = db.execute(
        select(
            Message.id,
            Message.body,
            Message.created_at,
            Conversation.institution_id,
            Conversation.group_id,
            Conversation.status,
            Contact.phone,
            Contact.is_active,
            Contact.opted_out_at,
            Group.status.label("group_status"),
            exists()
            .where(
                later.conversation_id == Message.conversation_id,
                later.direction == MessageDirection.INBOUND,
                tuple_(later.created_at, later.id) > tuple_(Message.created_at, Message.id),
            )
            .label("has_later_inbound"),
            exists()
            .where(
                followed.conversation_id == Message.conversation_id,
                followed.direction == MessageDirection.OUTBOUND,
                followed.created_at > Message.created_at,
            )
            .label("has_outbound_after"),
        )
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(Contact, Contact.id == Conversation.contact_id)
        .join(Group, Group.id == Conversation.group_id)
        .where(Message.id == message_id, Message.direction == MessageDirection.INBOUND)
    ).first()
    if row is None:
        return None
    reason: str | None = None
    if not row.is_active or row.opted_out_at is not None:
        reason = "the contact is inactive or opted out"
    elif row.group_status != GroupStatus.ACTIVE:
        reason = "the group is not active"
    elif row.status == ConversationStatus.UNSOLVED:
        reason = "a person has the conversation"
    elif row.has_later_inbound:
        reason = "a later message exists"
    elif row.has_outbound_after:
        reason = "the message was already answered"
    return AIInbound(
        message_id=row.id,
        institution_id=row.institution_id,
        group_id=row.group_id,
        phone=row.phone,
        body=row.body,
        created_at=row.created_at,
        skip_reason=reason,
    )


def apply_ai_outcome(
    db: Session,
    inbound_message_id: uuid.UUID,
    *,
    replies: list[str],
    escalate: bool,
    escalation_note: str | None = None,
) -> list[uuid.UUID] | None:
    """Store the decision of the AI for an inbound message. Returns the new message ids.

    Locks the conversation first and checks again what `load_ai_inbound` checked, because a
    person or a newer message may have arrived during the (slow) LLM call. When the situation
    changed, nothing is written and None is returned. Otherwise each reply becomes an OUTBOUND
    message from the AI (`created_at` one microsecond apart, so `(created_at, id)` keeps their
    order), `escalate` sets the conversation UNSOLVED with the note, and one send task is queued
    for all the replies after the commit.
    """
    created: list[Message] = []
    with _write(db):
        inbound = db.execute(
            select(Message.id, Message.conversation_id, Message.created_at).where(
                Message.id == inbound_message_id, Message.direction == MessageDirection.INBOUND
            )
        ).first()
        if inbound is None:
            return None
        conversation, contact, group_status = db.execute(
            select(Conversation, Contact, Group.status)
            .join(Contact, Contact.id == Conversation.contact_id)
            .join(Group, Group.id == Conversation.group_id)
            .where(Conversation.id == inbound.conversation_id)
            .with_for_update(of=Conversation)
        ).one()
        later_inbound, outbound_after = db.execute(
            select(
                exists().where(
                    Message.conversation_id == conversation.id,
                    Message.direction == MessageDirection.INBOUND,
                    tuple_(Message.created_at, Message.id)
                    > tuple_(inbound.created_at, inbound.id),
                ),
                exists().where(
                    Message.conversation_id == conversation.id,
                    Message.direction == MessageDirection.OUTBOUND,
                    Message.created_at > inbound.created_at,
                ),
            )
        ).one()
        if (
            later_inbound
            or outbound_after
            or conversation.status == ConversationStatus.UNSOLVED
            or not contact.is_active
            or contact.opted_out_at is not None
            or group_status != GroupStatus.ACTIVE
        ):
            return None
        now = _now()
        for index, body in enumerate(replies):
            message = Message(
                conversation_id=conversation.id,
                direction=MessageDirection.OUTBOUND,
                sender_type=SenderType.AI,
                body=body.strip(),
                delivery_status=DeliveryStatus.PENDING,
                created_at=now + timedelta(microseconds=index),
            )
            db.add(message)
            created.append(message)
        if escalate:
            conversation.status = ConversationStatus.UNSOLVED
            note = (escalation_note or "").strip()[:MAX_ESCALATION_NOTE_LENGTH]
            conversation.escalation_note = note or None
        if created:
            conversation.last_message_at = now + timedelta(microseconds=len(created) - 1)
        db.flush()
        ids = [message.id for message in created]
    if ids:
        _dispatch_send(message_ids=ids)
    return ids


def dispatch_ai_answer(message_id: uuid.UUID) -> None:
    """Queue the AI answer of a recorded inbound message. Call it only after the commit.

    Sent by name, on the `ai` queue, like `_dispatch_send`. A failure is logged and swallowed, so
    the webhook still answers the provider: the message is recorded and a person can reply.
    """
    try:
        celery_app.send_task(AI_ANSWER_TASK, args=[str(message_id)], queue=AI_QUEUE, retry=False)
    except Exception:
        logger.exception("Could not dispatch %s for message %s.", AI_ANSWER_TASK, message_id)
