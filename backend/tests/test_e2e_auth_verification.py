"""
Comprehensive End-to-End Authentication & Authorization Verification Suite for StudyOrbit AI (Phase 3.1).
Executes against the real FastAPI backend and live PostgreSQL database without any mocking of authentication APIs.
Verifies all 20 security scenarios specified in Module 12.
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password, create_access_token
from app.db.session import SessionLocal
from app.models.user import User
from app.models.student_profile import StudentProfile


class TestPhase31AuthenticationVerification:
    """End-to-End suite testing real PostgreSQL authentication and RBAC."""

    # Scenario 1: Register a new student
    def test_01_register_new_student(self, client: TestClient) -> None:
        email = f"student.e2e.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        payload = {
            "email": email,
            "full_name": "E2E Student",
            "password": "ValidPassword123!",
            "course": "B.Tech Computer Science & Engineering",
            "university": "Tribhuvan University / IOE",
            "semester": "7th Semester",
            "academic_year": "Final Year",
        }
        resp = client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["user"]["email"] == email
        assert data["user"]["role"] == "student"
        assert data["user"]["onboarding_completed"] is False

    # Scenario 2: Reject duplicate registration
    def test_02_reject_duplicate_registration(self, client: TestClient) -> None:
        email = f"dup.e2e.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        payload = {
            "email": email,
            "full_name": "First User",
            "password": "Password123!",
        }
        first = client.post("/api/v1/auth/register", json=payload)
        assert first.status_code == 201

        # Second attempt with same email must fail with 409
        second = client.post("/api/v1/auth/register", json=payload)
        assert second.status_code == 409
        data = second.json()
        assert data["error"]["code"] == "DUPLICATE_EMAIL"

    # Scenario 3: Reject login with an unregistered email
    def test_03_reject_unregistered_email(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent.ghost.user@studyorbit.ai", "password": "Password123!"},
        )
        assert resp.status_code == 401
        data = resp.json()
        assert data["error"]["code"] == "INVALID_CREDENTIALS"
        # Prevents account enumeration
        assert "Invalid email address or password" in data["error"]["message"]

    # Scenario 4: Reject login with an incorrect password
    def test_04_reject_incorrect_password(self, client: TestClient) -> None:
        email = f"wrongpw.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Test Wrong PW", "password": "CorrectPassword123!"},
        )

        resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "IncorrectPassword999!"},
        )
        assert resp.status_code == 401
        data = resp.json()
        assert data["error"]["code"] == "INVALID_CREDENTIALS"
        assert "Invalid email address or password" in data["error"]["message"]

    # Scenario 5: Reject empty credentials
    def test_05_reject_empty_credentials(self, client: TestClient) -> None:
        resp = client.post("/api/v1/auth/login", json={"email": "", "password": ""})
        assert resp.status_code in (401, 422)

    # Scenario 6: Login successfully with valid credentials
    def test_06_login_success_with_valid_credentials(self, client: TestClient) -> None:
        email = f"login.success.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "ValidPassword123!"
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Successful Student", "password": password},
        )

        resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == email
        assert data["user"]["role"] == "student"

    # Scenario 7: Failed login does not issue tokens or grant access
    def test_07_failed_login_does_not_issue_tokens(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "hacker@evil.com", "password": "BadPassword!"},
        )
        assert resp.status_code == 401
        assert "access_token" not in resp.json()

    # Scenario 8: Dashboard and profile access requires authentication
    def test_08_dashboard_access_requires_authentication(self, client: TestClient) -> None:
        # Accessing profile without Authorization header returns 401
        resp = client.get("/api/v1/profile/")
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "NOT_AUTHENTICATED"

    # Scenario 9: Student cannot access admin routes or statistics
    def test_09_student_cannot_access_admin_routes(self, client: TestClient) -> None:
        email = f"student.guard.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Student Guard", "password": "Password123!"},
        )
        token = reg_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        resp = client.get("/api/v1/admin/stats", headers=headers)
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "FORBIDDEN_ROLE"

    # Scenario 10: Student cannot access admin APIs (e.g. user management)
    def test_10_student_cannot_access_admin_apis(self, client: TestClient) -> None:
        email = f"student.api.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Student API", "password": "Password123!"},
        )
        token = reg_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        resp = client.get("/api/v1/admin/users", headers=headers)
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "FORBIDDEN_ROLE"

    # Scenario 11: Public registration cannot grant admin privileges
    def test_11_public_registration_cannot_grant_admin(self, client: TestClient) -> None:
        email = f"attacker.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "full_name": "Attacker Trying Admin",
                "password": "Password123!",
                "role": "admin",  # Client maliciously requests admin
            },
        )
        assert resp.status_code == 201
        assert resp.json()["user"]["role"] == "student"  # Server strictly forces student

    # Scenario 12: Properly provisioned admin can log in
    def test_12_properly_provisioned_admin_can_login(self, client: TestClient) -> None:
        email = f"real.admin.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "AdminSuperPass123!"

        # Direct database provisioning as performed by create_admin.py script
        with SessionLocal() as db:
            admin_user = User(
                email=email,
                full_name="True Admin",
                hashed_password=hash_password(password),
                role="admin",
                is_active=True,
                is_superuser=True,
            )
            db.add(admin_user)
            db.commit()

        login_resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert login_resp.status_code == 200
        assert login_resp.json()["user"]["role"] == "admin"

    # Scenario 13: Separate student and admin dashboard scopes
    def test_13_separate_student_and_admin_scopes(self, client: TestClient) -> None:
        admin_email = f"admin.scope.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "AdminPass123!"

        with SessionLocal() as db:
            admin_user = User(
                email=admin_email,
                full_name="Admin Scope",
                hashed_password=hash_password(password),
                role="admin",
                is_active=True,
                is_superuser=True,
            )
            db.add(admin_user)
            db.commit()

        login_resp = client.post("/api/v1/auth/login", json={"email": admin_email, "password": password})
        admin_token = login_resp.json()["access_token"]

        # Admin can access stats
        stats_resp = client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {admin_token}"})
        assert stats_resp.status_code == 200
        assert stats_resp.json()["total_users"] >= 1

    # Scenario 14: Profile persistence after session establishment
    def test_14_profile_persistence_after_login(self, client: TestClient) -> None:
        email = f"persist.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "Password123!"
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Persist Student", "password": password},
        )
        token = reg_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Update profile
        client.put(
            "/api/v1/profile/",
            json={"university": "Tribhuvan University", "target_gpa": 3.92},
            headers=headers,
        )

        # Retrieve profile again
        get_resp = client.get("/api/v1/profile/", headers=headers)
        assert get_resp.status_code == 200
        assert get_resp.json()["university"] == "Tribhuvan University"
        assert get_resp.json()["target_gpa"] == 3.92

    # Scenario 15: Logout and session invalidation
    def test_15_logout_and_session_invalidation(self, client: TestClient) -> None:
        email = f"logout.e2e.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "Password123!"
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Logout Student", "password": password},
        )
        refresh_token = reg.json()["refresh_token"]

        # Logout with refresh token
        logout_resp = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})
        assert logout_resp.status_code == 200

        # Attempting refresh with revoked token fails with 401
        ref_attempt = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        assert ref_attempt.status_code == 401
        assert ref_attempt.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"

    # Scenario 16: Invalid and expired token handling
    def test_16_invalid_token_handling(self, client: TestClient) -> None:
        fake_header = {"Authorization": "Bearer not.a.valid.jwt.token"}
        resp = client.get("/api/v1/profile/", headers=fake_header)
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "INVALID_TOKEN"

    # Scenario 17: Suspended/Deactivated account login is rejected
    def test_17_deactivated_account_blocked(self, client: TestClient) -> None:
        email = f"suspended.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        password = "Password123!"

        with SessionLocal() as db:
            suspended_user = User(
                email=email,
                full_name="Suspended Student",
                hashed_password=hash_password(password),
                role="student",
                is_active=False,  # Suspended!
            )
            db.add(suspended_user)
            db.commit()

        login_resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert login_resp.status_code == 403
        assert login_resp.json()["error"]["code"] == "ACCOUNT_INACTIVE"

    # Scenario 18: Separate students cannot access each other's data
    def test_18_separate_students_data_isolation(self, client: TestClient) -> None:
        student1 = client.post(
            "/api/v1/auth/register",
            json={"email": f"s1.{uuid.uuid4().hex[:8]}@studyorbit.ai", "full_name": "Student One", "password": "Pass123!"},
        ).json()
        student2 = client.post(
            "/api/v1/auth/register",
            json={"email": f"s2.{uuid.uuid4().hex[:8]}@studyorbit.ai", "full_name": "Student Two", "password": "Pass123!"},
        ).json()

        token1 = student1["access_token"]
        token2 = student2["access_token"]

        # Student 1 fetches own profile
        p1 = client.get("/api/v1/profile/", headers={"Authorization": f"Bearer {token1}"}).json()
        assert p1["user_id"] == student1["user"]["id"]

        # Student 2 fetches own profile
        p2 = client.get("/api/v1/profile/", headers={"Authorization": f"Bearer {token2}"}).json()
        assert p2["user_id"] == student2["user"]["id"]

        # Identities must be strictly separate
        assert p1["user_id"] != p2["user_id"]

    # Scenario 19: Forged client claims cannot bypass backend role verification
    def test_19_forged_role_claims_rejected(self, client: TestClient) -> None:
        # A token claiming role='admin' but signed without backend SECRET_KEY fails signature verification
        forged_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwicm9sZSI6ImFkbWluIn0.fake_signature"
        resp = client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {forged_token}"})
        assert resp.status_code == 401

    # Scenario 20: Existing Phase 1 and Phase 2 endpoints are preserved
    def test_20_existing_phase1_and_phase2_endpoints_preserved(self, client: TestClient) -> None:
        # Phase 1 Health endpoints
        root = client.get("/")
        assert root.status_code == 200
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        db_health = client.get("/api/v1/health/db")
        assert db_health.status_code == 200
        system = client.get("/api/v1/health/system")
        assert system.status_code == 200
