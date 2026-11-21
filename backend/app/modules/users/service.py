"""Business logic for the users module."""

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, NamedTuple

from pwdlib import PasswordHash
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.core.security import create_access_token
from app.integrations.turnstile.client import verify_turnstile_token
from app.modules.admin.models import Admin  # noqa: F401 - registers the User.admin mapper
from app.modules.institutions.enums import InstitutionStatus, MembershipRole, MembershipStatus
from app.modules.institutions.models import Institution, InstitutionMembership
from app.modules.users.enums import VerificationStatus
from app.modules.users.models import User, Verification

VERIFICATION_CODE_TTL_MINUTES = 10
LOGIN_JWT_EXPIRES_MINUTES = 30

LoginFailureReason = Literal[
    "not_found",
    "not_active",
    "not_verified",
    "invalid_password",
    "membership_inactive",
    "institution_not_allowed",
]

# Institution statuses that are allowed to log in.
LOGIN_ALLOWED_INSTITUTION_STATUSES = {InstitutionStatus.PENDING, InstitutionStatus.APPROVED}

_password_hash = PasswordHash.recommended()


def validate_turnstile_code(token: str) -> bool:
    """Validate a Cloudflare Turnstile token."""
    return verify_turnstile_token(token)


def invalidate_pending_verifications(db: Session, email: str) -> None:
    """Mark any existing pending verification for this email as inactive."""
    db.execute(
        update(Verification)
        .where(Verification.email == email, Verification.status == VerificationStatus.PENDING)
        .values(status=VerificationStatus.INACTIVE)
    )


def generate_verification_code() -> str:
    """Generate a random 6-digit numeric code, zero-padded (e.g. '004213')."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_verification_code(code: str) -> str:
    """One-way hash of a verification code (argon2 via pwdlib)."""
    return _password_hash.hash(code)


def verify_verification_code(code: str, code_hash: str) -> bool:
    """Check a plaintext code against a stored hash. No decoding is possible."""
    return _password_hash.verify(code, code_hash)


def generate_invitation_token() -> str:
    """Generate a high-entropy, URL-safe invitation token (sent by email, never stored)."""
    return secrets.token_urlsafe(32)


def hash_invitation_token(token: str) -> str:
    """Deterministic SHA-256 hex digest of an invitation token.

    A fast unsalted hash is safe here because the token has 256 bits of entropy, and it
    allows looking the invitation up by hash (argon2 is salted and cannot be searched).
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def normalize_emails(emails: str | list[str]) -> list[str]:
    """Strip, lower-case and de-duplicate emails, keeping first-occurrence order."""
    items = [emails] if isinstance(emails, str) else emails
    seen: dict[str, None] = {}
    for item in items:
        normalized = item.strip().lower()
        if normalized:
            seen.setdefault(normalized, None)
    return list(seen)


class UserExistence(NamedTuple):
    """Result of verify_user_existence: emails split by whether a User already has them."""

    existing: list[str]
    non_existing: list[str]


def verify_user_existence(db: Session, emails: str | list[str]) -> UserExistence:
    """Split emails into those that already belong to a User and those that do not.

    Runs a single `email IN (...)` query (no query for empty input).
    """
    normalized = normalize_emails(emails)
    if not normalized:
        return UserExistence(existing=[], non_existing=[])

    found = set(
        db.execute(select(func.lower(User.email)).where(func.lower(User.email).in_(normalized)))
        .scalars()
        .all()
    )
    return UserExistence(
        existing=[email for email in normalized if email in found],
        non_existing=[email for email in normalized if email not in found],
    )


