"""Standalone script: create the Test Kit (virtual groups and contacts) in institutions.

The Test Kit is "Group Test 1" (contacts "Test 1" to "Test 3") and "Group Test 2" (contact
"Test 1"), each group with its own sender address. See `kit_service.ensure_test_kit`.

Without an argument the kit is created in every institution. With an institution id it is
created in that institution only. In both cases `created_by` is the oldest active member of
the institution. Institutions without an active member are skipped (with an explicit id this
is an error). Idempotent: running it again adopts the existing groups and contacts.

Exit code: 0 on success, 1 if an institution failed, the id is invalid or unknown, or the
named institution has no active member.

Usage (from backend/):
    python -m scripts.create_test_kit [institution_id]

Usage (Docker Compose, from the repository root):
    docker compose exec backend python -m scripts.create_test_kit [institution_id]
"""

import argparse
import sys
import uuid
from pathlib import Path

# Allow running this script directly (python scripts/create_test_kit.py)
# by ensuring the backend/ root (which contains the `app` package) is on
# sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.db import registry  # noqa: F401  (loads every model, see below)
from app.db.session import SessionLocal
from app.modules.institutions.enums import MembershipStatus
from app.modules.institutions.models import Institution, InstitutionMembership
from app.modules.messaging.kit_service import ensure_test_kit
from app.modules.messaging.service import MessagingError

# The models reference each other by class name (Institution -> Country, User -> Admin),
# so app.db.registry imports all of them before the first query.


def _oldest_active_members(
    db: Session, institution_id: uuid.UUID | None = None
) -> dict[uuid.UUID, uuid.UUID]:
    """Map institution id -> user id of its oldest active member, in one query."""
    stmt = (
        select(InstitutionMembership.institution_id, InstitutionMembership.user_id)
        .where(InstitutionMembership.status == MembershipStatus.ACTIVE)
        .ext(distinct_on(InstitutionMembership.institution_id))
        .order_by(
            InstitutionMembership.institution_id,
            InstitutionMembership.created_at,
            InstitutionMembership.id,
        )
    )
    if institution_id is not None:
        stmt = stmt.where(InstitutionMembership.institution_id == institution_id)
    return {row.institution_id: row.user_id for row in db.execute(stmt)}


def _create_kit(
    db: Session, institution_id: uuid.UUID, name: str, user_id: uuid.UUID | None
) -> bool:
    """Create the kit in one institution and print a summary. Return True on success."""
    label = f"{name} ({institution_id})"
    if user_id is None:
        print(f"SKIPPED {label}: no active member to own the Test Kit.")
        return False
    try:
        kit = ensure_test_kit(db, institution_id, user_id)
    except MessagingError as exc:
        print(f"FAILED  {label}: {exc.message}")
        return False
    except Exception as exc:  # keep going: one broken institution must not stop the others
        db.rollback()
        print(f"FAILED  {label}: {type(exc).__name__}: {exc}")
        return False

    print(f"OK      {label}")
    for group in (kit.group_test, kit.group_test_2):
        print(f"        {group.name}: {group.sender_address} (id={group.id})")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the Test Kit in one or all institutions.")
    parser.add_argument(
        "institution_id",
        nargs="?",
        help="Institution UUID. Omit it to create the kit in every institution.",
    )
    args = parser.parse_args()

    target_id: uuid.UUID | None = None
    if args.institution_id is not None:
        try:
            target_id = uuid.UUID(args.institution_id)
        except ValueError:
            print(f"Invalid institution id: {args.institution_id!r}.")
            return 1

    db = SessionLocal()
    try:
        # One query for the institutions and one for their oldest active members.
        stmt = select(Institution.id, Institution.name).order_by(Institution.name, Institution.id)
        if target_id is not None:
            stmt = stmt.where(Institution.id == target_id)
        institutions = db.execute(stmt).all()
        if target_id is not None and not institutions:
            print(f"Institution {target_id} not found.")
            return 1
        if not institutions:
            print("No institutions found. Nothing to do.")
            return 0

        owners = _oldest_active_members(db, target_id)

        created = skipped = failed = 0
        for institution in institutions:
            owner = owners.get(institution.id)
            if _create_kit(db, institution.id, institution.name, owner):
                created += 1
            elif owner is None:
                skipped += 1
            else:
                failed += 1

        print(f"Done: {created} created or confirmed, {skipped} skipped, {failed} failed.")
        # An explicit id with no active member is an error, because nothing was created.
        return 1 if failed or (target_id is not None and skipped) else 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
