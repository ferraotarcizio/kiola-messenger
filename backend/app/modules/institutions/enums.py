"""Python enums for the institutions module.

Stored as VARCHAR in the database (native_enum=False) to avoid
Postgres ALTER TYPE migrations when values change in the future.
"""

import enum


class InstitutionType(str, enum.Enum):
    GOVERNMENT = "government"
    NGO = "ngo"
    HEALTHCARE = "healthcare"
    EDUCATION = "education"
    OTHER = "other"


class InstitutionStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class MembershipRole(str, enum.Enum):
    ADMIN = "admin"
    OPERATOR = "operator"


class MembershipStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
