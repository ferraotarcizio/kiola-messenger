"""SQLAlchemy models for the admin module."""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.modules.admin.enums import AdminRole, AdminStatus

if TYPE_CHECKING:
    from app.modules.users.models import User


class Admin(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """A platform-level administrator (owns/operates the Kiola platform itself)."""

    __tablename__ = "admins"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), unique=True, nullable=False
    )
    role: Mapped[AdminRole] = mapped_column(
        Enum(AdminRole, native_enum=False, length=20),
        default=AdminRole.ADMIN_MAJOR,
        nullable=False,
    )

    status: Mapped[AdminStatus] = mapped_column(
        Enum(AdminStatus, native_enum=False, length=20),
        default=AdminStatus.ACTIVE,
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="admin")
