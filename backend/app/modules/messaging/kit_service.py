"""Test Kit service: fictitious groups, contacts and virtual phones of one institution.

The Test Kit is two groups ("Group Test 1" and "Group Test 2") and three fictitious contacts
("Test 1" to "Test 3"). Each group owns a sender address, so a reply typed on a virtual phone
is routed by the pair (sender number, recipient number).

This module is named `kit_service` (no `test_` prefix) so that pytest never collects it.
"""

import json
import uuid
from dataclasses import dataclass
from typing import Any, ClassVar, NamedTuple

import anyio.from_thread
import httpx
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.integrations.multi_providers.signature import SIGNATURE_HEADER, sign_body
from app.integrations.multi_providers.virtual import new_message_id
from app.modules.messaging.enums import DeliveryStatus, GroupStatus, MessageDirection
from app.modules.messaging.models import Contact, Conversation, Group, GroupMember, Message
from app.modules.messaging.schemas import DeviceInfo, DeviceMessage, DeviceThread, DeviceViewData
from app.modules.messaging.service import (
    ContactNotFoundError,
    InvalidDeviceError,
    TestKitError,
    UnknownSenderAddressError,
    _clean_body,
    _write,
    format_sender_address,
    validate_sender_address,
)

# Group names of the kit. Matching against existing groups ignores case.
KIT_GROUPS = ("Group Test 1", "Group Test 2")

# Device id -> (contact name, fictitious phone). The +9990 range never overlaps the +9991
# range used for group sender addresses.
KIT_DEVICES = {
    "001": ("Test 1", "+99900000001"),
    "002": ("Test 2", "+99900000002"),
    "003": ("Test 3", "+99900000003"),
}

# Group name -> device ids that are active members of the group.
KIT_MEMBERS = {"Group Test 1": ("001", "002", "003"), "Group Test 2": ("001",)}

_KIT_GROUPS_LOWER = tuple(name.lower() for name in KIT_GROUPS)

# Messages shown per thread on a virtual phone.
DEVICE_THREAD_LIMIT = 50

# Host of the in-process call to the Virtual inbound webhook.
IN_PROCESS_BASE_URL = "http://kiola.internal"


def virtual_inbound_path(institution_id: uuid.UUID) -> str:
    """Path of the Virtual inbound webhook of one institution (mounted outside /api/v1)."""
    return f"/webhooks/sms/virtual/{institution_id}/inbound"


@dataclass(frozen=True)
class KitGroup:
    """A kit group, as plain values (safe to read after the commit)."""

    id: uuid.UUID
    name: str
    sender_address: str


@dataclass(frozen=True)
class KitDevice:
    """A virtual phone and the contact it is bound to."""

    id: str
    contact_name: str | None
    phone: str


@dataclass(frozen=True)
class TestKit:
    """Result of `ensure_test_kit`."""

    __test__: ClassVar[bool] = False  # not a pytest test class, despite the "Test" prefix

    group_test: KitGroup
    group_test_2: KitGroup
    devices: list[KitDevice]


class _KitConflictError(Exception):
    """A concurrent request created a kit row first. Handled like an IntegrityError."""


def _kit_contact_id(institution_id: uuid.UUID, device_id: str):
    """Scalar subquery: the id of the contact bound to a device in one institution.

    A contact with the kit phone wins. Otherwise a contact with the kit name (ignoring case)
    is adopted and keeps its own phone. The order is total, so the choice is deterministic.
    """
    name, phone = KIT_DEVICES[device_id]
    return (
        select(Contact.id)
        .where(
            Contact.institution_id == institution_id,
            or_(Contact.phone == phone, func.lower(Contact.full_name) == name.lower()),
        )
        .order_by((Contact.phone == phone).desc(), Contact.created_at, Contact.id)
        .limit(1)
        # Never correlate to an enclosing query that also reads `contacts` (the device queries).
        .correlate(None)
        .scalar_subquery()
    )


def ensure_test_kit(db: Session, institution_id: uuid.UUID, user_id: uuid.UUID) -> TestKit:
    """Create (or adopt) the Test Kit of one institution. Idempotent.

    Concurrent calls for one institution are serialised by an advisory lock. The Groups and
    Contacts routes take no such lock, so after a uniqueness conflict the whole block is rolled
    back and retried once (the retry adopts the winner's rows). A second conflict raises
    `TestKitError`. Any other error, such as an invalid stored sender address, is not retried.
    """
    for attempt in (1, 2):
        try:
            with _write(db):
                return _prepare_test_kit(db, institution_id, user_id)
        except (IntegrityError, _KitConflictError):
            if attempt == 2:
                raise TestKitError() from None
    raise TestKitError()  # pragma: no cover - the loop always returns or raises