def hash_password(password: str) -> str:
    """One-way hash of a user password (argon2 via pwdlib)."""
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a plaintext password against a stored hash."""
    return _password_hash.verify(password, password_hash)


def create_verification(db: Session, email: str) -> tuple[Verification, str]:
    """Invalidate prior pending verifications and create a new one.

    Returns the created Verification row and the plaintext code (to be sent by email,
    never persisted in plaintext).
    """
    invalidate_pending_verifications(db, email)

    code = generate_verification_code()
    verification = Verification(
        email=email,
        verification_code_hash=hash_verification_code(code),
        status=VerificationStatus.PENDING,
        valid_till=datetime.now(timezone.utc) + timedelta(minutes=VERIFICATION_CODE_TTL_MINUTES),
    )
    db.add(verification)
    db.commit()
    db.refresh(verification)

    return verification, code


def authenticate_user(
    db: Session, email: str, password: str
) -> tuple[User | None, LoginFailureReason | None]:
    """Validate login credentials in order: existence, active, verified, password.

    Single query: eager-loads memberships (+ their institution) and the admin record,
    so generate_login_jwt() needs no further DB round-trips (avoids N+1 queries).

    Returns (user, None) on success, or (None, reason) on failure.
    """
    user = (
        db.query(User)
        .options(
            joinedload(User.memberships).joinedload(InstitutionMembership.institution),
            joinedload(User.admin),
        )
        .filter(User.email == email)
        .first()
    )
    if user is None:
        return None, "not_found"

    if not user.is_active:
        return None, "not_active"

    if not user.is_verified:
        return None, "not_verified"

    if not verify_password(password, user.password_hash):
        return None, "invalid_password"

    if (
        len(user.memberships) == 1
        and user.memberships[0].status == MembershipStatus.INACTIVE
    ):
        return None, "membership_inactive"

    if (
        len(user.memberships) == 1
        and user.memberships[0].institution.status not in LOGIN_ALLOWED_INSTITUTION_STATUSES
    ):
        return None, "institution_not_allowed"

    return user, None


def generate_login_jwt(user: User) -> str | None:
    """Generate the appropriate JWT for a logged-in user.

    Relies on `user.memberships` and `user.admin` already being eager-loaded by
    authenticate_user() — no additional queries happen here.

    - Exactly one InstitutionMembership -> type "normal".
    - More than one -> type "choose_institution".
    - Zero memberships, but an Admin record exists -> type "super".
    - Neither found -> None (caller should treat this as "User not found!").
    """
    memberships = user.memberships

    if len(memberships) == 1:
        membership = memberships[0]
        institution = membership.institution
        payload = {
            "name": user.full_name,
            "user_id": str(user.id),
            "role": membership.role.value,
            "institution_details": {
                "id": str(institution.id),
                "name": institution.name,
                "status": institution.status.value,
            },
            "type": "normal",
        }
        return create_access_token(payload, expires_minutes=LOGIN_JWT_EXPIRES_MINUTES)

    if len(memberships) > 1:
        payload = {
            "name": user.full_name,
            "user_id": str(user.id),
            "type": "choose_institution",
        }
        return create_access_token(payload, expires_minutes=LOGIN_JWT_EXPIRES_MINUTES)

    if user.admin is not None:
        payload = {
            "name": user.full_name,
            "user_id": str(user.id),
            "role": user.admin.role.value,
            "type": "super",
        }
        return create_access_token(payload, expires_minutes=LOGIN_JWT_EXPIRES_MINUTES)

    return None


class ProfileNotFoundError(Exception):
    """Raised when the caller has no profile (unknown user, membership or admin record)."""


class UnauthorisedActionError(Exception):
    """Raised when a profile update touches a field the caller's role may not change."""


class InvalidProfileDataError(Exception):
    """Raised when an editable profile field has an invalid value."""


# Profile fields each JWT role may change (single source of truth, also sent to the frontend).
PROFILE_EDITABLE_FIELDS: dict[str, list[str]] = {
    "admin": ["contact", "institution_description"],
    "operator": ["contact"],
    "admin_major": ["contact"],
}
CONTACT_MAX_LENGTH = 30


