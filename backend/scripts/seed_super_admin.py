"""Standalone script: create the initial platform super admin.

Creates a `User` + `Admin` (role=admin_major) with no institution membership. The name, the email
and the password come from the environment, never from the code:

    SUPER_ADMIN_NAME, SUPER_ADMIN_EMAIL, SUPER_ADMIN_PASSWORD

Idempotent: if a user with the target email already exists, nothing is changed (the password of
an existing user is never touched).

Usage (from backend/):
    python -m scripts.seed_super_admin
"""

import os
import sys
from pathlib import Path

# Allow running this script directly (python scripts/seed_super_admin.py)
# by ensuring the backend/ root (which contains the `app` package) is on
# sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy.orm import Session

from app.db import registry  # noqa: F401  (loads every model before the first query)
from app.db.session import SessionLocal
from app.modules.admin.enums import AdminRole
from app.modules.admin.models import Admin
from app.modules.institutions.service import validate_password
from app.modules.users.models import User
from app.modules.users.service import hash_password
from scripts.seed_env import MissingEnvironmentError, require_env

ENV_NAMES = ("SUPER_ADMIN_NAME", "SUPER_ADMIN_EMAIL", "SUPER_ADMIN_PASSWORD")


class WeakPasswordError(ValueError):
    """Raised when the password does not follow the rules of the application."""


def create_super_admin(db: Session, full_name: str, email: str, password: str) -> bool:
    """Create the platform admin. Return True when created, False when the email exists.

    The password follows the rules of the registration form (6 to 20 characters and one special
    character), so the person can sign in with the form.
    """
    email = email.strip().lower()
    if db.query(User).filter(User.email == email).first() is not None:
        return False

    problem = validate_password(password, password)
    if problem is not None:
        raise WeakPasswordError(problem)

    try:
        user = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()  # assign user.id without committing yet

        db.add(Admin(user_id=user.id, role=AdminRole.ADMIN_MAJOR))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return True


def main() -> int:
    try:
        values = require_env(ENV_NAMES, os.environ)
    except MissingEnvironmentError as exc:
        print(f"{exc}. Nothing was created.")
        return 1

    db = SessionLocal()
    try:
        try:
            created = create_super_admin(
                db,
                values["SUPER_ADMIN_NAME"],
                values["SUPER_ADMIN_EMAIL"],
                values["SUPER_ADMIN_PASSWORD"],
            )
        except WeakPasswordError as exc:
            print(f"The password is not valid: {exc} Nothing was created.")
            return 1
    finally:
        db.close()

    email = values["SUPER_ADMIN_EMAIL"].lower()
    if created:
        print(f"Super admin created: {email} (role={AdminRole.ADMIN_MAJOR.value})")
    else:
        print(f"User with email '{email}' already exists. Nothing was changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