def _prepare_test_kit(db: Session, institution_id: uuid.UUID, user_id: uuid.UUID) -> TestKit:
    """The body of `ensure_test_kit`: one transaction, a constant number of statements."""
    # 1. Serialise concurrent calls for this institution until commit or rollback.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:key AS text), 0))"),
        {"key": f"test_kit:{institution_id}"},
    )

    # 2. Adopt or create the groups (one query).
    existing_groups = db.scalars(
        select(Group).where(
            Group.institution_id == institution_id,
            func.lower(Group.name).in_(_KIT_GROUPS_LOWER),
        )
    ).all()
    by_lower_name = {group.name.lower(): group for group in existing_groups}
    adopted_ids = {group.id for group in existing_groups}

    groups: dict[str, Group] = {}
    for name in KIT_GROUPS:
        group = by_lower_name.get(name.lower())
        if group is None:
            group = Group(
                id=uuid.uuid4(),
                institution_id=institution_id,
                name=name,
                status=GroupStatus.ACTIVE,
                created_by=user_id,
            )
            db.add(group)
        elif group.status != GroupStatus.ACTIVE:
            group.status = GroupStatus.ACTIVE
        groups[name] = group

    # 3. Adopt or create the contacts. One statement resolves the three device contacts.
    resolved = db.execute(
        select(*[_kit_contact_id(institution_id, device_id) for device_id in KIT_DEVICES])
    ).one()
    found_ids = {contact_id for contact_id in resolved if contact_id is not None}
    existing_contacts = (
        db.scalars(
            select(Contact).where(
                Contact.institution_id == institution_id, Contact.id.in_(found_ids)
            )
        ).all()
        if found_ids
        else []
    )
    contacts_by_id = {contact.id: contact for contact in existing_contacts}

    device_contact_id: dict[str, uuid.UUID] = {}
    devices: list[KitDevice] = []
    to_insert: list[str] = []
    for device_id, contact_id in zip(KIT_DEVICES, resolved, strict=True):
        name, phone = KIT_DEVICES[device_id]
        if contact_id is None:
            to_insert.append(device_id)
            continue
        contact = contacts_by_id[contact_id]
        contact.is_active = True
        contact.opted_out_at = None  # lets the demo be repeated after a STOP
        if not (contact.full_name or "").strip():
            contact.full_name = name
        device_contact_id[device_id] = contact.id
        devices.append(KitDevice(id=device_id, contact_name=contact.full_name, phone=contact.phone))

    if to_insert:
        created = {
            phone: contact_id
            for contact_id, phone in db.execute(
                pg_insert(Contact)
                .values(
                    [
                        {
                            "id": uuid.uuid4(),
                            "institution_id": institution_id,
                            "phone": KIT_DEVICES[device_id][1],
                            "full_name": KIT_DEVICES[device_id][0],
                            "is_active": True,
                            "created_by": user_id,
                        }
                        for device_id in to_insert
                    ]
                )
                .on_conflict_do_nothing(constraint="uq_contacts_institution_phone")
                .returning(Contact.id, Contact.phone)
            ).all()
        }
        for device_id in to_insert:
            name, phone = KIT_DEVICES[device_id]
            if phone not in created:
                # A concurrent request took the phone first: roll back and adopt it on retry.
                raise _KitConflictError()
            device_contact_id[device_id] = created[phone]
            devices.append(KitDevice(id=device_id, contact_name=name, phone=phone))
    devices.sort(key=lambda device: device.id)  # same order as KIT_DEVICES

    # 4. Sender addresses: keep (and validate) an adopted one, allocate the missing ones.
    for group in groups.values():
        if group.id in adopted_ids and group.sender_address is not None:
            validate_sender_address(group.sender_address)
    unaddressed = [group for group in groups.values() if group.sender_address is None]
    if unaddressed:
        numbers = sorted(
            db.scalars(
                text("SELECT nextval('group_sender_address_seq') FROM generate_series(1, :n)"),
                {"n": len(unaddressed)},
            ).all()
        )
        for group, number in zip(unaddressed, numbers, strict=True):
            group.sender_address = format_sender_address(number)

    # Persist groups and contact changes before the memberships reference them.
    db.flush()

    # 5. Upsert the memberships. Other members of the groups are not touched.
    pairs = {
        (groups[group_name].id, device_contact_id[device_id])
        for group_name, device_ids in KIT_MEMBERS.items()
        for device_id in device_ids
    }
    db.execute(
        pg_insert(GroupMember)
        .values(
            [
                {"id": uuid.uuid4(), "group_id": group_id, "contact_id": contact_id}
                for group_id, contact_id in sorted(pairs)
            ]
        )
        .on_conflict_do_update(
            constraint="uq_group_members_group_contact", set_={"is_active": True}
        )
    )

    # 6. Build the result from plain values, because the commit expires the ORM objects.
    first, second = (groups[name] for name in KIT_GROUPS)
    return TestKit(
        group_test=KitGroup(first.id, first.name, first.sender_address),
        group_test_2=KitGroup(second.id, second.name, second.sender_address),
        devices=devices,
    )


