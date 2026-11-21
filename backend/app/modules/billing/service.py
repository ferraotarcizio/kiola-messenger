"""Business logic for the billing module."""

from sqlalchemy.orm import Session

from app.modules.billing.enums import CountryStatus
from app.modules.billing.models import Country


def list_countries(db: Session, only_active: bool = True) -> list[Country]:
    """List all countries, optionally filtered by active status."""
    query = db.query(Country)
    if only_active:
        query = query.filter(Country.status == CountryStatus.ACTIVE)
    return query.order_by(Country.name).all()


def get_country_by_id(db: Session, country_id: str) -> Country | None:
    """Fetch a single country by its id."""
    return db.query(Country).filter(Country.id == country_id).first()


def create_country(
    db: Session,
    name: str,
    code: str,
    currency_name: str,
    currency_code: str,
) -> Country:
    """Create a new country, defaulting to active status."""
    country = Country(
        name=name,
        code=code,
        currency_name=currency_name,
        currency_code=currency_code,
        status=CountryStatus.ACTIVE,
    )
    db.add(country)
    db.commit()
    db.refresh(country)
    return country


def set_country_status(db: Session, country_id: str, status: CountryStatus) -> Country | None:
    """Update a country's status. Returns None if the country does not exist."""
    country = get_country_by_id(db, country_id)
    if country is None:
        return None

    country.status = status
    db.commit()
    db.refresh(country)
    return country
