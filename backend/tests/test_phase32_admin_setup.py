"""
Phase 3.2 Secure Administrator Account Setup & RBAC Verification Tests.
Tests administrator provisioning, common login verification, student access denial,
and unauthorized role tampering prevention.
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password, create_access_token
from app.db.session import SessionLocal
from app.models.user import User
from app.scripts.create_admin import provision_admin


class TestPhase32AdminSetup:
    """Verifies all Phase 3.2 Administrator Security Requirements."""

    def test_cli_admin_provisioning_function(self, client: TestClient) -> None:
        """Verifies that the CLI provisioning utility creates an active admin in PostgreSQL."""
        admin_email = f"cli.admin.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        admin_pass = "CliAdminPass123!"
        admin_name = "CLI Provisioned Admin"

        # Execute provisioning function
        success = provision_admin(admin_name, admin_email, admin_pass)
        assert success is True

        # Verify in PostgreSQL
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == admin_email).first()
            assert user is not None
            assert user.full_name == admin_name
            assert user.role == "admin"
            assert user.is_active is True
            assert user.is_superuser is True

        # Verify login via common endpoint
        resp = client.post("/api/v1/auth/login", json={"email": admin_email, "password": admin_pass})
        assert resp.status_code == 200
        data = resp.json()
        assert data["user"]["role"] == "admin"
        assert data["user"]["email"] == admin_email

    def test_common_login_page_role_differentiation(self, client: TestClient) -> None:
        """
        Verifies that both students and administrators authenticate through the same
        /api/v1/auth/login endpoint, and receive their server-verified database roles.
        """
        # 1. Register student
        student_email = f"stud.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        student_pw = "StudPassword123!"
        client.post(
            "/api/v1/auth/register",
            json={"email": student_email, "full_name": "Common Student", "password": student_pw},
        )

        # 2. Provision admin
        admin_email = f"adm.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        admin_pw = "AdmPassword123!"
        provision_admin("Common Admin", admin_email, admin_pw)

        # 3. Authenticate student through common login endpoint
        stud_resp = client.post("/api/v1/auth/login", json={"email": student_email, "password": student_pw})
        assert stud_resp.status_code == 200
        assert stud_resp.json()["user"]["role"] == "student"

        # 4. Authenticate admin through exact same common login endpoint
        adm_resp = client.post("/api/v1/auth/login", json={"email": admin_email, "password": admin_pw})
        assert adm_resp.status_code == 200
        assert adm_resp.json()["user"]["role"] == "admin"

    def test_student_rejected_from_all_admin_endpoints(self, client: TestClient) -> None:
        """
        Verifies that a student is strictly denied access to every administrative
        endpoint with HTTP 403 Forbidden.
        """
        student_email = f"denied.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        student_pw = "Password123!"
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": student_email, "full_name": "Access Denied Student", "password": student_pw},
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Admin Stats
        stats_resp = client.get("/api/v1/admin/stats", headers=headers)
        assert stats_resp.status_code == 403
        assert stats_resp.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # 2. Admin Users Directory
        users_resp = client.get("/api/v1/admin/users", headers=headers)
        assert users_resp.status_code == 403
        assert users_resp.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # 3. User Activation/Deactivation
        status_resp = client.patch("/api/v1/admin/users/1/status", json={"is_active": False}, headers=headers)
        assert status_resp.status_code == 403
        assert status_resp.json()["error"]["code"] == "FORBIDDEN_ROLE"

    def test_student_cannot_escalate_privileges_via_profile_update(self, client: TestClient) -> None:
        """
        Verifies that passing role='admin' or is_superuser=True in profile updates
        is ignored and does NOT change the user's role in PostgreSQL.
        """
        email = f"tamper.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Tamper Student", "password": "Password123!"},
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Attempt to tamper role via PUT /api/v1/profile/
        tamper_payload = {
            "university": "Tamper University",
            "role": "admin",
            "is_superuser": True,
        }
        client.put("/api/v1/profile/", json=tamper_payload, headers=headers)

        # Verify DB still has role='student'
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == email).first()
            assert user.role == "student"
            assert user.is_superuser is False

        # Verify /auth/me still reports role='student'
        me_resp = client.get("/api/v1/auth/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["role"] == "student"

    def test_existing_student_account_preserved_when_admin_created(self, client: TestClient) -> None:
        """
        Verifies that an operator's existing student account remains active and intact
        when a new administrator account is provisioned with a different email.
        """
        student_email = f"student.personal.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        student_pw = "PersonalPass123!"
        student_name = "Personal Student Account"

        # Create personal student account
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": student_email, "full_name": student_name, "password": student_pw},
        )
        assert reg.status_code == 201

        # Provision a separate administrator account
        admin_email = f"admin.personal.{uuid.uuid4().hex[:8]}@studyorbit.ai"
        admin_pw = "PersonalAdminPass123!"
        admin_name = "Personal Administrator Account"

        provision_admin(admin_name, admin_email, admin_pw)

        # 1. Student account is still active and student role
        stud_login = client.post("/api/v1/auth/login", json={"email": student_email, "password": student_pw})
        assert stud_login.status_code == 200
        assert stud_login.json()["user"]["role"] == "student"
        assert stud_login.json()["user"]["full_name"] == student_name

        # 2. Admin account is active and admin role
        adm_login = client.post("/api/v1/auth/login", json={"email": admin_email, "password": admin_pw})
        assert adm_login.status_code == 200
        assert adm_login.json()["user"]["role"] == "admin"
        assert adm_login.json()["user"]["full_name"] == admin_name
