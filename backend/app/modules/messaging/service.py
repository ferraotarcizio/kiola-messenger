"""Business logic for the messaging module.

Every function receives the caller's `institution_id` (taken from the JWT, never from the
request) and filters by it. Write functions commit on success and roll back before raising.
Lists use a fixed number of queries (joins / eager loading / batch inserts), never one per row.
"""

import re
import string
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import exists, func, insert, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.modules.institutions.enums import MembershipStatus
from app.modules.institutions.models import InstitutionMembership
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

PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")  # E.164
MAX_BODY_LENGTH = 1600  # about ten SMS segments
PREVIEW_LENGTH = 120
MAX_BULK_ROWS = 200
STOP_KEYWORDS = frozenset({"stop", "stopall", "unsubscribe"})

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
    message = "No conversation found for this phone number."


# --------------------------------------------------------------------------- helpers


@contextmanager
def _write(db: Session) -> Iterator[None]:
    """Commit on success, roll back before re-raising on any failure."""
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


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
    is used whatever the group size. SMS delivery itself is done later by the integration:
    the messages stay PENDING.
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
    db: Session, provider_message_id: str, status: DeliveryStatus, error: str | None = None
) -> Message:
    """Apply an Africa's Talking delivery report. Idempotent and safe against reordering.

    Only PENDING -> SENT/DELIVERED/FAILED and SENT -> DELIVERED/FAILED are applied; any other
    report is a no-op. Broadcast counters change by the difference of contributions, so they
    always equal the sum over the broadcast's messages.
    """
    with _write(db):
        message = db.scalars(
            select(Message)
            .where(Message.provider_message_id == provider_message_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
            .with_for_update()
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


# --------------------------------------------------------------------------- inbound


def _is_stop_request(body: str) -> bool:
    normalised = body.strip().casefold().rstrip(string.punctuation + string.whitespace)
    return normalised in STOP_KEYWORDS


def record_inbound_message(
    db: Session, phone: str, body: str, provider_message_id: str | None = None
) -> tuple[Conversation, Message]:
    """Store an inbound SMS in the right conversation (used by the future webhook).

    The conversation is the one of the group of the most recent outbound message sent to the
    phone. Fallback: the group of the most recent active membership of the phone. Otherwise
    nothing is stored. The conversation status is never changed here. A STOP body opts the
    contact out. At most five statements are used, whatever the history size.
    """
    body = (body or "").strip()
    if not body:
        raise InvalidInputError("Message body must not be blank.")
    if not PHONE_PATTERN.match(phone or ""):
        raise NoConversationForPhoneError()

    with _write(db):
        conversation_id = db.scalar(
            select(Message.conversation_id)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .join(Contact, Contact.id == Conversation.contact_id)
            .where(Contact.phone == phone, Message.direction == MessageDirection.OUTBOUND)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )

        if conversation_id is None:
            membership = db.execute(
                select(GroupMember.group_id, Contact.id, Contact.institution_id)
                .join(Contact, Contact.id == GroupMember.contact_id)
                .where(Contact.phone == phone, GroupMember.is_active.is_(True))
                .order_by(GroupMember.joined_at.desc(), GroupMember.id.desc())
                .limit(1)
            ).first()
            if membership is None:
                raise NoConversationForPhoneError()
            group_id, contact_id, institution_id = membership
            conversation_id = _get_or_create_conversations(
                db, institution_id, group_id, [contact_id]
            )[contact_id]

        conversation = db.scalars(
            select(Conversation).where(Conversation.id == conversation_id).with_for_update()
        ).one()
        contact = db.get(Contact, conversation.contact_id)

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

        if contact is not None and contact.opted_out_at is None and _is_stop_request(body):
            contact.opted_out_at = now
        db.flush()
    return conversation, message
