"""
Administration & Role-Based Access Control Tests for StudyOrbit AI.
Verifies that student accounts cannot access admin endpoints (403 Forbidden),
while authenticated administrators can view stats, list users, and update account active status.
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User


@pytest.fixture
def test_admin_token(client: TestClient) -> str:
    """Provisions a unique administrator in DB and returns Bearer access token."""
    email = f"admin.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "AdminSecurePass123!"

    with SessionLocal() as db:
        admin_user = User(
            email=email,
            full_name="Test Administrator",
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
            is_superuser=True,
        )
        db.add(admin_user)
        db.commit()

    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


@pytest.fixture
def test_student_token(client: TestClient) -> str:
    """Registers a unique student in DB and returns Bearer access token."""
    email = f"student.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "StudentSecurePass123!"

    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test Student", "password": password},
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


def test_student_cannot_access_admin_stats(client: TestClient, test_student_token: str) -> None:
    """Verifies that students are strictly rejected from admin stats with 403 Forbidden."""
    headers = {"Authorization": f"Bearer {test_student_token}"}
    resp = client.get("/api/v1/admin/stats", headers=headers)
    assert resp.status_code == 403
    data = resp.json()
    assert data["error"]["code"] == "FORBIDDEN_ROLE"


def test_student_cannot_access_admin_users(client: TestClient, test_student_token: str) -> None:
    """Verifies that students are strictly rejected from admin user list with 403 Forbidden."""
    headers = {"Authorization": f"Bearer {test_student_token}"}
    resp = client.get("/api/v1/admin/users", headers=headers)
    assert resp.status_code == 403
    data = resp.json()
    assert data["error"]["code"] == "FORBIDDEN_ROLE"


def test_admin_can_access_stats(client: TestClient, test_admin_token: str) -> None:
    """Verifies that an administrator receives authentic PostgreSQL telemetry."""
    headers = {"Authorization": f"Bearer {test_admin_token}"}
    resp = client.get("/api/v1/admin/stats", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "total_users" in data
    assert data["total_users"] >= 1
    assert data["total_admins"] >= 1
    assert data["database_connected"] is True
    assert "database_latency_ms" in data


def test_admin_can_list_and_search_users(client: TestClient, test_admin_token: str) -> None:
    """Verifies that an administrator can paginate, search, and inspect user profiles."""
    headers = {"Authorization": f"Bearer {test_admin_token}"}
    resp = client.get("/api/v1/admin/users?page=1&limit=10", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "users" in data
    assert "total" in data
    assert data["page"] == 1
    assert len(data["users"]) > 0


def test_admin_account_status_toggle_and_login_blocking(client: TestClient, test_admin_token: str) -> None:
    """
    Verifies that deactivating a user account:
    1. Updates active status in DB
    2. Prevents the user from subsequent login attempts (403 ACCOUNT_INACTIVE)
    """
    admin_headers = {"Authorization": f"Bearer {test_admin_token}"}
    student_email = f"deactivate.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    student_pw = "StudentPassword123!"

    # 1. Register student
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": student_email, "full_name": "Target Student", "password": student_pw},
    )
    assert reg_resp.status_code == 201
    student_id = reg_resp.json()["user"]["id"]

    # 2. Admin deactivates student
    deact_resp = client.patch(
        f"/api/v1/admin/users/{student_id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False

    # 3. Student login now rejected with 403 Forbidden
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": student_email, "password": student_pw},
    )
    assert login_resp.status_code == 403
    assert login_resp.json()["error"]["code"] == "ACCOUNT_INACTIVE"

    # 4. Admin reactivates student
    react_resp = client.patch(
        f"/api/v1/admin/users/{student_id}/status",
        json={"is_active": True},
        headers=admin_headers,
    )
    assert react_resp.status_code == 200
    assert react_resp.json()["is_active"] is True

    # 5. Student login succeeds again
    login_retry = client.post(
        "/api/v1/auth/login",
        json={"email": student_email, "password": student_pw},
    )
    assert login_retry.status_code == 200
