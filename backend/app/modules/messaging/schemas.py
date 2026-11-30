"""Pydantic schemas for the messaging module."""

import uuid
from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict

from app.core.pagination import PageInfo
from app.modules.messaging.enums import (
    ConversationStatus,
    DeliveryStatus,
    GroupStatus,
    MessageDirection,
    SenderType,
)

T = TypeVar("T")


# --------------------------------------------------------------------------- envelopes


class DataResponse(BaseModel, Generic[T]):
    """Standard envelope carrying one `data` object."""

    success: bool
    message: str
    local: str
    data: T | None = None


class ListResponse(BaseModel, Generic[T]):
    """Standard envelope carrying one page of `data`."""

    success: bool
    message: str
    local: str
    data: list[T] | None = None
    pagination: PageInfo | None = None


class Envelope(BaseModel):
    """Standard envelope without payload."""

    success: bool
    message: str
    local: str


# --------------------------------------------------------------------------- requests


class GroupCreateRequest(BaseModel):
    name: str
    description: str | None = None


class GroupUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None


class ContactCreateRequest(BaseModel):
    phone: str
    full_name: str | None = None
    notes: str | None = None


class ContactUpdateRequest(BaseModel):
    """Only fields present in the payload are applied (`model_fields_set`).

    `opted_out_at` accepts only null, which clears an opt-out.
    """

    full_name: str | None = None
    notes: str | None = None
    is_active: bool | None = None
    opted_out_at: None = None


class ContactBulkRow(BaseModel):
    phone: str
    full_name: str | None = None
    notes: str | None = None


class ContactBulkRequest(BaseModel):
    rows: list[ContactBulkRow]
    group_id: str | None = None


class AddMembersRequest(BaseModel):
    contact_ids: list[str]


class BroadcastCreateRequest(BaseModel):
    group_id: str
    body: str


class ReplyRequest(BaseModel):
    body: str


class DeviceReplyRequest(BaseModel):
    """Reply typed on a virtual phone.

    No Pydantic constraints on purpose: a blank or over-long body, or an unknown
    sender address, must come back as `success: false` in the Envelope (Requirement 7.6),
    not as a bare 422. `prepare_device_reply` validates both through `_clean_body`
    and the sender address lookup.
    """

    sender_address: str
    body: str


class ConversationStatusRequest(BaseModel):
    status: ConversationStatus


class AssignRequest(BaseModel):
    assigned_user_id: str | None = None


# --------------------------------------------------------------------------- responses


class GroupResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    status: GroupStatus
    member_count: int | None = None
    created_at: datetime


class ContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone: str
    full_name: str | None = None
    notes: str | None = None
    is_active: bool
    opted_out_at: datetime | None = None
    created_at: datetime


class ContactBulkResult(BaseModel):
    """Outcome of one row of a bulk contact request, in request order."""

    index: int
    status: Literal["created", "duplicate", "invalid"]
    contact_id: uuid.UUID | None = None
    message: str | None = None


class GroupMemberResponse(BaseModel):
    contact: ContactResponse
    is_active: bool
    joined_at: datetime


class MessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    direction: MessageDirection
    sender_type: SenderType
    sender_user_id: uuid.UUID | None = None
    # Derived at response time, never stored: operator name, "Kiola" for the AI, or the contact.
    sender_name: str
    # The conversation's contact (the recipient of outbound messages, the sender of inbound ones).
    contact_name: str | None = None
    contact_phone: str
    body: str
    broadcast_id: uuid.UUID | None = None
    provider_message_id: str | None = None
    delivery_status: DeliveryStatus | None = None
    error: str | None = None
    created_at: datetime


class ConversationResponse(BaseModel):
    id: uuid.UUID
    status: ConversationStatus
    group_id: uuid.UUID
    group_name: str
    contact: ContactResponse
    assigned_user_id: uuid.UUID | None = None
    last_message_at: datetime
    last_message_preview: str | None = None
    # Why the AI escalated the conversation to a person (null when it did not).
    escalation_note: str | None = None


class ConversationDetail(ConversationResponse):
    assigned_user_name: str | None = None
    messages: list[MessageResponse]


class BroadcastResponse(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    group_name: str
    body: str
    sent_by: uuid.UUID
    sender_name: str
    recipient_count: int
    sent_count: int
    delivered_count: int
    failed_count: int
    created_at: datetime


class BroadcastDetailResponse(BaseModel):
    """Broadcast plus one page of its recipient messages."""

    success: bool
    message: str
    local: str
    data: BroadcastResponse | None = None
    messages: list[MessageResponse] | None = None
    pagination: PageInfo | None = None


class DeviceInfo(BaseModel):
    """A virtual phone and the Test Kit contact it is bound to."""

    id: str
    contact_name: str | None = None
    phone: str


class TestKitData(BaseModel):
    """Result of ensuring the Test Kit for one institution."""

    group_test_id: uuid.UUID
    group_test_2_id: uuid.UUID
    devices: list[DeviceInfo]


class DeviceMessage(BaseModel):
    """A message as shown on a virtual phone."""

    id: uuid.UUID
    direction: MessageDirection
    body: str
    created_at: datetime


class DeviceThread(BaseModel):
    """One conversation (contact and group) as seen on a virtual phone."""

    conversation_id: uuid.UUID
    group_name: str
    sender_address: str
    messages: list[DeviceMessage]


class DeviceViewData(BaseModel):
    device: DeviceInfo
    threads: list[DeviceThread]


GroupDetailResponse = DataResponse[GroupResponse]
GroupListResponse = ListResponse[GroupResponse]
GroupMemberListResponse = ListResponse[GroupMemberResponse]
ContactDetailResponse = DataResponse[ContactResponse]
ContactListResponse = ListResponse[ContactResponse]
ContactBulkResponse = ListResponse[ContactBulkResult]
BroadcastDataResponse = DataResponse[BroadcastResponse]
BroadcastListResponse = ListResponse[BroadcastResponse]
ConversationListResponse = ListResponse[ConversationResponse]
ConversationDetailResponse = DataResponse[ConversationDetail]
ConversationStatusResponse = DataResponse[ConversationResponse]
MessageDetailResponse = DataResponse[MessageResponse]
MessageListResponse = ListResponse[MessageResponse]
TestKitResponse = DataResponse[TestKitData]  # local "test_kit_ensure"
DeviceViewResponse = DataResponse[DeviceViewData]  # local "test_kit_device"
DeviceReplyResponse = DataResponse[DeviceMessage]  # local "test_kit_reply"
