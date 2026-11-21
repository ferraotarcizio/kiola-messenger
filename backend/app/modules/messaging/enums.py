"""Python enums for the messaging module.

Stored as VARCHAR in the database (native_enum=False). SQLAlchemy persists the member
NAME (e.g. 'ACTIVE'), so raw SQL conditions must use upper case.
"""

import enum


class GroupStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class ConversationStatus(str, enum.Enum):
    SOLVED = "solved"
    UNSOLVED = "unsolved"


class MessageDirection(str, enum.Enum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class SenderType(str, enum.Enum):
    CONTACT = "contact"
    PERSON = "person"
    AI = "ai"


class DeliveryStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
