"""
Student Profile & Ownership Verification Tests for StudyOrbit AI.
Verifies authenticated profile access, avatar management, and privacy boundaries.
"""

import uuid
import pytest
from fastapi.testclient import TestClient


def test_unauthenticated_profile_access_rejected(client: TestClient) -> None:
    """Verifies that accessing profile without Bearer token returns 401 Unauthorized."""
    response = client.get("/api/v1/profile/")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


def test_authenticated_profile_retrieval_and_update(client: TestClient) -> None:
    """Verifies that a student can read and update their academic profile."""
    email = f"test.profile.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Profile Student", "password": "Password123!"},
    )
    tokens = reg_resp.json()
    auth_header = {"Authorization": f"Bearer {tokens['access_token']}"}

    # 1. Read profile
    get_resp = client.get("/api/v1/profile/", headers=auth_header)
    assert get_resp.status_code == 200
    assert get_resp.json()["user_id"] == tokens["user"]["id"]

    # 2. Update profile
    update_payload = {
        "university": "Apex College / Pokhara University",
        "target_gpa": 3.95,
        "daily_available_hours": 6,
        "preferred_language": "hi",
    }
    put_resp = client.put("/api/v1/profile/", json=update_payload, headers=auth_header)
    assert put_resp.status_code == 200
    data = put_resp.json()
    assert data["university"] == "Apex College / Pokhara University"
    assert data["target_gpa"] == 3.95
    assert data["daily_available_hours"] == 6
    assert data["preferred_language"] == "hi"


def test_avatar_upload_and_removal(client: TestClient) -> None:
    """Verifies avatar URL upload and subsequent deletion."""
    email = f"test.avatar.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Avatar Student", "password": "Password123!"},
    )
    tokens = reg_resp.json()
    auth_header = {"Authorization": f"Bearer {tokens['access_token']}"}

    # 1. Upload avatar
    mock_avatar = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    upload_resp = client.post(
        "/api/v1/profile/avatar",
        json={"avatar_url": mock_avatar},
        headers=auth_header,
    )
    assert upload_resp.status_code == 200
    assert upload_resp.json()["avatar_url"] == mock_avatar

    # 2. Remove avatar
    remove_resp = client.delete("/api/v1/profile/avatar", headers=auth_header)
    assert remove_resp.status_code == 200
    assert remove_resp.json()["avatar_url"] == ""
