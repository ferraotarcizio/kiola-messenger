"""Python enums for the billing module.

Stored as VARCHAR in the database (native_enum=False) to avoid
Postgres ALTER TYPE migrations when values change in the future.
"""

import enum


class CountryStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
