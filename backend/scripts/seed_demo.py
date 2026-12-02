"""Standalone script: create the demo accounts and demo data for the judges and the owner.

Creates, already verified and without sending any email:
  - a platform administrator (`admin_major`),
  - three approved institutions (health, agriculture and education), each with an
    administrator (`admin`) and two operators, a group with a few contacts, and its Test Kit
    (the SMS simulator).

The three institutions are different on purpose (sector, group, contacts), so the isolation
between institutions can be seen. The owner tests with two of them and gives the health
institution to the judges.

The platform administrator comes from the environment, never from the code, and so does one
password for each institution (shared by its administrator and its two operators):

    DEMO_PLATFORM_ADMIN_NAME / _EMAIL / _PASSWORD
    DEMO_HEALTH_PASSWORD
    DEMO_AGRICULTURE_PASSWORD
    DEMO_EDUCATION_PASSWORD

The emails of the institution accounts are fictitious and fixed here:
`<sector>.admin@kiola.demo`, `<sector>.operator1@kiola.demo` and `<sector>.operator2@kiola.demo`.

Idempotent: every row is looked up before it is created, an existing account keeps its password,
and a second run creates nothing. No password is printed or logged.

Usage (from backend/):
    python -m scripts.seed_demo
"""

import os
import sys
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Allow running this script directly by ensuring the backend/ root is on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db import registry  # noqa: F401  (loads every model before the first query)
from app.db.session import SessionLocal
from app.modules.admin import service as admin_service
from app.modules.billing.models import Country
from app.modules.billing.service import create_country
from app.modules.institutions.enums import (
    InstitutionStatus,
    InstitutionType,
    MembershipRole,
    MembershipStatus,
)
from app.modules.institutions.models import Institution, InstitutionMembership
from app.modules.institutions.service import create_institution, validate_password
from app.modules.messaging import service as messaging_service
from app.modules.messaging.kit_service import ensure_test_kit
from app.modules.messaging.models import Group
from app.modules.users.models import User, Verification
from app.modules.users.service import hash_password
from scripts.seed_env import MissingEnvironmentError, require_env
from scripts.seed_super_admin import WeakPasswordError, create_super_admin

DEMO_EMAIL_DOMAIN = "kiola.demo"
COUNTRY = {
    "name": "Mozambique",
    "code": "MZ",
    "currency_name": "Mozambican metical",
    "currency_code": "MZN",
}


@dataclass(frozen=True)
class DemoInstitution:
    """One demo institution. All values are fictitious."""

    key: str  # lower case, used in the emails and in the variable `DEMO_<KEY>_PASSWORD`
    name: str
    institution_type: InstitutionType
    description: str
    user_contact: str  # the `contact` of the three users of this institution
    group_name: str
    group_description: str
    contacts: tuple[dict[str, str], ...]  # fictitious numbers, unique per institution

    @property
    def password_variable(self) -> str:
        return f"DEMO_{self.key.upper()}_PASSWORD"

    def email(self, role: str) -> str:
        return f"{self.key}.{role}@{DEMO_EMAIL_DOMAIN}"

    @property
    def label(self) -> str:
        return self.key.capitalize()


# The first institution is the one given to the judges.
DEMO_INSTITUTIONS = (
    DemoInstitution(
        key="health",
        name="Demo Ministry of Health",
        institution_type=InstitutionType.HEALTHCARE,
        description=(
            "Demonstration institution for the Kiroween judges: a health department that "
            "answers citizens by SMS from its approved documents."
        ),
        user_contact="+258841000000",
        group_name="Community Health Alerts",
        group_description=(
            "Vaccination campaigns and health advice for the communities of the district."
        ),
        contacts=(
            {"phone": "+258841000001", "full_name": "Amina Chissano"},
            {"phone": "+258841000002", "full_name": "Joaquim Machava"},
            {"phone": "+258841000003", "full_name": "Fatima Nhantumbo"},
            {"phone": "+258841000004", "full_name": "Carlos Sitoe"},
            {"phone": "+258841000005", "full_name": "Helena Mondlane"},
        ),
    ),
    DemoInstitution(
        key="agriculture",
        name="Demo Department of Agriculture",
        institution_type=InstitutionType.GOVERNMENT,
        description=(
            "Demonstration institution: an agriculture department that advises farmers by SMS "
            "about planting seasons, pests and irrigation."
        ),
        user_contact="+258842000000",
        group_name="Farmers Weekly Tips",
        group_description=(
            "Planting calendars, pest alerts and irrigation advice for smallholder farmers."
        ),
        contacts=(
            {"phone": "+258842000001", "full_name": "Manuel Cossa"},
            {"phone": "+258842000002", "full_name": "Rosa Tembe"},
            {"phone": "+258842000003", "full_name": "Armando Bila"},
            {"phone": "+258842000004", "full_name": "Celeste Mabunda"},
            {"phone": "+258842000005", "full_name": "Domingos Langa"},
        ),
    ),
    DemoInstitution(
        key="education",
        name="Demo Education Office",
        institution_type=InstitutionType.EDUCATION,
        description=(
            "Demonstration institution: a district education office that keeps families "
            "informed by SMS about enrolment, exams and school terms."
        ),
        user_contact="+258843000000",
        group_name="School Term Updates",
        group_description="Enrolment dates, exam timetables and term announcements for families.",
        contacts=(
            {"phone": "+258843000001", "full_name": "Isabel Mucavele"},
            {"phone": "+258843000002", "full_name": "Pedro Zandamela"},
            {"phone": "+258843000003", "full_name": "Graca Muianga"},
            {"phone": "+258843000004", "full_name": "Tomas Guambe"},
            {"phone": "+258843000005", "full_name": "Lurdes Matsinhe"},
        ),
    ),
)

