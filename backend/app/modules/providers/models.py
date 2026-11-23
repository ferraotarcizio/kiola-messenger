"""SQLAlchemy models for the providers module."""

import uuid
from typing import Any

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.modules.providers.enums import ProviderType


class Provider(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """An SMS provider configuration owned by one institution."""

    __tablename__ = "providers"
    __table_args__ = (
        # Case-insensitive unique name per institution.
        Index(
            "uq_providers_institution_lower_name",
            "institution_id",
            text("lower(name)"),
            unique=True,
        ),
        # Serves the list order of the providers page.
        Index("ix_providers_institution_created", "institution_id", "created_at", "id"),
        CheckConstraint(
            "jsonb_typeof(credentials) = 'object'",
            name="ck_providers_credentials_object",
        ),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    type: Mapped[ProviderType] = mapped_column(
        Enum(ProviderType, native_enum=False, length=20),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # Secret fields hold Fernet tokens, other fields are plaintext. Never decrypted on read paths
    # other than the worker and webhook verification.
    credentials: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