# ----------------------------------------------------------------------------- virtual phones


def _check_device(device_id: str) -> None:
    """Raise InvalidDeviceError unless the id is one of the kit devices (001 to 003)."""
    if not isinstance(device_id, str) or device_id not in KIT_DEVICES:
        raise InvalidDeviceError()


def get_device_view(db: Session, institution_id: uuid.UUID, device_id: str) -> DeviceViewData:
    """The threads of one virtual phone, in one joined query.

    One thread per conversation of the device contact, for groups that have a sender address.
    A thread holds its latest 50 messages (oldest first): every inbound message and the
    outbound messages in DELIVERED, because the phone shows only what the Virtual provider accepted.
    The query is scoped to the caller's institution. An unknown device id raises
    InvalidDeviceError before any query. When the kit contact has no conversation yet, the
    view is empty and the device comes from the kit constants.
    """
    _check_device(device_id)

    # Conversations of the device contact. It also limits the window function below to those
    # conversations, so the ranking never scans the messages of other contacts or institutions.
    thread_ids = (
        select(Conversation.id)
        .where(
            Conversation.institution_id == institution_id,
            Conversation.contact_id == _kit_contact_id(institution_id, device_id),
        )
        .correlate(None)
    )
    ranked = (
        select(
            Message.id,
            Message.conversation_id,
            Message.direction,
            Message.body,
            Message.created_at,
            func.row_number()
            .over(
                partition_by=Message.conversation_id,
                order_by=(Message.created_at.desc(), Message.id.desc()),
            )
            .label("rn"),
        )
        .where(
            Message.conversation_id.in_(thread_ids),
            or_(
                Message.direction == MessageDirection.INBOUND,
                Message.delivery_status == DeliveryStatus.DELIVERED,
            ),
        )
        .subquery()
    )
    stmt = (
        select(
            Conversation.id.label("conversation_id"),
            Group.name.label("group_name"),
            Group.sender_address.label("sender_address"),
            Contact.full_name.label("contact_name"),
            Contact.phone.label("contact_phone"),
            ranked.c.id.label("message_id"),
            ranked.c.direction.label("direction"),
            ranked.c.body.label("body"),
            ranked.c.created_at.label("created_at"),
        )
        .join(Contact, Contact.id == Conversation.contact_id)
        .join(Group, Group.id == Conversation.group_id)
        .outerjoin(
            ranked,
            and_(ranked.c.conversation_id == Conversation.id, ranked.c.rn <= DEVICE_THREAD_LIMIT),
        )
        .where(
            Conversation.institution_id == institution_id,
            Conversation.contact_id == _kit_contact_id(institution_id, device_id),
            Group.sender_address.is_not(None),
        )
        .order_by(
            Conversation.last_message_at.desc(),
            Conversation.id,
            ranked.c.created_at,
            ranked.c.id,
        )
    )
    rows = db.execute(stmt).all()

    # Group the flat rows into threads in one pass. The row order keeps the threads sorted by
    # recent activity and the messages oldest first.
    name, phone = KIT_DEVICES[device_id]
    device = DeviceInfo(id=device_id, contact_name=name, phone=phone)
    threads: dict[uuid.UUID, DeviceThread] = {}
    for row in rows:
        thread = threads.get(row.conversation_id)
        if thread is None:
            thread = DeviceThread(
                conversation_id=row.conversation_id,
                group_name=row.group_name,
                sender_address=row.sender_address,
                messages=[],
            )
            threads[row.conversation_id] = thread
            device = DeviceInfo(
                id=device_id, contact_name=row.contact_name, phone=row.contact_phone
            )
        if row.message_id is not None:
            thread.messages.append(
                DeviceMessage(
                    id=row.message_id,
                    direction=row.direction,
                    body=row.body,
                    created_at=row.created_at,
                )
            )
    return DeviceViewData(device=device, threads=list(threads.values()))


