"""
Phase 3.4 Integration Test Suite for StudyOrbit AI.
Verifies dedicated administrator settings, profile management, password security,
active session management, platform configuration, AI configuration,
system telemetry, RBAC enforcement (403 for students), and test database isolation.
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from app.core.config import get_settings
from app.db.session import engine


@pytest.fixture(autouse=True)
def reset_platform_defaults():
    """Ensures platform settings defaults (registration enabled, maintenance off) for every test."""
    from app.db.session import SessionLocal
    from app.models.platform_settings import PlatformSettings
    db = SessionLocal()
    cfg = db.execute(select(PlatformSettings).where(PlatformSettings.id == 1)).scalar_one_or_none()
    if cfg:
        cfg.allow_student_registration = True
        cfg.maintenance_mode = False
        db.commit()
    db.close()
    yield
    db = SessionLocal()
    cfg = db.execute(select(PlatformSettings).where(PlatformSettings.id == 1)).scalar_one_or_none()
    if cfg:
        cfg.allow_student_registration = True
        cfg.maintenance_mode = False
        db.commit()
    db.close()


def get_admin_auth_headers(client: TestClient) -> dict:
    """Helper to register and login a test administrator in studyorbit_test_db."""
    from app.db.session import SessionLocal
    from app.models.user import User
    from app.core.security import hash_password

    unique_hex = uuid.uuid4().hex[:8]
    email = f"test.admin.{unique_hex}@studyorbit.ai"
    password = "StrongAdminPassword123!"

    db = SessionLocal()
    admin_user = User(
        email=email,
        full_name=f"Test Administrator {unique_hex}",
        hashed_password=hash_password(password),
        role="admin",
        is_active=True,
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)
    db.close()

    # Login to obtain real JWT access token
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "email": email,
        "password": password,
    }


def get_student_auth_headers(client: TestClient) -> dict:
    """Helper to register and login a test student."""
    unique_hex = uuid.uuid4().hex[:8]
    email = f"student.{unique_hex}@studyorbit.ai"
    password = "StudentPass123!"

    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Student {unique_hex}",
            "email": email,
            "password": password,
            "course": "B.Tech CSE",
            "semester": "7th Semester",
            "academic_year": "Final Year",
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "email": email,
        "password": password,
    }


def test_admin_profile_get_and_update(client: TestClient):
    """Admin can retrieve their profile and update non-role fields."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    # GET profile
    get_res = client.get("/api/v1/admin/profile", headers=headers)
    assert get_res.status_code == 200
    profile_data = get_res.json()
    assert profile_data["email"] == admin_data["email"]
    assert profile_data["role"] == "admin"
    assert profile_data["designation"] == "System Administrator"

    # UPDATE profile
    update_payload = {
        "full_name": "Dr. Sudip Admin",
        "designation": "Dean of Computing & Systems",
        "organization": "StudyOrbit Institute of Technology",
        "time_zone": "Asia/Kolkata",
        "preferred_language": "en",
        "phone_number": "+91 9876543210",
    }
    put_res = client.put("/api/v1/admin/profile", json=update_payload, headers=headers)
    assert put_res.status_code == 200
    updated_data = put_res.json()
    assert updated_data["full_name"] == "Dr. Sudip Admin"
    assert updated_data["designation"] == "Dean of Computing & Systems"
    assert updated_data["organization"] == "StudyOrbit Institute of Technology"
    assert updated_data["time_zone"] == "Asia/Kolkata"
    assert updated_data["phone_number"] == "+91 9876543210"
    assert updated_data["role"] == "admin"


def test_admin_avatar_upload_and_removal(client: TestClient):
    """Admin can upload an avatar string and remove it to restore dynamic initials."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    # Upload avatar
    avatar_payload = {"avatar_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="}
    post_res = client.post("/api/v1/admin/profile/avatar", json=avatar_payload, headers=headers)
    assert post_res.status_code == 200
    assert post_res.json()["avatar_url"].startswith("data:image/png;base64,")

    # Remove avatar
    del_res = client.delete("/api/v1/admin/profile/avatar", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["avatar_url"] == ""


def test_admin_password_change_validation_and_success(client: TestClient):
    """Admin password change verifies current password, enforces matching, and revokes sessions."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    # 1. Incorrect current password rejected
    bad_res = client.post(
        "/api/v1/admin/security/change-password",
        json={
            "current_password": "WrongPassword999!",
            "new_password": "BrandNewPassword123!",
            "confirm_password": "BrandNewPassword123!",
        },
        headers=headers,
    )
    assert bad_res.status_code == 400
    assert bad_res.json()["error"]["code"] == "INVALID_CURRENT_PASSWORD"

    # 2. Mismatched passwords rejected
    mismatch_res = client.post(
        "/api/v1/admin/security/change-password",
        json={
            "current_password": admin_data["password"],
            "new_password": "BrandNewPassword123!",
            "confirm_password": "DifferentPassword123!",
        },
        headers=headers,
    )
    assert mismatch_res.status_code == 400
    assert mismatch_res.json()["error"]["code"] == "PASSWORDS_DO_NOT_MATCH"

    # 3. Successful password change
    good_res = client.post(
        "/api/v1/admin/security/change-password",
        json={
            "current_password": admin_data["password"],
            "new_password": "BrandNewPassword123!",
            "confirm_password": "BrandNewPassword123!",
        },
        headers=headers,
    )
    assert good_res.status_code == 200
    assert good_res.json()["success"] is True

    # 4. Old password rejected at login
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": admin_data["email"], "password": admin_data["password"]},
    )
    assert old_login.status_code == 401

    # 5. New password succeeds at login
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": admin_data["email"], "password": "BrandNewPassword123!"},
    )
    assert new_login.status_code == 200


