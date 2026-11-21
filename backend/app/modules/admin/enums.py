"""Python enums for the admin module.

Stored as VARCHAR in the database (native_enum=False) to avoid
Postgres ALTER TYPE migrations when values change in the future.
"""

import enum


class AdminRole(str, enum.Enum):
    ADMIN_MAJOR = "admin_major"


class AdminStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
