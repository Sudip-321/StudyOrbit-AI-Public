"""
Phase 3.5 Comprehensive Email Verification and Account Security Tests.
Tests student & admin verification workflows, token lifecycle, rate-limiting cooldowns,
and email dispatch in the isolated studyorbit_test_db.
"""

import uuid
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.user import User
from app.models.email_verification_token import EmailVerificationToken
from app.services.email_service import email_service
from app.services.auth_service import AuthService
from app.scripts.create_admin import provision_admin
from app.scripts.verify_operator_email import verify_account, verify_all_genuine

settings = get_settings()


@pytest.fixture(autouse=True)
def setup_email_tests():
    """Ensure email service history is clean and verification is enabled for these tests."""
    email_service.clear_sent_history()
    original_setting = settings.EMAIL_VERIFICATION_REQUIRED
    settings.EMAIL_VERIFICATION_REQUIRED = True
    yield
    settings.EMAIL_VERIFICATION_REQUIRED = original_setting
    email_service.clear_sent_history()


def get_error(resp) -> dict:
    """Helper to extract error dictionary from response."""
    data = resp.json()
    return data.get("error", data)


def test_student_registration_requires_email_verification(client: TestClient) -> None:
    """Verifies that registration marks student unverified, dispatches email, and does not issue active tokens."""
    email = f"student.verify.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    payload = {
        "email": email,
        "full_name": "Unverified Student",
        "password": "SecurePassword123!",
        "course": "B.Tech Computer Science",
        "university": "State University",
        "semester": "7th Semester",
        "academic_year": "Final Year",
    }

    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201
    data = resp.json()

    assert data["user"]["email"] == email
    assert data["user"]["is_email_verified"] is False
    assert data["access_token"] == ""  # Tokens not issued until verified
    assert "verification" in data["message"].lower()

    # Verify email was dispatched
    assert len(email_service.sent_emails) == 1
    sent = email_service.sent_emails[0]
    assert sent["to"] == email
    assert sent["metadata"]["purpose"] == "email_verification"
    assert "token" in sent["metadata"]

    raw_token = sent["metadata"]["token"]

    # Verify database state
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        assert user is not None
        assert user.is_email_verified is False
        assert user.email_verified_at is None

        token_record = db.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id)
        ).scalar_one_or_none()
        assert token_record is not None
        assert token_record.is_consumed is False
        assert token_record.expires_at > datetime.now(timezone.utc)


def test_unverified_student_cannot_login(client: TestClient) -> None:
    """Verifies that an unverified student login attempt is rejected with 403 EMAIL_NOT_VERIFIED."""
    email = f"unverified.login.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "SecurePassword123!"

    # Register
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Pending Student",
            "password": password,
        },
    )

    # Attempt Login
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 403
    error_data = login_resp.json()
    err_obj = error_data.get("error", error_data)
    assert err_obj["code"] == "EMAIL_NOT_VERIFIED"
    assert "verified" in err_obj["message"].lower()


def test_verify_email_endpoint_consumes_token_and_activates_account(client: TestClient) -> None:
    """Verifies that POST /auth/verify-email consumes the single-use token and enables login."""
    email = f"student.activate.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "SecurePassword123!"

    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Active Student", "password": password},
    )

    raw_token = email_service.sent_emails[0]["metadata"]["token"]
    email_service.clear_sent_history()

    # Verify email via POST
    verify_resp = client.post(
        "/api/v1/auth/verify-email",
        json={"token": raw_token},
    )
    assert verify_resp.status_code == 200
    verify_data = verify_resp.json()
    assert verify_data["success"] is True
    assert verify_data["user"]["is_email_verified"] is True

    # Confirmation email should be sent
    assert len(email_service.sent_emails) == 1
    assert email_service.sent_emails[0]["metadata"]["purpose"] == "verification_success"

    # Now login must succeed
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    assert login_data["access_token"] != ""
    assert login_data["user"]["is_email_verified"] is True


def test_already_consumed_token_is_rejected(client: TestClient) -> None:
    """Verifies that a consumed verification token cannot be reused."""
    email = f"reuse.token.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "SecurePassword123!"

    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Token Tester", "password": password},
    )
    raw_token = email_service.sent_emails[0]["metadata"]["token"]

    # First consumption
    first = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert first.status_code == 200

    # Second consumption attempt
    second = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert second.status_code == 400
    assert get_error(second)["code"] == "TOKEN_ALREADY_USED"


def test_expired_verification_token_is_rejected(client: TestClient) -> None:
    """Verifies that an expired verification token returns 400 TOKEN_EXPIRED."""
    email = f"expired.token.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "SecurePassword123!"

    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Expired Student", "password": password},
    )
    raw_token = email_service.sent_emails[0]["metadata"]["token"]

    # Backdate token expiration in DB
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalar_one()
        token_rec = db.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id)
        ).scalar_one()
        token_rec.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()

    resp = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert resp.status_code == 400
    assert get_error(resp)["code"] == "TOKEN_EXPIRED"


