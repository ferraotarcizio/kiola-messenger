"""Business logic for the institutions module."""

import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.pagination import PageInfo, PaginationParams, build_page, get_window
from app.core.security import create_access_token
from app.modules.billing import service as billing_service
from app.modules.institutions.enums import (
    InstitutionStatus,
    InstitutionType,
    MembershipRole,
    MembershipStatus,
)
from app.modules.institutions.models import Institution, InstitutionMembership, Invitation
from app.modules.users import service as users_service
from app.modules.users.enums import VerificationStatus
from app.modules.users.models import User, Verification
from app.workers.email_tasks import send_email_task

JWT_EXPIRES_MINUTES = 30
MAX_INVITES_PER_REQUEST = 20
INVITATION_TTL_HOURS = 24
INVITATION_EMAIL_SUBJECT = "Kiola Messenger - Operator Invitation"
INVITATION_EMAIL_BODY = (
    "Kiola Messenger\n\n"
    "You have been invited to join Kiola Messenger. Use this link to register:\n\n"
    "{link}\n\n"
    "This invitation expires in 24 hours. If you did not expect it, please ignore this email."
)
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 20
SPECIAL_CHARACTER_PATTERN = re.compile(r"[^A-Za-z0-9]")


def validate_password(password: str, confirm_password: str) -> str | None:
    """Validate password rules: matches confirmation, 6-20 chars, at least 1 special character.

    Returns None when valid, otherwise the error message to send to the client.
    """
    if password != confirm_password:
        return "Invalid password!"
    if not (PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH):
        return "Invalid password!"
    if not SPECIAL_CHARACTER_PATTERN.search(password):
        return "Invalid password: include 1 special character."
    return None


def verify_email_code(db: Session, email: str, code: str) -> Verification | None:
    """Look up a pending, non-expired Verification for this email and check the code.

    Returns the Verification row if the code matches, None otherwise.
    """
    verification = (
        db.query(Verification)
        .filter(
            Verification.email == email,
            Verification.status == VerificationStatus.PENDING,
            Verification.valid_till > datetime.now(timezone.utc),
        )
        .order_by(Verification.created_at.desc())
        .first()
    )

    if verification is None:
        return None

    if not users_service.verify_verification_code(code, verification.verification_code_hash):
        return None

    return verification


class UserAlreadyExistsError(Exception):
    """Raised when attempting to register a User with an email that already exists."""


class CountryDoesNotExistError(Exception):
    """Raised when institution_country_id does not match an existing Country."""


def create_institution(
    db: Session,
    verification: Verification,
    full_name: str,
    contact: str,
    email: str,
    password: str,
    institution_name: str,
    institution_type: InstitutionType,
    institution_country_id: str,
    institution_description: str | None,
) -> tuple[User, Institution, InstitutionMembership]:
    """Create the User, Institution and admin InstitutionMembership in one transaction."""
    if db.query(User).filter(User.email == email).first() is not None:
        raise UserAlreadyExistsError(email)

    if billing_service.get_country_by_id(db, institution_country_id) is None:
        raise CountryDoesNotExistError(institution_country_id)

    try:
        verification.status = VerificationStatus.USED

        user = User(
            full_name=full_name,
            contact=contact,
            email=email,
            password_hash=users_service.hash_password(password),
            is_active=True,
            is_verified=True,
        )
        db.add(user)

        institution = Institution(
            name=institution_name,
            type=institution_type,
            country_id=institution_country_id,
            description=institution_description,
            status=InstitutionStatus.PENDING,
        )
        db.add(institution)
        db.flush()  # assigns user.id and institution.id before creating the membership

        membership = InstitutionMembership(
            user_id=user.id,
            institution_id=institution.id,
            role=MembershipRole.ADMIN,
        )
        db.add(membership)

        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(user)
    db.refresh(institution)
    db.refresh(membership)

    return user, institution, membership


def generate_jwt(user: User, institution: Institution, membership: InstitutionMembership) -> str:
    """Generate a 30-minute access token for a newly registered institution admin."""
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
    return create_access_token(payload, expires_minutes=JWT_EXPIRES_MINUTES)


class InviteResult(NamedTuple):
    """Outcome of invite_operators, ready to be mapped onto the response envelope."""

    success: bool
    message: str
    invited: list[str]
    already_exists: list[str]


