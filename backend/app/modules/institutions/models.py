"""SQLAlchemy models for the institutions module."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.institutions.enums import (
    InstitutionStatus,
    InstitutionType,
    MembershipRole,
    MembershipStatus,
)
from app.modules.users.enums import VerificationStatus

if TYPE_CHECKING:
    from app.modules.billing.models import Country
    from app.modules.users.models import User


class Institution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An institution (government, NGO, etc.) using the platform."""

    __tablename__ = "institutions"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[InstitutionType] = mapped_column(
        Enum(InstitutionType, native_enum=False, length=50),
        nullable=False,
    )
    country_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("countries.id"), nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[InstitutionStatus] = mapped_column(
        Enum(InstitutionStatus, native_enum=False, length=20),
        default=InstitutionStatus.PENDING,
        nullable=False,
    )
    # Provider used for outbound SMS. NULL means the implicit Virtual provider. The two tables
    # reference each other, so the constraint is created separately (use_alter). The invariant
    # that the provider belongs to this institution is kept by the providers service.
    preferred_provider_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "providers.id",
            name="fk_institutions_preferred_provider",
            use_alter=True,
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    country: Mapped["Country"] = relationship(back_populates="institutions")
    memberships: Mapped[list["InstitutionMembership"]] = relationship(back_populates="institution")
    invitations: Mapped[list["Invitation"]] = relationship(back_populates="institution")


class InstitutionMembership(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Links a User to an Institution with a specific role."""

    __tablename__ = "institution_memberships"
    __table_args__ = (UniqueConstraint("user_id", "institution_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    role: Mapped[MembershipRole] = mapped_column(
        Enum(MembershipRole, native_enum=False, length=20),
        nullable=False,
    )
    status: Mapped[MembershipStatus] = mapped_column(
        Enum(MembershipStatus, native_enum=False, length=20),
        default=MembershipStatus.ACTIVE,
        nullable=False,
    )

    institution: Mapped["Institution"] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(back_populates="memberships")


class Invitation(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """An invitation to join an institution."""

    __tablename__ = "invitations"
    __table_args__ = (
        Index("ix_invitations_email", "email"),
        # At most one pending invitation per (email, institution). Enum is stored by member name.
        Index(
            "uq_invitations_pending_email_institution",
            "email",
            "institution_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
    )

    email: Mapped[str] = mapped_column(String(255), nullable=False)
    # SHA-256 hex digest of the invitation token (the plain token is only sent by email).
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    valid_till: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False, length=20),
        default=VerificationStatus.PENDING,
        nullable=False,
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )

    institution: Mapped["Institution"] = relationship(back_populates="invitations")
