"""API routes for the messaging module (prefix `/messaging`).

All routes are for institution Members (`admin` or `operator`). The institution id and the
user id come from the JWT only, never from the request.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.jwt import CallerIdentity, get_member_identity
from app.core.pagination import PaginationParams, pagination_params
from app.db.session import get_db
from app.modules.messaging import service
from app.modules.messaging.enums import (
    ConversationStatus,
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
from app.modules.messaging.schemas import (
    AddMembersRequest,
    AssignRequest,
    BroadcastCreateRequest,
    BroadcastDataResponse,
    BroadcastDetailResponse,
    BroadcastListResponse,
    BroadcastResponse,
    ContactBulkRequest,
    ContactBulkResponse,
    ContactBulkResult,
    ContactCreateRequest,
    ContactDetailResponse,
    ContactListResponse,
    ContactResponse,
    ContactUpdateRequest,
    ConversationDetail,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    ConversationStatusRequest,
    ConversationStatusResponse,
    Envelope,
    GroupCreateRequest,
    GroupDetailResponse,
    GroupListResponse,
    GroupMemberListResponse,
    GroupMemberResponse,
    GroupResponse,
    GroupUpdateRequest,
    MessageDetailResponse,
    MessageListResponse,
    MessageResponse,
    ReplyRequest,
)

router = APIRouter(prefix="/messaging", tags=["messaging"])

AI_SENDER_NAME = "Kiola"


def _error_message(exc: Exception) -> str:
    """Expected business errors keep their message; anything else uses the generic envelope."""
    if isinstance(exc, service.MessagingError):
        return exc.message
    return f"Something went wrong: {exc}"


# --------------------------------------------------------------------------- mappers


def _group_response(group: Group, member_count: int | None = None) -> GroupResponse:
    return GroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        status=group.status,
        member_count=member_count,
        created_at=group.created_at,
    )


def _contact_response(contact: Contact) -> ContactResponse:
    return ContactResponse.model_validate(contact)


def _sender_name(message: Message, contact: Contact | None = None) -> str:
    """Derive the display name of a message sender. Never stored in the database."""
    if message.sender_type is SenderType.PERSON:
        return message.sender_user.full_name if message.sender_user else ""
    if message.sender_type is SenderType.AI:
        return AI_SENDER_NAME
    contact = contact or message.conversation.contact
    return contact.full_name or contact.phone


def _message_response(message: Message, contact: Contact | None = None) -> MessageResponse:
    contact = contact or message.conversation.contact
    return MessageResponse(
        id=message.id,
        conversation_id=message.conversation_id,
        direction=message.direction,
        sender_type=message.sender_type,
        sender_user_id=message.sender_user_id,
        sender_name=_sender_name(message, contact),
        contact_name=contact.full_name,
        contact_phone=contact.phone,
        body=message.body,
        broadcast_id=message.broadcast_id,
        provider_message_id=message.provider_message_id,
        delivery_status=message.delivery_status,
        error=message.error,
        created_at=message.created_at,
    )


def _conversation_response(
    conversation: Conversation, preview: str | None = None
) -> ConversationResponse:
    return ConversationResponse(
        id=conversation.id,
        status=conversation.status,
        group_id=conversation.group_id,
        group_name=conversation.group.name,
        contact=_contact_response(conversation.contact),
        assigned_user_id=conversation.assigned_user_id,
        last_message_at=conversation.last_message_at,
        last_message_preview=preview,
        escalation_note=conversation.escalation_note,
    )


def _broadcast_response(broadcast: Broadcast) -> BroadcastResponse:
    return BroadcastResponse(
        id=broadcast.id,
        group_id=broadcast.group_id,
        group_name=broadcast.group.name,
        body=broadcast.body,
        sent_by=broadcast.sent_by,
        sender_name=broadcast.sender.full_name,
        recipient_count=broadcast.recipient_count,
        sent_count=broadcast.sent_count,
        delivered_count=broadcast.delivered_count,
        failed_count=broadcast.failed_count,
        created_at=broadcast.created_at,
    )


def _bulk_message(results: list[dict]) -> str:
    """Readable summary of a bulk contact request, e.g. "Contact already exists."."""
    created = sum(1 for r in results if r["status"] == "created")
    duplicate = sum(1 for r in results if r["status"] == "duplicate")
    invalid = sum(1 for r in results if r["status"] == "invalid")

    parts = []
    if created:
        parts.append(f"{created} contact{'s' if created != 1 else ''} created.")
    if duplicate:
        parts.append(
            "Contact already exists." if duplicate == 1 else f"{duplicate} contacts already exist."
        )
    if invalid:
        parts.append(f"{invalid} contact{' is' if invalid == 1 else 's are'} invalid.")
    return " ".join(parts)


def _member_response(member: GroupMember) -> GroupMemberResponse:
    return GroupMemberResponse(
        contact=_contact_response(member.contact),
        is_active=member.is_active,
        joined_at=member.joined_at,
    )


# --------------------------------------------------------------------------- groups


@router.post("/groups", response_model=GroupDetailResponse)
def create_group(
    payload: GroupCreateRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> GroupDetailResponse:
    """Create an active group in the caller's institution."""
    local = "group_create"
    try:
        group = service.create_group(
            db, identity.institution_id, identity.user_id, payload.name, payload.description
        )
        return GroupDetailResponse(
            success=True,
            message="Group created successfully!",
            local=local,
            data=_group_response(group),
        )
    except Exception as exc:
        return GroupDetailResponse(success=False, message=_error_message(exc), local=local)