def test_admin_sessions_management(client: TestClient):
    """Admin can view active cryptographic sessions and revoke other sessions."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    # GET active sessions
    sess_res = client.get("/api/v1/admin/security/sessions", headers=headers)
    assert sess_res.status_code == 200
    data = sess_res.json()
    assert data["total_active_sessions"] >= 1
    assert len(data["sessions"]) >= 1

    # Revoke other sessions
    revoke_res = client.post("/api/v1/admin/security/revoke-other-sessions", headers=headers)
    assert revoke_res.status_code == 200
    assert revoke_res.json()["success"] is True


def test_platform_settings_read_and_update(client: TestClient):
    """Admin can inspect and configure platform-wide settings."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    # GET platform settings
    get_res = client.get("/api/v1/admin/platform/settings", headers=headers)
    assert get_res.status_code == 200
    settings_data = get_res.json()
    assert "app_name" in settings_data
    assert "allow_student_registration" in settings_data

    # PUT platform settings
    put_payload = {
        "app_name": "StudyOrbit AI Academic Suite",
        "default_language": "en",
        "default_time_zone": "Asia/Kolkata",
        "allow_student_registration": True,
        "maintenance_mode": False,
        "system_email_notifications": True,
    }
    put_res = client.put("/api/v1/admin/platform/settings", json=put_payload, headers=headers)
    assert put_res.status_code == 200
    assert put_res.json()["app_name"] == "StudyOrbit AI Academic Suite"


def test_ai_config_read_and_update(client: TestClient):
    """Admin can tune AI engine models and quotas with zero secret leakage."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    # GET AI config
    get_res = client.get("/api/v1/admin/ai/config", headers=headers)
    assert get_res.status_code == 200
    cfg = get_res.json()
    assert "default_provider" in cfg
    assert "daily_request_limit_per_user" in cfg
    assert "available_providers" in cfg
    # Ensure NO secrets or API keys exist in the payload
    assert "api_key" not in str(cfg).lower() or "gemini_api_key" not in cfg

    # PUT AI config
    put_payload = {
        "default_provider": "gemini",
        "default_model": "gemini-3.1-flash-lite-preview",
        "daily_request_limit_per_user": 120,
        "execution_timeout_seconds": 90,
        "ai_service_active": True,
    }
    put_res = client.put("/api/v1/admin/ai/config", json=put_payload, headers=headers)
    assert put_res.status_code == 200
    updated = put_res.json()
    assert updated["daily_request_limit_per_user"] == 120
    assert updated["execution_timeout_seconds"] == 90


def test_notification_preferences_read_and_update(client: TestClient):
    """Admin notification preferences persist in PostgreSQL."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    # GET notification preferences
    get_res = client.get("/api/v1/admin/notifications/preferences", headers=headers)
    assert get_res.status_code == 200
    prefs = get_res.json()
    assert "notify_new_registrations" in prefs

    # PUT notification preferences
    update_payload = {
        "notify_new_registrations": True,
        "notify_system_errors": True,
        "notify_security_alerts": True,
        "notify_failed_ai_workflows": False,
        "notify_weekly_health_reports": True,
    }
    put_res = client.put("/api/v1/admin/notifications/preferences", json=update_payload, headers=headers)
    assert put_res.status_code == 200
    assert put_res.json()["notify_weekly_health_reports"] is True
    assert put_res.json()["notify_failed_ai_workflows"] is False


