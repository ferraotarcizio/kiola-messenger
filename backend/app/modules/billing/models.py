"""SQLAlchemy models for the billing module."""

from typing import TYPE_CHECKING

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin
from app.modules.billing.enums import CountryStatus

if TYPE_CHECKING:
    from app.modules.institutions.models import Institution


class Country(UUIDPrimaryKeyMixin, Base):
    """Country with currency information for billing purposes."""

    __tablename__ = "countries"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(2), nullable=False)  # ISO 3166-1 alpha-2
    currency_name: Mapped[str] = mapped_column(String(50), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)  # ISO 4217
    status: Mapped[CountryStatus] = mapped_column(
        Enum(CountryStatus, native_enum=False, length=20),
        default=CountryStatus.ACTIVE,
        nullable=False,
    )

    institutions: Mapped[list["Institution"]] = relationship(back_populates="country")
