"""
Secure Administrator Provisioning CLI Tool for StudyOrbit AI.
Creates an active administrator account directly in the PostgreSQL database.

Execution:
    From backend directory:
        python -m app.scripts.create_admin
    From workspace root:
        python backend/app/scripts/create_admin.py
"""

import sys
import os
import argparse
import getpass
import re
from datetime import datetime, timezone

# Ensure backend directory is in sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from sqlalchemy import select
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.user import User
from app.models.student_profile import StudentProfile
from app.core.security import hash_password
from app.services.auth_service import AuthService
from app.services.email_service import email_service

settings = get_settings()


def is_valid_email(email: str) -> bool:
    """Validates standard email syntax."""
    pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    return bool(re.match(pattern, email))


def provision_admin(full_name: str, email: str, password: str, verified: bool = False) -> bool:
    """
    Creates an administrator account in PostgreSQL with Argon2id hashing.
    Preserves all existing student accounts and rejects duplicate admin accounts.
    """
    email = email.strip().lower()
    full_name = full_name.strip()

    if not full_name:
        print("[-] Error: Administrator full name cannot be blank.", file=sys.stderr)
        return False

    if not is_valid_email(email):
        print(f"[-] Error: '{email}' is not a valid email address.", file=sys.stderr)
        return False

    if len(password) < 8:
        print("[-] Error: Password must be at least 8 characters long.", file=sys.stderr)
        return False

    with SessionLocal() as db:
        existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

        if existing:
            if existing.role == "admin":
                print(f"\n[!] Notice: Administrator account '{email}' already exists in PostgreSQL (ID: {existing.id}).")
                confirm = input("    Do you wish to update this administrator's password and name? (y/N): ").strip().lower()
                if confirm not in ("y", "yes"):
                    print("[-] Operation cancelled. No changes were made.")
                    return False

                existing.hashed_password = hash_password(password)
                existing.full_name = full_name
                existing.is_active = True
                existing.is_superuser = True
                if verified:
                    existing.is_email_verified = True
                    existing.email_verified_at = datetime.now(timezone.utc)
                db.commit()
                print(f"\n[+] Success: Administrator '{email}' credentials updated.")
                return True
            else:
                print(f"\n[!] Notice: A student account with email '{email}' already exists in PostgreSQL (ID: {existing.id}).")
                print("    To preserve your separate student account, please use a distinct email address (e.g. admin@studyorbit.ai).")
                confirm = input(f"    Do you really wish to promote '{email}' to 'admin'? (y/N): ").strip().lower()
                if confirm not in ("y", "yes"):
                    print("[-] Operation cancelled. Existing student account was preserved and NOT modified.")
                    return False

                existing.hashed_password = hash_password(password)
                existing.role = "admin"
                existing.full_name = full_name
                existing.is_active = True
                existing.is_superuser = True

                # Preserve verified status if already verified; otherwise prompt/dispatch
                if verified:
                    existing.is_email_verified = True
                    existing.email_verified_at = datetime.now(timezone.utc)
                elif not existing.is_email_verified and settings.EMAIL_VERIFICATION_REQUIRED:
                    raw_token, _ = AuthService.generate_email_verification_token(
                        db, existing.id, purpose="admin_verification"
                    )
                    email_service.send_verification_email(
                        existing.email, existing.full_name, raw_token, role="admin"
                    )
                    print(f"    - Email Verification: Required")
                    print(f"    - Verification Link:  {settings.FRONTEND_URL}/#/verify-email?token={raw_token}")

                db.commit()
                print(f"\n[+] Success: Account '{email}' promoted to System Administrator.")
                return True

        # Create new Administrator account in PostgreSQL
        is_verified = verified
        hashed_pw = hash_password(password)
        new_admin = User(
            email=email,
            hashed_password=hashed_pw,
            full_name=full_name,
            role="admin",
            academic_level="System Governance",
            is_active=True,
            is_superuser=True,
            is_email_verified=is_verified,
            email_verified_at=datetime.now(timezone.utc) if is_verified else None,
        )
        db.add(new_admin)
        db.flush()

        # Create default administration profile
        admin_profile = StudentProfile(
            user_id=new_admin.id,
            course="Platform Administration & System Governance",
            university="StudyOrbit AI Core Infrastructure",
            semester="Administrative Operations",
            academic_year="Staff / Governance",
            target_gpa=4.0,
            current_gpa=4.0,
            daily_available_hours=8,
            topic_difficulty_preference="rigorous",
            learning_goals=["Maintain platform reliability", "Monitor AI agent clusters"],
            preferred_language="en",
            onboarding_completed=True,
        )
        db.add(admin_profile)
        db.commit()
        db.refresh(new_admin)

        raw_token = None
        if not is_verified and settings.EMAIL_VERIFICATION_REQUIRED:
            raw_token, _ = AuthService.generate_email_verification_token(
                db, new_admin.id, purpose="admin_verification"
            )
            email_service.send_verification_email(
                new_admin.email, new_admin.full_name, raw_token, role="admin"
            )

        print(f"\n[+] Success: Administrator account provisioned successfully.")
        print(f"    - User ID:          {new_admin.id}")
        print(f"    - Full Name:        {new_admin.full_name}")
        print(f"    - Email:            {new_admin.email}")
        print(f"    - Role:             {new_admin.role}")
        print(f"    - Superuser:        {new_admin.is_superuser}")
        print(f"    - Status:           Active")
        print(f"    - Email Verified:   {new_admin.is_email_verified}")
        if raw_token:
            print(f"    - Verification Link: {settings.FRONTEND_URL}/#/verify-email?token={raw_token}")
            print(f"    - Notice:           Verification email dispatched. Admin must verify before login.")
        return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Securely provision an administrator account for StudyOrbit AI."
    )
    parser.add_argument("--name", type=str, default=None, help="Administrator full name")
    parser.add_argument("--email", type=str, default=None, help="Administrator email address")
    parser.add_argument("--password", type=str, default=None, help="Administrator password")
    parser.add_argument(
        "--verified",
        action="store_true",
        help="Pre-mark administrator email as verified without requiring token confirmation",
    )

    args = parser.parse_args()

    full_name = args.name
    email = args.email
    password = args.password
    verified = args.verified

    print("=" * 65)
    print("  StudyOrbit AI – Administrator Account Provisioning CLI")
    print("  Secure backend utility for authorized system operators")
    print("=" * 65)

    try:
        # 1. Administrator Full Name
        if not full_name:
            full_name = input("\nEnter administrator full name: ").strip()
            while not full_name:
                print("[-] Full name cannot be empty.")
                full_name = input("Enter administrator full name: ").strip()

        # 2. Administrator Email Address
        if not email:
            email = input("Enter administrator email address: ").strip()
            while not email or not is_valid_email(email):
                print("[-] Please enter a valid email format (e.g. admin@studyorbit.ai).")
                email = input("Enter administrator email address: ").strip()

        # 3. Administrator Password & Confirmation (Masked)
        if not password:
            while True:
                password = getpass.getpass("Enter administrator password (min 8 characters): ")
                if len(password) < 8:
                    print("[-] Password must be at least 8 characters long.")
                    continue

                confirm_pw = getpass.getpass("Confirm administrator password: ")
                if password != confirm_pw:
                    print("[-] Passwords do not match. Please try again.\n")
                    continue
                break

    except (KeyboardInterrupt, EOFError):
        print("\n[-] Provisioning aborted by operator.")
        sys.exit(1)

    success = provision_admin(full_name, email, password, verified=verified)
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
