"""Python enums for the users module.

Stored as VARCHAR in the database (native_enum=False) to avoid
Postgres ALTER TYPE migrations when values change in the future.
"""

import enum


class VerificationStatus(str, enum.Enum):
    PENDING = "pending"
    USED = "used"
    INACTIVE = "inactive"
