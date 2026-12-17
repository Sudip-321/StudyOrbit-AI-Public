"""
Operator Account Email Verification Utility for StudyOrbit AI.
Safely inspects, updates, or dispatches verification links for configured operator accounts
without risking account lockout or accidental database corruption.

Execution:
    From backend directory:
        python -m app.scripts.verify_operator_email --status
        python -m app.scripts.verify_operator_email --email operator@studyorbit.ai
        python -m app.scripts.verify_operator_email --verify-all-genuine --emails admin1@studyorbit.ai,admin2@studyorbit.ai
    Or via environment variable:
        STUDYORBIT_OPERATOR_EMAILS=admin1@studyorbit.ai,admin2@studyorbit.ai python -m app.scripts.verify_operator_email --verify-all-genuine
"""

import sys
import os
import argparse
from datetime import datetime, timezone
from typing import List, Optional, Sequence, Union

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from sqlalchemy import select
from app.db.session import SessionLocal
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.email_service import email_service
from app.core.config import get_settings

settings = get_settings()

OPERATOR_EMAILS_ENV_VAR = "STUDYORBIT_OPERATOR_EMAILS"


def get_operator_emails(
    explicit_emails: Optional[Union[str, Sequence[str]]] = None,
) -> List[str]:
    """
    Resolves configured operator emails from explicit CLI/function arguments or the
    STUDYORBIT_OPERATOR_EMAILS environment variable (comma-separated).
    Returns normalized, deduplicated lowercase email strings.
    """
    raw_items: List[str] = []
    if explicit_emails is not None:
        if isinstance(explicit_emails, str):
            raw_items.extend(explicit_emails.split(","))
        else:
            for item in explicit_emails:
                raw_items.extend(str(item).split(","))
    else:
        env_val = os.getenv(OPERATOR_EMAILS_ENV_VAR, "")
        if env_val:
            raw_items.extend(env_val.split(","))

    normalized: List[str] = []
    seen = set()
    for item in raw_items:
        cleaned = item.strip().lower()
        if cleaned and "@" in cleaned and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
    return normalized


def display_operator_status() -> None:
    """Displays current verification status for all accounts in the database."""
    print("=" * 75)
    print("  StudyOrbit AI – Operator Account Email Verification Status")
    print("=" * 75)

    with SessionLocal() as db:
        users = db.execute(select(User).order_by(User.id)).scalars().all()
        if not users:
            print("No accounts found in database.")
            return

        print(f"{'ID':<6} {'Email':<30} {'Role':<10} {'Active':<8} {'Verified':<10} {'Verified At'}")
        print("-" * 75)
        for u in users:
            verified_str = "YES ✓" if u.is_email_verified else "NO ✗"
            verified_at = u.email_verified_at.strftime("%Y-%m-%d %H:%M") if u.email_verified_at else "Never"
            print(f"{u.id:<6} {u.email:<30} {u.role:<10} {str(u.is_active):<8} {verified_str:<10} {verified_at}")
    print("=" * 75 + "\n")


def verify_account(email: str, send_email: bool = False) -> bool:
    """Verifies a single operator account or dispatches a verification email."""
    email = email.strip().lower()
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if not user:
            print(f"[-] Error: Account with email '{email}' not found.", file=sys.stderr)
            return False

        if send_email:
            raw_token, _ = AuthService.generate_email_verification_token(
                db, user.id, purpose=f"{user.role}_verification"
            )
            email_service.send_verification_email(
                user.email, user.full_name, raw_token, role=user.role
            )
            print(f"[+] Verification email dispatched to {user.email}.")
            print(f"    Verification Link: {settings.FRONTEND_URL}/#/verify-email?token={raw_token}")
            return True

        user.is_email_verified = True
        user.email_verified_at = datetime.now(timezone.utc)
        db.commit()
        print(f"[+] Account '{email}' (ID: {user.id}) marked as VERIFIED ✓ in PostgreSQL.")
        return True


def verify_all_genuine(
    send_emails: bool = False,
    operator_emails: Optional[Union[str, Sequence[str]]] = None,
) -> int:
    """Safely marks configured operator accounts as verified."""
    targets = get_operator_emails(operator_emails)
    if not targets:
        print(
            f"[!] No operator emails specified. Pass --emails or set {OPERATOR_EMAILS_ENV_VAR}.",
            file=sys.stderr,
        )
        return 0

    count = 0
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        for email in targets:
            user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
            if not user:
                continue

            if send_emails:
                raw_token, _ = AuthService.generate_email_verification_token(
                    db, user.id, purpose=f"{user.role}_verification"
                )
                email_service.send_verification_email(
                    user.email, user.full_name, raw_token, role=user.role
                )
                print(f"[+] Dispatched link to {user.email}: {settings.FRONTEND_URL}/#/verify-email?token={raw_token}")
            else:
                user.is_email_verified = True
                user.email_verified_at = now
                count += 1
                print(f"[+] Verified operator account: {user.email} (ID: {user.id}, Role: {user.role})")

        db.commit()

    if not send_emails:
        print(f"\n[+] Successfully verified {count} configured operator account(s).")
    return count


def main() -> None:
    parser = argparse.ArgumentParser(
        description="StudyOrbit AI – Operator Email Verification & Migration Tool"
    )
    parser.add_argument("--status", action="store_true", help="Display verification status of accounts")
    parser.add_argument("--email", type=str, default=None, help="Verify specific account by email")
    parser.add_argument("--emails", type=str, default=None, help="Comma-separated operator emails for --verify-all-genuine")
    parser.add_argument("--verify-all-genuine", action="store_true", help="Mark configured operator accounts as verified")
    parser.add_argument("--send-email", action="store_true", help="Dispatch email verification link rather than instant marking")

    args = parser.parse_args()

    if args.status or (not args.email and not args.verify_all_genuine):
        display_operator_status()

    if args.email:
        verify_account(args.email, send_email=args.send_email)
        display_operator_status()

    elif args.verify_all_genuine:
        verify_all_genuine(send_emails=args.send_email, operator_emails=args.emails)
        display_operator_status()


if __name__ == "__main__":
    main()