def _load_profile_context(
    db: Session, user_id: uuid.UUID, role: str, institution_id: uuid.UUID | None
) -> tuple[User, Institution | None, Admin | None]:
    """Load the rows behind a profile in ONE query.

    admin/operator: membership -> user + institution + country (the membership role must
    match the JWT role). admin_major: admin -> user.
    """
    if role == "admin_major":
        admin = (
            db.query(Admin)
            .options(joinedload(Admin.user))
            .filter(Admin.user_id == user_id)
            .first()
        )
        if admin is None:
            raise ProfileNotFoundError(str(user_id))
        return admin.user, None, admin

    membership = (
        db.query(InstitutionMembership)
        .options(
            joinedload(InstitutionMembership.user),
            joinedload(InstitutionMembership.institution).joinedload(Institution.country),
        )
        .filter(
            InstitutionMembership.user_id == user_id,
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.role == MembershipRole(role),
        )
        .first()
    )
    if membership is None:
        raise ProfileNotFoundError(str(user_id))
    return membership.user, membership.institution, None


def _build_profile(
    role: str, user: User, institution: Institution | None, admin: Admin | None
) -> dict:
    """Map the loaded rows to the profile fields of the role."""
    profile: dict = {
        "full_name": user.full_name,
        "contact": user.contact,
        "editable_fields": PROFILE_EDITABLE_FIELDS[role],
    }
    if admin is not None:
        profile["admin_status"] = admin.status.value
    if institution is not None:
        profile.update(
            email=user.email,
            institution_name=institution.name,
            institution_description=institution.description,
            institution_status=institution.status.value,
            country_name=institution.country.name,
        )
    return profile


def get_profile(
    db: Session, user_id: uuid.UUID, role: str, institution_id: uuid.UUID | None = None
) -> dict:
    """Return the profile of the caller for their role."""
    user, institution, admin = _load_profile_context(db, user_id, role, institution_id)
    return _build_profile(role, user, institution, admin)


def update_profile(
    db: Session,
    user_id: uuid.UUID,
    role: str,
    institution_id: uuid.UUID | None,
    changes: dict,
) -> dict:
    """Update the editable profile fields of the caller and return the updated profile.

    Any field outside the role's editable fields raises UnauthorisedActionError and nothing
    is changed.
    """
    editable = PROFILE_EDITABLE_FIELDS[role]
    if any(field not in editable for field in changes):
        raise UnauthorisedActionError()
    if not changes:
        raise InvalidProfileDataError("Nothing to update.")

    if "contact" in changes:
        contact = changes["contact"]
        if not isinstance(contact, str) or not (1 <= len(contact.strip()) <= CONTACT_MAX_LENGTH):
            raise InvalidProfileDataError(
                f"Contact must have 1 to {CONTACT_MAX_LENGTH} characters."
            )
    if "institution_description" in changes and not isinstance(
        changes["institution_description"], str
    ):
        raise InvalidProfileDataError("Description must be text.")

    user, institution, admin = _load_profile_context(db, user_id, role, institution_id)

    try:
        if "contact" in changes:
            user.contact = changes["contact"].strip()
        if "institution_description" in changes and institution is not None:
            institution.description = changes["institution_description"].strip() or None
        # Built before the commit: commit expires the loaded rows and would reload them lazily.
        profile = _build_profile(role, user, institution, admin)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return profile


def search_users(
    db: Session, institution_id: uuid.UUID, name: str, params: PaginationParams
) -> tuple[list[dict], PageInfo]:
    """Search one page of the operators of an institution by name (case-insensitive "contains").

    One joined query (users + memberships). `%`, `_` and `\\` in `name` are escaped so
    they are matched literally.
    """
    escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    limit, offset = get_window(params)

    rows = db.execute(
        select(
            User.id,
            User.full_name,
            User.contact,
            User.created_at,
            InstitutionMembership.status,
        )
        .join(InstitutionMembership, InstitutionMembership.user_id == User.id)
        .where(
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.role == MembershipRole.OPERATOR,
            User.full_name.ilike(f"%{escaped}%", escape="\\"),
        )
        .order_by(User.full_name, User.id)
        .limit(limit)
        .offset(offset)
    ).all()

    rows, page_info = build_page(list(rows), params)
    return (
        [
            {
                "id": str(row.id),
                "name": row.full_name,
                "contact": row.contact,
                "registered_at": row.created_at,
                "status_membership": row.status.value,
            }
            for row in rows
        ],
        page_info,
    )
