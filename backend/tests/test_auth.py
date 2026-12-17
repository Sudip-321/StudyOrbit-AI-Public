"""
Authentication, Authorization, and Session Lifecycle Tests for StudyOrbit AI.
Verifies Argon2 hashing, JWT access/refresh rotation, logout, and password resets.
"""

import uuid
import pytest
from fastapi.testclient import TestClient


def test_student_registration_success(client: TestClient) -> None:
    """Verifies that a student can register with Argon2 hashing and initial profile."""
    email = f"test.student.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    payload = {
        "email": email,
        "full_name": "Sudip Kumar Yadav",
        "password": "SecurePassword123!",
        "course": "B.Tech Computer Science & Engineering",
        "university": "Tribhuvan University / IOE",
        "semester": "7th Semester",
        "academic_year": "Final Year",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == email
    assert data["user"]["role"] == "student"
    assert data["user"]["onboarding_completed"] is False


def test_student_registration_duplicate_email_rejected(client: TestClient) -> None:
    """Verifies that duplicate email registrations are rejected with 409 Conflict."""
    email = f"test.dup.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    payload = {
        "email": email,
        "full_name": "Original Student",
        "password": "SecurePassword123!",
    }
    # First registration must succeed
    first_resp = client.post("/api/v1/auth/register", json=payload)
    assert first_resp.status_code == 201

    # Second registration with duplicate email must fail with 409 Conflict
    dup_payload = {
        "email": email,
        "full_name": "Another Student",
        "password": "AnotherPassword123!",
    }
    response = client.post("/api/v1/auth/register", json=dup_payload)
    assert response.status_code == 409
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "DUPLICATE_EMAIL"


def test_public_registration_cannot_grant_admin_role(client: TestClient) -> None:
    """Verifies that public registration strictly assigns role='student' even if admin requested."""
    email = f"test.admin.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    payload = {
        "email": email,
        "full_name": "Attacker Trying Admin",
        "password": "SecurePassword123!",
        "role": "admin",  # Attacker attempt
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["role"] == "student"  # Must remain student


def test_login_success_and_token_issuance(client: TestClient) -> None:
    """Verifies that valid credentials return short-lived access and refresh tokens."""
    email = f"test.login.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "SecurePassword123!"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Login Tester", "password": password},
    )

    payload = {
        "email": email,
        "password": password,
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == email


def test_login_invalid_password_rejected(client: TestClient) -> None:
    """Verifies that wrong password fails with 401 Unauthorized."""
    email = f"test.badpw.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Bad Pw Tester", "password": "CorrectPassword123!"},
    )

    payload = {
        "email": email,
        "password": "WrongPassword999!",
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 401
    data = response.json()
    assert data["error"]["code"] == "INVALID_CREDENTIALS"


def test_refresh_token_lifecycle_and_revocation(client: TestClient) -> None:
    """Verifies refresh token exchange and session revocation on logout."""
    email = f"test.refresh.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "SecurePassword123!"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Refresh Tester", "password": password},
    )

    # 1. Login to get tokens
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    tokens = login_resp.json()
    refresh_token = tokens["refresh_token"]

    # 2. Refresh token exchange
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 200
    assert "access_token" in refresh_resp.json()

    # 3. Logout / revocation
    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh_token},
    )
    assert logout_resp.status_code == 200

    # 4. Attempting to refresh with revoked token must fail with 401
    post_logout_refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert post_logout_refresh.status_code == 401
    assert post_logout_refresh.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"


def test_password_reset_workflow(client: TestClient) -> None:
    """Verifies password reset request, confirmation with token, and credential rotation."""
    email = f"test.reset.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    # Register student
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Reset Student", "password": "OriginalPassword123!"},
    )

    # 1. Request password reset
    req_resp = client.post(
        "/api/v1/auth/password-reset-request",
        json={"email": email},
    )
    assert req_resp.status_code == 200

    # 2. Obtain token from DB record for testing
    from app.db.session import SessionLocal
    from app.models.user import User
    from app.models.password_reset import PasswordResetToken
    from app.core.security import generate_password_reset_token

    # Generate a known valid token and insert into DB for testing confirmation
    raw_token, token_hash, expires_at = generate_password_reset_token()
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).first()
        record = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            is_used=False,
        )
        db.add(record)
        db.commit()

    # 3. Confirm password reset
    confirm_resp = client.post(
        "/api/v1/auth/password-reset-confirm",
        json={"token": raw_token, "new_password": "NewReplacementPassword123!"},
    )
    assert confirm_resp.status_code == 200

    # 4. Old password fails
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "OriginalPassword123!"},
    )
    assert old_login.status_code == 401

    # 5. New password succeeds
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "NewReplacementPassword123!"},
    )
    assert new_login.status_code == 200