PLATFORM_ENV_NAMES = tuple(
    f"DEMO_PLATFORM_ADMIN_{field_name}" for field_name in ("NAME", "EMAIL", "PASSWORD")
)
ENV_NAMES = PLATFORM_ENV_NAMES + tuple(item.password_variable for item in DEMO_INSTITUTIONS)


@dataclass(frozen=True)
class DemoAccount:
    name: str
    email: str
    password: str = field(repr=False)  # never shown, not even by repr()


@dataclass(frozen=True)
class InstitutionAccounts:
    """The institution and its three accounts (the two operators share the admin's password)."""

    institution: DemoInstitution
    admin: DemoAccount
    operators: tuple[DemoAccount, ...]

    @property
    def accounts(self) -> tuple[DemoAccount, ...]:
        return (self.admin, *self.operators)


@dataclass(frozen=True)
class DemoSettings:
    platform_admin: DemoAccount
    institutions: tuple[InstitutionAccounts, ...]

    @property
    def accounts(self) -> tuple[DemoAccount, ...]:
        return (
            self.platform_admin,
            *(account for item in self.institutions for account in item.accounts),
        )


@dataclass
class SeedReport:
    """What a run did, in words. It never holds a password."""

    created: list[str] = field(default_factory=list)
    existing: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        return [f"created  {item}" for item in self.created] + [
            f"existing {item}" for item in self.existing
        ]


def load_settings(environ: Mapping[str, str]) -> DemoSettings:
    """Read the settings from the environment. Raise MissingEnvironmentError if any is missing."""
    values = require_env(ENV_NAMES, environ)

    def institution_accounts(item: DemoInstitution) -> InstitutionAccounts:
        password = values[item.password_variable]
        return InstitutionAccounts(
            institution=item,
            admin=DemoAccount(f"{item.label} Admin", item.email("admin"), password),
            operators=tuple(
                DemoAccount(
                    f"{item.label} Operator {number}", item.email(f"operator{number}"), password
                )
                for number in (1, 2)
            ),
        )

    return DemoSettings(
        platform_admin=DemoAccount(
            name=values["DEMO_PLATFORM_ADMIN_NAME"],
            email=values["DEMO_PLATFORM_ADMIN_EMAIL"].lower(),
            password=values["DEMO_PLATFORM_ADMIN_PASSWORD"],
        ),
        institutions=tuple(institution_accounts(item) for item in DEMO_INSTITUTIONS),
    )


def _check_password(account: DemoAccount) -> None:
    problem = validate_password(account.password, account.password)
    if problem is not None:
        raise WeakPasswordError(f"{account.email}: {problem}")


def _user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def _ensure_country(db: Session, report: SeedReport) -> Country:
    country = db.scalar(select(Country).where(Country.code == COUNTRY["code"]))
    if country is not None:
        report.existing.append(f"country {country.name}")
        return country
    country = create_country(db, **COUNTRY)
    report.created.append(f"country {country.name}")
    return country


