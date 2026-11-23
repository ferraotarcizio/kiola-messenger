"""Python enums for the providers module.

Stored as VARCHAR in the database (native_enum=False). SQLAlchemy persists the member
NAME (e.g. 'TWILIO'), so raw SQL conditions must use upper case.

The Virtual provider is implicit (no database row), so it is not a member of this enum.
"""

import enum


class ProviderType(str, enum.Enum):
    TWILIO = "twilio"
    VONAGE = "vonage"
    INFOBIP = "infobip"
    TELNYX = "telnyx"