def invite_operators(
    db: Session, institution_id: uuid.UUID, emails: str | list[str]
) -> InviteResult:
    """Create operator invitations (bulk) for emails that have no User yet and email them.

    Statements per request: 1 existence SELECT, 1 UPDATE (expire old pending invitations),
    1 bulk INSERT. Emails are queued on Celery only after the transaction commits.
    """
    normalized = users_service.normalize_emails(emails)
    if not normalized:
        return InviteResult(False, "At least one email is required.", [], [])
    if len(normalized) > MAX_INVITES_PER_REQUEST:
        return InviteResult(
            False, f"A maximum of {MAX_INVITES_PER_REQUEST} emails is allowed.", [], []
        )

    link_base = os.getenv("OPERATOR_INVITATION_URL")
    if not link_base:
        return InviteResult(False, "Invitation link is not configured.", [], [])

    existence = users_service.verify_user_existence(db, normalized)
    invited = existence.non_existing
    already_exists = existence.existing

    if not invited:
        return InviteResult(
            False, f"User already exists: {', '.join(already_exists)}", [], already_exists
        )

    tokens = {email: users_service.generate_invitation_token() for email in invited}
    valid_till = datetime.now(timezone.utc) + timedelta(hours=INVITATION_TTL_HOURS)

    try:
        # Replace any still-pending invitation of this institution for these emails.
        db.execute(
            update(Invitation)
            .where(
                Invitation.email.in_(invited),
                Invitation.institution_id == institution_id,
                Invitation.status == VerificationStatus.PENDING,
            )
            .values(status=VerificationStatus.INACTIVE)
        )
        db.execute(
            insert(Invitation),
            [
                {
                    "email": email,
                    "code_hash": users_service.hash_invitation_token(tokens[email]),
                    "institution_id": institution_id,
                    "status": VerificationStatus.PENDING,
                    "valid_till": valid_till,
                }
                for email in invited
            ],
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    for email in invited:
        link = f"{link_base}?token={tokens[email]}"
        try:
            send_email_task.delay(
                to=[email],
                subject=INVITATION_EMAIL_SUBJECT,
                content=INVITATION_EMAIL_BODY.format(link=link),
            )
        except Exception:
            # Invitation is already committed; the admin can re-invite if delivery fails.
            continue

    message = f"Invite sent to: {', '.join(invited)}"
    if already_exists:
        message += f". User already exists: {', '.join(already_exists)}"
    return InviteResult(True, message, invited, already_exists)


class InvalidInvitationError(Exception):
    """Raised when an invitation token is unknown, used, inactive or expired."""


def register_operator(
    db: Session, token: str, name: str, contact: str, password: str
) -> tuple[User, Institution, InstitutionMembership]:
    """Consume an invitation: create the User and an operator membership in one transaction."""
    invitation = (
        db.query(Invitation)
        .options(joinedload(Invitation.institution, innerjoin=True))
        .filter(Invitation.code_hash == users_service.hash_invitation_token(token))
        .with_for_update(of=Invitation)
        .one_or_none()
    )
    if (
        invitation is None
        or invitation.status != VerificationStatus.PENDING
        or invitation.valid_till <= datetime.now(timezone.utc)
    ):
        db.rollback()
        raise InvalidInvitationError()

    if users_service.verify_user_existence(db, invitation.email).existing:
        db.rollback()
        raise UserAlreadyExistsError(invitation.email)

    institution = invitation.institution
    email = invitation.email
    institution_id = invitation.institution_id
    try:
        user = User(
            full_name=name,
            email=email,
            contact=contact,
            password_hash=users_service.hash_password(password),
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()  # assigns user.id; raises IntegrityError if the email was taken concurrently

        membership = InstitutionMembership(
            user_id=user.id,
            institution_id=institution_id,
            role=MembershipRole.OPERATOR,
            status=MembershipStatus.ACTIVE,
        )
        db.add(membership)
        invitation.status = VerificationStatus.USED
        db.commit()
    except IntegrityError:
        db.rollback()
        raise UserAlreadyExistsError(email) from None
    except Exception:
        db.rollback()
        raise

    db.refresh(user)
    db.refresh(institution)
    db.refresh(membership)
    return user, institution, membership


def set_operator_status(
    db: Session, user_id: uuid.UUID, institution_id: uuid.UUID, status: MembershipStatus
) -> bool:
    """Set the status of an operator membership in one UPDATE.

    Returns False when no operator membership matches (unknown user, other institution
    or an admin membership).
    """
    try:
        result = db.execute(
            update(InstitutionMembership)
            .where(
                InstitutionMembership.user_id == user_id,
                InstitutionMembership.institution_id == institution_id,
                InstitutionMembership.role == MembershipRole.OPERATOR,
            )
            .values(status=status)
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result.rowcount == 1


def list_operators(
    db: Session, institution_id: uuid.UUID, params: PaginationParams
) -> tuple[list[dict], PageInfo]:
    """List one page of an institution's operators with one joined query (users + memberships)."""
    limit, offset = get_window(params)
    rows = db.execute(
        select(
            User.id,
            User.full_name,
            User.email,
            User.contact,
            InstitutionMembership.status,
        )
        .join(InstitutionMembership, InstitutionMembership.user_id == User.id)
        .where(
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.role == MembershipRole.OPERATOR,
        )
        .order_by(User.full_name, User.id)
        .limit(limit)
        .offset(offset)
    ).all()

    rows, page_info = build_page(list(rows), params)
    return (
        [
            {
                "user_id": str(row.id),
                "full_name": row.full_name,
                "email": row.email,
                "contact": row.contact,
                "status_membership": row.status.value,
            }
            for row in rows
        ],
        page_info,
    )