def _ensure_institution_admin(
    db: Session, item: InstitutionAccounts, country: Country, report: SeedReport
) -> tuple[User, Institution]:
    """The institution administrator and the institution, approved."""
    spec = item.institution
    account = item.admin
    user = _user_by_email(db, account.email)

    if user is None:
        _check_password(account)
        # `create_institution` consumes a Verification. This one is never stored: the demo
        # accounts are verified by the script, so no email is sent.
        verification = Verification(
            email=account.email,
            verification_code_hash="seeded",
            valid_till=datetime.now(UTC) + timedelta(minutes=1),
        )
        user, institution, _membership = create_institution(
            db,
            verification,
            full_name=account.name,
            contact=spec.user_contact,
            email=account.email,
            password=account.password,
            institution_name=spec.name,
            institution_type=spec.institution_type,
            institution_country_id=str(country.id),
            institution_description=spec.description,
        )
        report.created.append(f"institution administrator {account.email}")
        report.created.append(f"institution {institution.name}")
    else:
        institution = db.scalar(
            select(Institution)
            .join(InstitutionMembership, InstitutionMembership.institution_id == Institution.id)
            .where(
                InstitutionMembership.user_id == user.id,
                InstitutionMembership.role == MembershipRole.ADMIN,
            )
        )
        if institution is None:
            raise RuntimeError(
                f"{account.email} exists but is not the administrator of an institution."
            )
        report.existing.append(f"institution administrator {account.email}")
        report.existing.append(f"institution {institution.name}")

    if institution.status != InstitutionStatus.APPROVED:
        admin_service.approve_institution(db, str(institution.id))
        db.refresh(institution)
        report.created.append(f"approval of {institution.name}")
    return user, institution


def _ensure_operators(
    db: Session, item: InstitutionAccounts, institution: Institution, report: SeedReport
) -> None:
    """The operators that do not exist yet. An existing one is left as it is."""
    for account in item.operators:
        if _user_by_email(db, account.email) is not None:
            report.existing.append(f"operator {account.email}")
            continue

        _check_password(account)
        try:
            user = User(
                full_name=account.name,
                email=account.email,
                contact=item.institution.user_contact,
                password_hash=hash_password(account.password),
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.flush()
            db.add(
                InstitutionMembership(
                    user_id=user.id,
                    institution_id=institution.id,
                    role=MembershipRole.OPERATOR,
                    status=MembershipStatus.ACTIVE,
                )
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        report.created.append(f"operator {account.email}")


def _ensure_group(
    db: Session, spec: DemoInstitution, institution: Institution, owner: User, report: SeedReport
) -> Group:
    group = db.scalar(
        select(Group).where(
            Group.institution_id == institution.id,
            func.lower(Group.name) == spec.group_name.lower(),
        )
    )
    if group is None:
        group = messaging_service.create_group(
            db, institution.id, owner.id, spec.group_name, spec.group_description
        )
        report.created.append(f"group {spec.group_name}")
    else:
        report.existing.append(f"group {spec.group_name}")

    if group.sender_address is None:
        # The address that the group sends from, taken from the same sequence as the Test Kit.
        number = db.scalar(text("SELECT nextval('group_sender_address_seq')"))
        group.sender_address = messaging_service.format_sender_address(number)
        db.commit()
    return group


def _ensure_contacts(
    db: Session,
    spec: DemoInstitution,
    institution: Institution,
    owner: User,
    group: Group,
    report: SeedReport,
) -> None:
    results = messaging_service.create_contacts_bulk(
        db, institution.id, owner.id, [dict(row) for row in spec.contacts], group_id=group.id
    )
    created = sum(1 for result in results if result["status"] == "created")
    existing = len(results) - created
    if created:
        report.created.append(f"{created} contacts of {institution.name}")
    if existing:
        report.existing.append(f"{existing} contacts of {institution.name}")


def seed_demo(db: Session, settings: DemoSettings) -> SeedReport:
    """Create the demo accounts and data that are missing. Safe to run again."""
    report = SeedReport()
    for account in settings.accounts:
        _check_password(account)  # fail before anything is written, whatever the order

    platform = settings.platform_admin
    if create_super_admin(db, platform.name, platform.email, platform.password):
        report.created.append(f"platform administrator {platform.email}")
    else:
        report.existing.append(f"platform administrator {platform.email}")

    country = _ensure_country(db, report)
    for item in settings.institutions:
        owner, institution = _ensure_institution_admin(db, item, country, report)
        _ensure_operators(db, item, institution, report)
        group = _ensure_group(db, item.institution, institution, owner, report)
        _ensure_contacts(db, item.institution, institution, owner, group, report)

        ensure_test_kit(db, uuid.UUID(str(institution.id)), owner.id)
        report.existing.append(f"test kit of {institution.name} (ensured)")
    return report


def main() -> int:
    try:
        settings = load_settings(os.environ)
    except MissingEnvironmentError as exc:
        print(f"{exc}. Nothing was created.")
        return 1

    db = SessionLocal()
    try:
        try:
            report = seed_demo(db, settings)
        except WeakPasswordError as exc:
            print(f"A password is not valid: {exc} Nothing was created.")
            return 1
    finally:
        db.close()

    for line in report.lines():
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
