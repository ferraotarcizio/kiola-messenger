"""SQLAlchemy models for the users module."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.users.enums import VerificationStatus

if TYPE_CHECKING:
    from app.modules.admin.models import Admin
    from app.modules.institutions.models import InstitutionMembership


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A registered platform user (institution admin or operator)."""

    __tablename__ = "users"
    __table_args__ = (
        # Trigram GIN index: speeds up case-insensitive "contains" search (ILIKE '%name%').
        Index(
            "ix_users_full_name_trgm",
            "full_name",
            postgresql_using="gin",
            postgresql_ops={"full_name": "gin_trgm_ops"},
        ),
    )

    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contact: Mapped[str | None] = mapped_column(String(30), nullable=True)

    memberships: Mapped[list["InstitutionMembership"]] = relationship(back_populates="user")
    admin: Mapped["Admin | None"] = relationship(back_populates="user")


class Verification(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """A one-time email verification code request."""

    __tablename__ = "verifications"

    email: Mapped[str] = mapped_column(String(255), nullable=False)
    verification_code_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False, length=20),
        default=VerificationStatus.PENDING,
        nullable=False,
    )
    valid_till: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