@router.get("/groups", response_model=GroupListResponse)
def list_groups(
    group_status: GroupStatus | None = Query(None, alias="status"),
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> GroupListResponse:
    """List one page of groups with their active member count."""
    local = "group_list"
    try:
        rows, pagination = service.list_groups(db, identity.institution_id, params, group_status)
        return GroupListResponse(
            success=True,
            message="Groups retrieved successfully!",
            local=local,
            data=[_group_response(group, count) for group, count in rows],
            pagination=pagination,
        )
    except Exception as exc:
        return GroupListResponse(success=False, message=_error_message(exc), local=local)


@router.get("/groups/{group_id}", response_model=GroupDetailResponse)
def get_group(
    group_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> GroupDetailResponse:
    """Return one group of the caller's institution."""
    local = "group_detail"
    try:
        group = service.get_group(db, identity.institution_id, group_id)
        return GroupDetailResponse(
            success=True,
            message="Group retrieved successfully!",
            local=local,
            data=_group_response(group),
        )
    except Exception as exc:
        return GroupDetailResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/groups/{group_id}", response_model=GroupDetailResponse)
def update_group(
    group_id: str,
    payload: GroupUpdateRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> GroupDetailResponse:
    """Update the name and/or description of a group."""
    local = "group_update"
    try:
        group = service.update_group(
            db, identity.institution_id, group_id, payload.model_dump(exclude_unset=True)
        )
        return GroupDetailResponse(
            success=True,
            message="Group updated successfully!",
            local=local,
            data=_group_response(group),
        )
    except Exception as exc:
        return GroupDetailResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/groups/{group_id}/deactivate", response_model=GroupDetailResponse)
def deactivate_group(
    group_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> GroupDetailResponse:
    """Deactivate an active group (groups are never deleted)."""
    local = "group_deactivate"
    try:
        group = service.deactivate_group(db, identity.institution_id, group_id)
        return GroupDetailResponse(
            success=True,
            message="Group deactivated successfully!",
            local=local,
            data=_group_response(group),
        )
    except Exception as exc:
        return GroupDetailResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/groups/{group_id}/reactivate", response_model=GroupDetailResponse)
def reactivate_group(
    group_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> GroupDetailResponse:
    """Reactivate an inactive group."""
    local = "group_reactivate"
    try:
        group = service.reactivate_group(db, identity.institution_id, group_id)
        return GroupDetailResponse(
            success=True,
            message="Group reactivated successfully!",
            local=local,
            data=_group_response(group),
        )
    except Exception as exc:
        return GroupDetailResponse(success=False, message=_error_message(exc), local=local)


# --------------------------------------------------------------------------- group members


@router.post("/groups/{group_id}/members", response_model=Envelope)
def add_group_members(
    group_id: str,
    payload: AddMembersRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> Envelope:
    """Add contacts to a group (all or nothing)."""
    local = "group_member_add"
    try:
        count = service.add_group_members(
            db, identity.institution_id, group_id, payload.contact_ids
        )
        return Envelope(success=True, message=f"{count} member(s) added successfully!", local=local)
    except Exception as exc:
        return Envelope(success=False, message=_error_message(exc), local=local)


@router.get("/groups/{group_id}/members", response_model=GroupMemberListResponse)
def list_group_members(
    group_id: str,
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> GroupMemberListResponse:
    """List one page of the contacts of a group with their membership status."""
    local = "group_member_list"
    try:
        members, pagination = service.list_group_members(
            db, identity.institution_id, group_id, params
        )
        return GroupMemberListResponse(
            success=True,
            message="Members retrieved successfully!",
            local=local,
            data=[_member_response(member) for member in members],
            pagination=pagination,
        )
    except Exception as exc:
        return GroupMemberListResponse(success=False, message=_error_message(exc), local=local)


@router.delete("/groups/{group_id}/members/{contact_id}", response_model=Envelope)
def remove_group_member(
    group_id: str,
    contact_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> Envelope:
    """Deactivate a membership. The conversation history is kept."""
    local = "group_member_remove"
    try:
        service.remove_group_member(db, identity.institution_id, group_id, contact_id)
        return Envelope(success=True, message="Member removed successfully!", local=local)
    except Exception as exc:
        return Envelope(success=False, message=_error_message(exc), local=local)


# --------------------------------------------------------------------------- contacts


@router.post("/contacts", response_model=ContactDetailResponse)
def create_contact(
    payload: ContactCreateRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ContactDetailResponse:
    """Create a contact (E.164 phone, unique per institution)."""
    local = "contact_create"
    try:
        contact = service.create_contact(
            db,
            identity.institution_id,
            identity.user_id,
            payload.phone,
            payload.full_name,
            payload.notes,
        )
        return ContactDetailResponse(
            success=True,
            message="Contact created successfully!",
            local=local,
            data=_contact_response(contact),
        )
    except Exception as exc:
        return ContactDetailResponse(success=False, message=_error_message(exc), local=local)


@router.post("/contacts/bulk", response_model=ContactBulkResponse)
def create_contacts_bulk(
    payload: ContactBulkRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ContactBulkResponse:
    """Create many contacts (up to 200) and optionally add them to an active group."""
    local = "contact_bulk_create"
    try:
        results = service.create_contacts_bulk(
            db,
            identity.institution_id,
            identity.user_id,
            [row.model_dump() for row in payload.rows],
            payload.group_id,
        )
        return ContactBulkResponse(
            success=True,
            message=_bulk_message(results),
            local=local,
            data=[ContactBulkResult(**result) for result in results],
        )
    except Exception as exc:
        return ContactBulkResponse(success=False, message=_error_message(exc), local=local)


@router.get("/contacts", response_model=ContactListResponse)
def list_contacts(
    group_id: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ContactListResponse:
    """List one page of contacts, optionally filtered by group, status or name/phone."""
    local = "contact_list"
    try:
        contacts, pagination = service.list_contacts(
            db, identity.institution_id, params, group_id, is_active, search
        )
        return ContactListResponse(
            success=True,
            message="Contacts retrieved successfully!",
            local=local,
            data=[_contact_response(contact) for contact in contacts],
            pagination=pagination,
        )
    except Exception as exc:
        return ContactListResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/contacts/{contact_id}", response_model=ContactDetailResponse)
def update_contact(
    contact_id: str,
    payload: ContactUpdateRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ContactDetailResponse:
    """Update a contact. Send `opted_out_at: null` to clear an opt-out."""
    local = "contact_update"
    try:
        contact = service.update_contact(
            db, identity.institution_id, contact_id, payload.model_dump(exclude_unset=True)
        )
        return ContactDetailResponse(
            success=True,
            message="Contact updated successfully!",
            local=local,
            data=_contact_response(contact),
        )
    except Exception as exc:
        return ContactDetailResponse(success=False, message=_error_message(exc), local=local)


# --------------------------------------------------------------------------- broadcasts


@router.post("/broadcasts", response_model=BroadcastDataResponse)
def create_broadcast(
    payload: BroadcastCreateRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> BroadcastDataResponse:
    """Send a message to every eligible member of a group."""
    local = "broadcast_create"
    try:
        broadcast = service.create_broadcast(
            db, identity.institution_id, identity.user_id, payload.group_id, payload.body
        )
        return BroadcastDataResponse(
            success=True,
            message="Broadcast created successfully!",
            local=local,
            data=_broadcast_response(broadcast),
        )
    except Exception as exc:
        return BroadcastDataResponse(success=False, message=_error_message(exc), local=local)


@router.get("/broadcasts", response_model=BroadcastListResponse)
def list_broadcasts(
    group_id: str | None = None,
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> BroadcastListResponse:
    """List one page of broadcasts, newest first, optionally of one group."""
    local = "broadcast_list"
    try:
        broadcasts, pagination = service.list_broadcasts(
            db, identity.institution_id, params, group_id
        )
        return BroadcastListResponse(
            success=True,
            message="Broadcasts retrieved successfully!",
            local=local,
            data=[_broadcast_response(broadcast) for broadcast in broadcasts],
            pagination=pagination,
        )
    except Exception as exc:
        return BroadcastListResponse(success=False, message=_error_message(exc), local=local)


@router.get("/broadcasts/{broadcast_id}", response_model=BroadcastDetailResponse)
def get_broadcast(
    broadcast_id: str,
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> BroadcastDetailResponse:
    """A broadcast with one page of its recipient messages and delivery fields."""
    local = "broadcast_detail"
    try:
        broadcast, messages, pagination = service.get_broadcast(
            db, identity.institution_id, broadcast_id, params
        )
        return BroadcastDetailResponse(
            success=True,
            message="Broadcast retrieved successfully!",
            local=local,
            data=_broadcast_response(broadcast),
            messages=[_message_response(message) for message in messages],
            pagination=pagination,
        )
    except Exception as exc:
        return BroadcastDetailResponse(success=False, message=_error_message(exc), local=local)


# --------------------------------------------------------------------------- conversations


@router.get("/conversations", response_model=ConversationListResponse)
def list_conversations(
    conversation_status: ConversationStatus | None = Query(None, alias="status"),
    group_id: str | None = None,
    assigned_user_id: str | None = None,
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ConversationListResponse:
    """List one page of conversations, newest activity first (e.g. `?status=unsolved`)."""
    local = "conversation_list"
    try:
        rows, pagination = service.list_conversations(
            db, identity.institution_id, params, conversation_status, group_id, assigned_user_id
        )
        return ConversationListResponse(
            success=True,
            message="Conversations retrieved successfully!",
            local=local,
            data=[_conversation_response(conversation, preview) for conversation, preview in rows],
            pagination=pagination,
        )
    except Exception as exc:
        return ConversationListResponse(success=False, message=_error_message(exc), local=local)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    """The whole conversation: contact, group and all messages with their sender names."""
    local = "conversation_detail"
    try:
        conversation = service.get_conversation(db, identity.institution_id, conversation_id)
        messages = conversation.messages
        base = _conversation_response(
            conversation, messages[-1].body[: service.PREVIEW_LENGTH] if messages else None
        )
        detail = ConversationDetail(
            **base.model_dump(),
            assigned_user_name=(
                conversation.assigned_user.full_name if conversation.assigned_user else None
            ),
            messages=[_message_response(message, conversation.contact) for message in messages],
        )
        return ConversationDetailResponse(
            success=True,
            message="Conversation retrieved successfully!",
            local=local,
            data=detail,
        )
    except Exception as exc:
        return ConversationDetailResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/conversations/{conversation_id}/status", response_model=ConversationStatusResponse)
def set_conversation_status(
    conversation_id: str,
    payload: ConversationStatusRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ConversationStatusResponse:
    """Mark a conversation as solved or unsolved."""
    local = "conversation_status"
    try:
        conversation = service.set_conversation_status(
            db, identity.institution_id, conversation_id, payload.status
        )
        return ConversationStatusResponse(
            success=True,
            message="Conversation status updated successfully!",
            local=local,
            data=_conversation_response(conversation),
        )
    except Exception as exc:
        return ConversationStatusResponse(success=False, message=_error_message(exc), local=local)


@router.patch("/conversations/{conversation_id}/assign", response_model=ConversationStatusResponse)
def assign_conversation(
    conversation_id: str,
    payload: AssignRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> ConversationStatusResponse:
    """Assign a conversation to a Member, or clear the assignment with null."""
    local = "conversation_assign"
    try:
        conversation = service.assign_conversation(
            db, identity.institution_id, conversation_id, payload.assigned_user_id
        )
        return ConversationStatusResponse(
            success=True,
            message="Conversation assignment updated successfully!",
            local=local,
            data=_conversation_response(conversation),
        )
    except Exception as exc:
        return ConversationStatusResponse(success=False, message=_error_message(exc), local=local)


@router.post("/conversations/{conversation_id}/messages", response_model=MessageDetailResponse)
def reply_to_conversation(
    conversation_id: str,
    payload: ReplyRequest,
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> MessageDetailResponse:
    """Reply to a citizen as the caller (stored as pending delivery)."""
    local = "message_reply"
    try:
        message = service.reply_to_conversation(
            db, identity.institution_id, identity.user_id, conversation_id, payload.body
        )
        return MessageDetailResponse(
            success=True,
            message="Reply stored successfully!",
            local=local,
            data=_message_response(message),
        )
    except Exception as exc:
        return MessageDetailResponse(success=False, message=_error_message(exc), local=local)


# --------------------------------------------------------------------------- messages


@router.get("/messages", response_model=MessageListResponse)
def list_messages(
    direction: MessageDirection | None = None,
    conversation_id: str | None = None,
    group_id: str | None = None,
    params: PaginationParams = Depends(pagination_params),
    identity: CallerIdentity = Depends(get_member_identity),
    db: Session = Depends(get_db),
) -> MessageListResponse:
    """List one page of messages, newest first (`direction=inbound` is "received")."""
    local = "message_list"
    try:
        messages, pagination = service.list_messages(
            db, identity.institution_id, params, direction, conversation_id, group_id
        )
        return MessageListResponse(
            success=True,
            message="Messages retrieved successfully!",
            local=local,
            data=[_message_response(message) for message in messages],
            pagination=pagination,
        )
    except Exception as exc:
        return MessageListResponse(success=False, message=_error_message(exc), local=local)
