"""Standalone script: create the initial platform super admin.

Creates a `User` + `Admin` (role=admin_major) with no institution
membership. Idempotent: if a user with the target email already exists,
the script aborts without making changes.

Usage (from backend/):
    python -m scripts.seed_super_admin
"""

import sys
from pathlib import Path

# Allow running this script directly (python scripts/seed_super_admin.py)
# by ensuring the backend/ root (which contains the `app` package) is on
# sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.session import SessionLocal
from app.modules.admin.enums import AdminRole
from app.modules.admin.models import Admin
from app.modules.users.models import User
from app.modules.users.service import hash_password

FULL_NAME = "Tarcízio Ferrão"
EMAIL = "ferraotarcizio@gmail.com"
PASSWORD = "123@456"
ROLE = AdminRole.ADMIN_MAJOR


def main() -> None:
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == EMAIL).first()
        if existing is not None:
            print(f"User with email '{EMAIL}' already exists. Aborting.")
            return

        user = User(
            full_name=FULL_NAME,
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()  # assign user.id without committing yet

        admin = Admin(user_id=user.id, role=ROLE)
        db.add(admin)

        db.commit()
        print(f"Super admin created: {EMAIL} (role={ROLE.value}, user_id={user.id})")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