def test_invalid_token_returns_not_found(client: TestClient) -> None:
    """Verifies that a random invalid token returns 404 TOKEN_NOT_FOUND."""
    resp = client.post(
        "/api/v1/auth/verify-email",
        json={"token": "non_existent_token_string_1234567890"},
    )
    assert resp.status_code == 404
    assert get_error(resp)["code"] == "TOKEN_NOT_FOUND"


def test_resend_verification_with_cooldown(client: TestClient) -> None:
    """Verifies that resend dispatches a new token and enforces a 60-second cooldown."""
    email = f"cooldown.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Cooldown Tester", "password": "SecurePassword123!"},
    )

    # Immediately try to resend
    first_resend = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": email},
    )
    assert first_resend.status_code == 429
    assert get_error(first_resend)["code"] == "RESEND_COOLDOWN_ACTIVE"
    assert "retry_after_seconds" in get_error(first_resend)["details"]

    # Backdate latest token to simulate cooldown passing
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalar_one()
        tokens = db.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id)
        ).scalars().all()
        for t in tokens:
            t.created_at = datetime.now(timezone.utc) - timedelta(seconds=70)
        db.commit()

    # Now resend succeeds
    email_service.clear_sent_history()
    second_resend = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": email},
    )
    assert second_resend.status_code == 200
    assert len(email_service.sent_emails) == 1
    assert email_service.sent_emails[0]["to"] == email


def test_resend_for_non_existent_email_does_not_leak_enumeration(client: TestClient) -> None:
    """Verifies that requesting resend for non-existent email returns generic success."""
    resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "nobody_exists_here_xyz@studyorbit.ai"},
    )
    assert resp.status_code == 200
    assert resp.json()["success"] is True


def test_admin_provisioning_and_verification(client: TestClient) -> None:
    """Verifies administrator provisioning CLI creates unverified admin by default and verified with flag."""
    admin_email_1 = f"admin.cli.test.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    admin_pw = "SuperSecureAdminPassword123!"

    email_service.clear_sent_history()
    # Default provisioning (requires verification)
    success = provision_admin(
        full_name="CLI Admin 1",
        email=admin_email_1,
        password=admin_pw,
        verified=False,
    )
    assert success is True
    assert len(email_service.sent_emails) == 1
    admin_token = email_service.sent_emails[0]["metadata"]["token"]

    # Login should fail before verification
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": admin_email_1, "password": admin_pw},
    )
    assert login_resp.status_code == 403
    assert get_error(login_resp)["code"] == "EMAIL_NOT_VERIFIED"

    # Verify admin email
    verify_resp = client.post(
        "/api/v1/auth/verify-email",
        json={"token": admin_token},
    )
    assert verify_resp.status_code == 200

    # Login now succeeds and grants admin role
    login_resp_2 = client.post(
        "/api/v1/auth/login",
        json={"email": admin_email_1, "password": admin_pw},
    )
    assert login_resp_2.status_code == 200
    assert login_resp_2.json()["user"]["role"] == "admin"
    assert login_resp_2.json()["user"]["is_email_verified"] is True

    # Pre-verified provisioning
    admin_email_2 = f"admin.cli.preverified.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    success_2 = provision_admin(
        full_name="CLI Preverified Admin",
        email=admin_email_2,
        password=admin_pw,
        verified=True,
    )
    assert success_2 is True

    login_resp_3 = client.post(
        "/api/v1/auth/login",
        json={"email": admin_email_2, "password": admin_pw},
    )
    assert login_resp_3.status_code == 200
    assert login_resp_3.json()["user"]["is_email_verified"] is True


def test_operator_verification_utility(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifies that verify_operator_email utility safely verifies synthetic accounts via args or env."""
    test_email = f"operator.util.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    env_email = f"operator.env.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    with SessionLocal() as db:
        for addr in (test_email, env_email):
            db.add(
                User(
                    email=addr,
                    full_name="Operator Utility Test",
                    hashed_password="some_hashed_password",
                    role="admin",
                    is_active=True,
                    is_email_verified=False,
                )
            )
        db.commit()

    # Single-account verification utility
    ok = verify_account(test_email, send_email=False)
    assert ok is True

    # Empty env/args returns 0 safely without mutating accounts
    monkeypatch.delenv("STUDYORBIT_OPERATOR_EMAILS", raising=False)
    assert verify_all_genuine(send_emails=False) == 0

    # Batch verification via environment variable using synthetic test-only email
    monkeypatch.setenv("STUDYORBIT_OPERATOR_EMAILS", f" {env_email} , {env_email} ")
    verified_count = verify_all_genuine(send_emails=False)
    assert verified_count == 1

    with SessionLocal() as db:
        for addr in (test_email, env_email):
            user_check = db.execute(select(User).where(User.email == addr)).scalar_one()
            assert user_check.is_email_verified is True
            assert user_check.email_verified_at is not None