class PreparedReply(NamedTuple):
    """A reply typed on a virtual phone, ready to be posted to the inbound webhook."""

    phone: str  # device contact phone, the webhook `from`
    to: str  # sender address of the group, the webhook `to`
    body: str  # cleaned body
    message_id: str  # new Virtual provider message id ("VG" + 32 hex), the webhook `message_id`
    raw: bytes  # raw JSON body of the webhook request, exactly the bytes that are signed
    signature: str  # value of the `X-Kiola-Signature` header for `raw`


def prepare_device_reply(
    db: Session,
    institution_id: uuid.UUID,
    device_id: str,
    sender_address: str,
    body: str,
) -> PreparedReply:
    """Validate a reply typed on a virtual phone and build the signed webhook request.

    Raises, before any query: InvalidDeviceError (device id outside 001 to 003) and
    InvalidInputError (blank or over-long body). Then two queries: the phone of the device
    contact and the sender address, both scoped to the caller's institution. An address that is
    unknown or belongs to another institution raises the same UnknownSenderAddressError, so its
    existence elsewhere is not revealed. A device whose contact does not exist yet (the Test Kit
    was not ensured) raises ContactNotFoundError.

    Signing is the last step: a blank `SMS_WEBHOOK_SIGNING_SECRET` makes `sign_body` raise
    ProviderConfigurationError, which the caller turns into an expected error. Nothing is
    written here. The caller should end the read transaction (`db.rollback()`) before posting.
    """
    _check_device(device_id)
    cleaned = _clean_body(body)
    address = (sender_address or "").strip()

    phone = db.scalar(
        select(Contact.phone).where(
            Contact.institution_id == institution_id,
            Contact.id == _kit_contact_id(institution_id, device_id),
        )
    )
    to = db.scalar(
        select(Group.sender_address).where(
            Group.institution_id == institution_id,
            Group.sender_address == address,
        )
    )
    if phone is None:
        raise ContactNotFoundError()
    if to is None:
        raise UnknownSenderAddressError()

    message_id = new_message_id()
    raw = json.dumps(
        {"from": phone, "to": to, "body": cleaned, "message_id": message_id},
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return PreparedReply(phone, to, cleaned, message_id, raw, sign_body(raw))


async def _post_inbound(
    app: Any, institution_id: uuid.UUID, raw: bytes, signature: str
) -> tuple[int, dict[str, Any]]:
    """Send the signed request to the app through an in-process ASGI transport."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url=IN_PROCESS_BASE_URL) as client:
        response = await client.post(
            virtual_inbound_path(institution_id),
            content=raw,
            headers={SIGNATURE_HEADER: signature, "Content-Type": "application/json"},
        )
    try:
        outcome = response.json()
    except ValueError:
        outcome = {}
    return response.status_code, outcome if isinstance(outcome, dict) else {}


def post_inbound(
    app: Any, institution_id: uuid.UUID, raw: bytes, signature: str
) -> tuple[int, dict[str, Any]]:
    """Call the Virtual inbound webhook of the institution in-process and return (status, envelope).

    Only the TCP hop is skipped: middleware, routing, signature check, parsing and
    `record_inbound_message` run as for any provider. The Virtual route does not consult the
    preferred provider, so the reply is recorded even when a real provider is preferred. Must be
    called from a worker thread of the server (a sync route), because `anyio.from_thread.run`
    hands the coroutine to the server's event loop. A connection or transport failure is not
    caught here.
    """
    return anyio.from_thread.run(_post_inbound, app, institution_id, raw, signature)


def get_recorded_reply(
    db: Session,
    institution_id: uuid.UUID,
    message_id: str,
    to: str,
    phone: str,
) -> DeviceMessage | None:
    """Landing check: the inbound message `message_id`, if it is where the reply should be.

    One joined query. The message must be INBOUND, in a conversation of the caller's
    institution, whose group has the sender address `to` and whose contact has the phone
    `phone`. Anything else returns None, so a reply that landed elsewhere is reported as not
    recorded. This is a second guard next to the webhook's own address resolution.
    """
    row = db.execute(
        select(Message.id, Message.direction, Message.body, Message.created_at)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(Group, Group.id == Conversation.group_id)
        .join(Contact, Contact.id == Conversation.contact_id)
        .where(
            Message.direction == MessageDirection.INBOUND,
            Message.provider_message_id == message_id,
            Conversation.institution_id == institution_id,
            Group.sender_address == to,
            Contact.phone == phone,
        )
        .limit(1)
    ).first()
    if row is None:
        return None
    return DeviceMessage(
        id=row.id, direction=row.direction, body=row.body, created_at=row.created_at
    )
