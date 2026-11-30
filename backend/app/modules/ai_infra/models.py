"""SQLAlchemy models for the ai_infra module."""
import uuid

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

NIL_UUID = "00000000-0000-0000-0000-000000000000"
# The platform scope has institution_id NULL. NULLs are distinct in a unique index, so the scope
# is coalesced to the nil UUID to make one platform scope that the indexes can constrain.
SCOPE_EXPRESSION = f"coalesce(institution_id, '{NIL_UUID}'::uuid)"


class AIModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An LLM configuration. `institution_id` NULL means the platform scope (admin_major)."""

    __tablename__ = "ai_models"
    __table_args__ = (
        # Case-insensitive unique display name per scope.
        Index(
            "uq_ai_models_scope_lower_name",
            text(SCOPE_EXPRESSION),
            text("lower(display_name)"),
            unique=True,
        ),
        # At most one preferred model per scope.
        Index(
            "uq_ai_models_scope_preferred",
            text(SCOPE_EXPRESSION),
            unique=True,
            postgresql_where=text("is_preferred"),
        ),
        # Serves the list order and the scope filter.
        Index("ix_ai_models_scope_created", "institution_id", "created_at", "id"),
    )

    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=True
    )
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    # A Fernet token (see app/core/crypto.py). Never decrypted outside `get_ai_provider`.
    api_key: Mapped[str] = mapped_column(Text, nullable=False)
    # NULL means the OpenAI default endpoint.
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_preferred: Mapped[bool] = mapped_column(
        default=False, server_default=text("false"), nullable=False
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