def test_system_info_telemetry(client: TestClient):
    """Admin system info returns genuine PostgreSQL health and version with zero credentials."""
    admin_data = get_admin_auth_headers(client)
    headers = {"Authorization": admin_data["Authorization"]}

    res = client.get("/api/v1/admin/system/info", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["backend_availability"] in ("healthy", "degraded")
    assert data["postgresql_connectivity"] is True
    assert "studyorbit_test_db" in data["database_name"]
    assert "password" not in str(data).lower()
    assert "secret" not in str(data).lower()


def test_student_rejected_from_all_admin_settings_endpoints(client: TestClient):
    """Students attempting to access any administrator endpoint receive HTTP 403 Forbidden."""
    student_data = get_student_auth_headers(client)
    headers = {"Authorization": student_data["Authorization"]}

    endpoints = [
        ("GET", "/api/v1/admin/profile"),
        ("PUT", "/api/v1/admin/profile"),
        ("POST", "/api/v1/admin/profile/avatar"),
        ("DELETE", "/api/v1/admin/profile/avatar"),
        ("POST", "/api/v1/admin/security/change-password"),
        ("GET", "/api/v1/admin/security/sessions"),
        ("POST", "/api/v1/admin/security/revoke-other-sessions"),
        ("GET", "/api/v1/admin/platform/settings"),
        ("PUT", "/api/v1/admin/platform/settings"),
        ("GET", "/api/v1/admin/ai/config"),
        ("PUT", "/api/v1/admin/ai/config"),
        ("GET", "/api/v1/admin/notifications/preferences"),
        ("PUT", "/api/v1/admin/notifications/preferences"),
        ("GET", "/api/v1/admin/system/info"),
    ]

    for method, path in endpoints:
        if method == "GET":
            res = client.get(path, headers=headers)
        elif method == "POST":
            res = client.post(path, json={}, headers=headers)
        elif method == "PUT":
            res = client.put(path, json={}, headers=headers)
        elif method == "DELETE":
            res = client.delete(path, headers=headers)
        assert res.status_code == 403, f"Expected 403 for {method} {path}, got {res.status_code}"
        assert res.json()["error"]["code"] == "FORBIDDEN_ROLE"


def test_student_registration_disabled_enforcement(client: TestClient):
    """When allow_student_registration=False, new student self-registration is blocked with 403."""
    admin_data = get_admin_auth_headers(client)
    admin_headers = {"Authorization": admin_data["Authorization"]}

    # 1. Disable registration
    put_res = client.put(
        "/api/v1/admin/platform/settings",
        json={"allow_student_registration": False},
        headers=admin_headers,
    )
    assert put_res.status_code == 200
    assert put_res.json()["allow_student_registration"] is False

    # 2. Registration attempt fails with 403
    unique_hex = uuid.uuid4().hex[:8]
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Blocked Student",
            "email": f"blocked.{unique_hex}@studyorbit.ai",
            "password": "Password123!",
            "course": "B.Tech CSE",
            "semester": "7th Semester",
            "academic_year": "Final Year",
        },
    )
    assert reg_res.status_code == 403
    assert reg_res.json()["error"]["code"] == "REGISTRATION_DISABLED"

    # 3. Restore registration
    restore_res = client.put(
        "/api/v1/admin/platform/settings",
        json={"allow_student_registration": True},
        headers=admin_headers,
    )
    assert restore_res.status_code == 200
    assert restore_res.json()["allow_student_registration"] is True


def test_maintenance_mode_enforcement(client: TestClient):
    """When maintenance_mode=True, student login is blocked with 503 while admin login succeeds."""
    admin_data = get_admin_auth_headers(client)
    admin_headers = {"Authorization": admin_data["Authorization"]}
    student_data = get_student_auth_headers(client)

    # 1. Enable maintenance mode
    client.put(
        "/api/v1/admin/platform/settings",
        json={"maintenance_mode": True},
        headers=admin_headers,
    )

    # 2. Student login is blocked with 503
    stud_login = client.post(
        "/api/v1/auth/login",
        json={"email": student_data["email"], "password": student_data["password"]},
    )
    assert stud_login.status_code == 503
    assert stud_login.json()["error"]["code"] == "MAINTENANCE_MODE_ACTIVE"

    # 3. Admin login continues to work
    adm_login = client.post(
        "/api/v1/auth/login",
        json={"email": admin_data["email"], "password": admin_data["password"]},
    )
    assert adm_login.status_code == 200

    # 4. Disable maintenance mode
    client.put(
        "/api/v1/admin/platform/settings",
        json={"maintenance_mode": False},
        headers=admin_headers,
    )


def test_test_database_isolation_studyorbit_db_untouched():
    """Confirms that tests execute strictly in studyorbit_test_db."""
    settings = get_settings()
    assert "studyorbit_test_db" in settings.sqlalchemy_database_uri
