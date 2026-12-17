"""
Phase 3.6 Automated Integration & Unit Tests.
Verifies authentication behavior with email verification disabled (Phase 3.6 development mode)
and ensures seamless re-activation when email verification is re-enabled (Phase 3.5 mode).

Ensures 100% test isolation using studyorbit_test_db.
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings, Settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User
from app.services.email_service import email_service


class TestPhase36DisabledEmailVerification:
    """
    Test suite verifying authentication with email verification disabled (Phase 3.6).
    """

    @pytest.fixture(autouse=True)
    def setup_method(self):
        email_service.clear_sent_history()
        settings = get_settings()
        # Ensure disabled by default for Phase 3.6
        settings.EMAIL_VERIFICATION_REQUIRED = False
        settings.PASSWORD_RESET_ENABLED = False
        yield
        email_service.clear_sent_history()

    def test_01_registration_grants_immediate_session_when_verification_disabled(
        self, client: TestClient
    ) -> None:
        """
        Requirement 2: When EMAIL_VERIFICATION_REQUIRED=False, newly registered students
        receive an access token immediately and are logged in without email verification.
        Requirement 5: No verification email is dispatched.
        Requirement 7: The user is NOT falsely marked verified in the database.
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False

        email = f"student.p36.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        payload = {
            "email": email,
            "full_name": "Phase36 Immediate Student",
            "password": "SecurePassword123!",
            "course": "B.Tech Computer Science & Engineering",
        }

        resp = client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 201
        data = resp.json()

        # Immediate login tokens granted
        assert data["access_token"] != "", "Expected access token to be issued immediately"
        assert data["refresh_token"] != "", "Expected refresh token to be issued immediately"
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == email

        # Requirement 7: Truth in data - not falsely marked verified
        assert data["user"]["is_email_verified"] is False

        # Verify database record
        with SessionLocal() as db:
            db_user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
            assert db_user is not None
            assert db_user.is_email_verified is False
            assert db_user.email_verified_at is None

        # Requirement 5: Zero emails dispatched
        assert len(email_service.sent_emails) == 0

    def test_02_newly_registered_student_can_log_in_immediately(
        self, client: TestClient
    ) -> None:
        """
        Requirement 2: Student can log in immediately with correct credentials.
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False

        email = f"student.login.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "ValidStudentPassword123!"

        # Register
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Login Student", "password": password},
        )
        assert reg_resp.status_code == 201

        # Log in
        login_resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 200
        data = login_resp.json()
        assert data["access_token"] != ""
        assert data["user"]["email"] == email

    def test_03_existing_unverified_student_can_log_in(
        self, client: TestClient
    ) -> None:
        """
        Requirement 3: Existing unverified student can log in using correct credentials.
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False

        email = f"existing.unverified.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "ExistingPassword123!"

        with SessionLocal() as db:
            user = User(
                email=email,
                full_name="Existing Unverified",
                hashed_password=hash_password(password),
                role="student",
                is_active=True,
                is_email_verified=False,  # Unverified
                email_verified_at=None,
            )
            db.add(user)
            db.commit()

        login_resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 200
        assert login_resp.json()["access_token"] != ""

    def test_04_existing_unverified_admin_can_log_in(
        self, client: TestClient
    ) -> None:
        """
        Requirement 3: Existing unverified administrator can log in using correct credentials.
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False

        email = f"admin.unverified.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "AdminPassword123!"

        with SessionLocal() as db:
            admin = User(
                email=email,
                full_name="Unverified Administrator",
                hashed_password=hash_password(password),
                role="admin",
                is_active=True,
                is_superuser=True,
                is_email_verified=False,  # Unverified
                email_verified_at=None,
            )
            db.add(admin)
            db.commit()

        login_resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 200
        assert login_resp.json()["user"]["role"] == "admin"

    def test_05_security_invariants_preserved_invalid_credentials_rejected(
        self, client: TestClient
    ) -> None:
        """
        Requirement 9: Preserve genuine security.
        - Reject unregistered accounts (401).
        - Reject incorrect passwords (401).
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False

        email = f"student.security.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "RealPassword123!"

        # Register
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Security Student", "password": password},
        )

        # 1. Wrong password
        wrong_pw_resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword123!"},
        )
        assert wrong_pw_resp.status_code == 401
        assert wrong_pw_resp.json()["error"]["code"] == "INVALID_CREDENTIALS"

        # 2. Unregistered account
        unreg_resp = client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent.account@studyorbit.ai", "password": password},
        )
        assert unreg_resp.status_code == 401
        assert unreg_resp.json()["error"]["code"] == "INVALID_CREDENTIALS"

    def test_06_protected_student_routes_accessible_by_unverified_student(
        self, client: TestClient
    ) -> None:
        """
        Requirement 9: Protected routes accept authenticated tokens of unverified students
        when EMAIL_VERIFICATION_REQUIRED=False.
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False

        email = f"student.protected.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "Password123!"

        reg_resp = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Protected Student", "password": password},
        )
        token = reg_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Access /auth/me
        me_resp = client.get("/api/v1/auth/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == email

        # Access /profile/
        prof_resp = client.get("/api/v1/profile/", headers=headers)
        assert prof_resp.status_code == 200

    def test_07_student_strictly_blocked_from_admin_routes(
        self, client: TestClient
    ) -> None:
        """
        Requirement 9: RBAC is maintained; student role cannot access administrator routes.
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False

        email = f"student.rbac.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "RBAC Student", "password": "Password123!"},
        )
        token = reg_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        admin_stats = client.get("/api/v1/admin/stats", headers=headers)
        assert admin_stats.status_code == 403
        assert admin_stats.json()["error"]["code"] == "FORBIDDEN_ROLE"

    def test_08_auth_config_endpoint_reflects_feature_flags(
        self, client: TestClient
    ) -> None:
        """
        Verifies public GET /api/v1/auth/config returns feature flags accurately.
        """
        settings = get_settings()
        settings.EMAIL_VERIFICATION_REQUIRED = False
        settings.PASSWORD_RESET_ENABLED = False

        resp = client.get("/api/v1/auth/config")
        assert resp.status_code == 200
        data = resp.json()
        assert data["email_verification_required"] is False
        assert data["password_reset_enabled"] is False
        assert "registration_enabled" in data

    def test_09_re_enabling_verification_blocks_unverified_login(
        self, client: TestClient
    ) -> None:
        """
        Requirements 8 & 14: Ensure that re-enabling EMAIL_VERIFICATION_REQUIRED=True
        immediately enforces email verification requirement without code modifications.
        """
        settings = get_settings()
        # 1. Register while disabled
        settings.EMAIL_VERIFICATION_REQUIRED = False
        email = f"toggle.student.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "TogglePassword123!"

        reg_resp = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Toggle Student", "password": password},
        )
        assert reg_resp.status_code == 201

        # 2. Re-enable verification
        settings.EMAIL_VERIFICATION_REQUIRED = True

        # 3. Login attempt is now blocked with 403 EMAIL_NOT_VERIFIED
        login_resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 403
        assert login_resp.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"

    def test_10_production_security_guard_enforced(self) -> None:
        """
        Requirement 17: Production security gate.
        Disallowing unverified public registration in production unless explicitly overridden.
        """
        # Production with verification disabled and NO override -> MUST RAISE ValueError
        with pytest.raises(ValueError, match="CRITICAL SECURITY CONFIGURATION ERROR"):
            Settings(
                ENVIRONMENT="production",
                EMAIL_VERIFICATION_REQUIRED=False,
                ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION=False,
            )

        # Production with verification enabled -> VALID
        valid_prod = Settings(
            ENVIRONMENT="production",
            SECRET_KEY="prod-verified-secret-key-at-least-32-chars",
            EMAIL_VERIFICATION_REQUIRED=True,
            ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION=False,
        )
        assert valid_prod.ENVIRONMENT == "production"
        assert valid_prod.EMAIL_VERIFICATION_REQUIRED is True

        # Production with explicit override -> VALID
        override_prod = Settings(
            ENVIRONMENT="production",
            SECRET_KEY="prod-verified-secret-key-at-least-32-chars",
            EMAIL_VERIFICATION_REQUIRED=False,
            ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION=True,
        )
        assert override_prod.ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION is True
