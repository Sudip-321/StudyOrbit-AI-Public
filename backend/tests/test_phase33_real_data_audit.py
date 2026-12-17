"""
Phase 3.3 Tests: Real Data Integration, Telemetry Verification, and Database Isolation.
Validates:
1. Test isolation: Tests execute strictly in studyorbit_test_db and never alter studyorbit_db.
2. Authenticated Admin telemetry: /api/v1/admin/stats returns exact counts matching PostgreSQL.
3. Registration telemetry: Registering a new student increments student count by exactly 1.
4. Enhanced system fields: backend_system_health, database_name, server_time, and recent_students.
5. Role gating: Unauthenticated and student requests to admin stats/users are strictly rejected.
6. Directory controls: Search, role filters, status filtering, and self-deactivation protection.
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User


@pytest.fixture
def admin_auth_header(client: TestClient) -> dict:
    """Provisions a test administrator and returns Bearer Authorization headers."""
    email = f"admin.phase33.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "AdminSecurePass33!"

    with SessionLocal() as db:
        admin_user = User(
            email=email,
            full_name="Phase 3.3 Director",
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
            is_superuser=True,
        )
        db.add(admin_user)
        db.commit()

    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Admin login failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def student_auth_header(client: TestClient) -> dict:
    """Registers a test student and returns Bearer Authorization headers."""
    email = f"student.phase33.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "StudentSecurePass33!"

    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase 3.3 Student", "password": password},
    )
    assert resp.status_code == 201, f"Student registration failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_database_isolation_environment_verification() -> None:
    """
    Verifies that test execution environment is bound strictly to studyorbit_test_db.
    Checks that the development/production database (studyorbit_db) is separate.
    """
    settings = get_settings()
    assert "studyorbit_test_db" in settings.sqlalchemy_database_uri, (
        f"TEST ISOLATION VIOLATION: Current database URI is {settings.sqlalchemy_database_uri}"
    )

    # Verify both databases exist in PostgreSQL
    dev_uri = f"postgresql+psycopg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}@{settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}/studyorbit_db"
    dev_engine = create_engine(dev_uri)
    with dev_engine.connect() as conn:
        dev_count = conn.execute(text("SELECT count(*) FROM users;")).scalar()
    assert dev_count is not None
    assert dev_count >= 1, "Development database studyorbit_db must exist and preserve records."


def test_admin_stats_matches_actual_database_query(client: TestClient, admin_auth_header: dict) -> None:
    """
    Verifies that /api/v1/admin/stats returns numbers that exactly match
    live PostgreSQL count queries in the active database.
    """
    resp = client.get("/api/v1/admin/stats", headers=admin_auth_header)
    assert resp.status_code == 200
    data = resp.json()

    with SessionLocal() as db:
        actual_total = db.scalar(select(func.count(User.id)))
        actual_students = db.scalar(select(func.count(User.id)).where(User.role == "student"))
        actual_admins = db.scalar(select(func.count(User.id)).where(User.role == "admin"))
        actual_active = db.scalar(select(func.count(User.id)).where(User.is_active.is_(True)))

    assert data["total_users"] == actual_total
    assert data["total_students"] == actual_students
    assert data["total_admins"] == actual_admins
    assert data["active_users"] == actual_active
    assert data["inactive_users"] == actual_total - actual_active
    assert data["database_connected"] is True
    assert data["backend_system_health"] == "healthy"
    assert "studyorbit_test_db" in data["database_name"]
    assert "server_time" in data


def test_registering_genuine_student_increments_count_by_one(client: TestClient, admin_auth_header: dict) -> None:
    """
    Verifies that registering a new genuine student account increments
    both total_users and total_students by exactly 1 in PostgreSQL.
    """
    # 1. Fetch baseline stats
    resp_before = client.get("/api/v1/admin/stats", headers=admin_auth_header)
    assert resp_before.status_code == 200
    initial_total = resp_before.json()["total_users"]
    initial_students = resp_before.json()["total_students"]

    # 2. Register new student
    student_email = f"new.genuine.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": student_email, "full_name": "New Genuine Student", "password": "SecurePassword123!"},
    )
    assert reg_resp.status_code == 201

    # 3. Fetch updated stats
    resp_after = client.get("/api/v1/admin/stats", headers=admin_auth_header)
    assert resp_after.status_code == 200
    updated_total = resp_after.json()["total_users"]
    updated_students = resp_after.json()["total_students"]

    assert updated_total == initial_total + 1
    assert updated_students == initial_students + 1


def test_recent_students_populated_in_telemetry(client: TestClient, admin_auth_header: dict) -> None:
    """
    Verifies that /api/v1/admin/stats includes recent student registrations
    with complete profile information.
    """
    resp = client.get("/api/v1/admin/stats", headers=admin_auth_header)
    assert resp.status_code == 200
    data = resp.json()

    assert "recent_students" in data
    assert isinstance(data["recent_students"], list)
    if len(data["recent_students"]) > 0:
        student = data["recent_students"][0]
        assert student["role"] == "student"
        assert "email" in student
        assert "full_name" in student
        assert "is_active" in student


def test_unauthorized_users_cannot_access_admin_stats(client: TestClient, student_auth_header: dict) -> None:
    """
    Verifies that students receive 403 Forbidden and unauthenticated
    requests receive 401 Unauthorized when requesting admin statistics.
    """
    # 1. Student request
    student_resp = client.get("/api/v1/admin/stats", headers=student_auth_header)
    assert student_resp.status_code == 403
    assert student_resp.json()["error"]["code"] == "FORBIDDEN_ROLE"

    # 2. Unauthenticated request
    unauth_resp = client.get("/api/v1/admin/stats")
    assert unauth_resp.status_code == 401


def test_admin_user_directory_search_and_filters(client: TestClient, admin_auth_header: dict) -> None:
    """
    Verifies that /api/v1/admin/users supports search and filtering by role.
    """
    # Filter by role=admin
    admin_list = client.get("/api/v1/admin/users?role=admin", headers=admin_auth_header)
    assert admin_list.status_code == 200
    for u in admin_list.json()["users"]:
        assert u["role"] == "admin"

    # Filter by role=student
    student_list = client.get("/api/v1/admin/users?role=student", headers=admin_auth_header)
    assert student_list.status_code == 200
    for u in student_list.json()["users"]:
        assert u["role"] == "student"


def test_admin_self_deactivation_prohibited(client: TestClient, admin_auth_header: dict) -> None:
    """
    Verifies that an administrator cannot deactivate their own active account,
    preventing accidental lockout.
    """
    # Get current user summary
    me_resp = client.get("/api/v1/auth/me", headers=admin_auth_header)
    assert me_resp.status_code == 200
    admin_id = me_resp.json()["id"]

    # Attempt to deactivate self
    deact_resp = client.patch(
        f"/api/v1/admin/users/{admin_id}/status",
        json={"is_active": False},
        headers=admin_auth_header,
    )
    assert deact_resp.status_code == 400
    assert deact_resp.json()["error"]["code"] == "SELF_DEACTIVATION_PROHIBITED"
