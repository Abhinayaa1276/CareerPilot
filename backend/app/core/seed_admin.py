"""CLI utility to create or promote an administrator account outside public registration.

Usage (from backend/):
    python -m app.core.seed_admin --email admin@example.com --name "CareerPilot Admin"
Password is read from ADMIN_PASSWORD env var or prompted interactively.
"""
from __future__ import annotations

import argparse
import getpass
import os

from sqlalchemy import func

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User


def seed_admin(
    email: str,
    full_name: str,
    password: str,
    *,
    admin_role: str = "super_admin",
) -> User:
    normalized_email = email.strip().lower()
    if len(password) < 8:
        raise ValueError("Admin password must be at least 8 characters.")

    db = SessionLocal()
    try:
        user = db.query(User).filter(func.lower(User.email) == normalized_email).first()
        if user:
            user.full_name = full_name.strip()
            user.password_hash = hash_password(password)
            user.role = "admin"
            user.admin_role = admin_role
            user.is_active = True
        else:
            user = User(
                full_name=full_name.strip(),
                email=normalized_email,
                password_hash=hash_password(password),
                role="admin",
                admin_role=admin_role,
                is_active=True,
            )
            db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed an administrator user for CareerPilot.")
    parser.add_argument("--email", default=os.getenv("ADMIN_EMAIL", ""))
    parser.add_argument("--name", default=os.getenv("ADMIN_FULL_NAME", "CareerPilot Admin"))
    parser.add_argument("--admin-role", default=os.getenv("ADMIN_RBAC_ROLE", "super_admin"))
    args = parser.parse_args()

    email = args.email or input("Admin email: ").strip()
    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin password (min 8 chars): ")
    user = seed_admin(email=email, full_name=args.name, password=password, admin_role=args.admin_role)
    print(f"Admin account ready: id={user.id} email={user.email} role={user.role} admin_role={user.admin_role}")


if __name__ == "__main__":
    main()
