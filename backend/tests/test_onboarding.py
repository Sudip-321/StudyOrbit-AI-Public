"""
Student Onboarding Wizard Integration Tests for StudyOrbit AI.
Verifies academic profile constraints, subjects with target exam dates,
and multilingual preferences (English, Hindi, Nepali).
"""

import uuid
import pytest
from fastapi.testclient import TestClient


def test_student_onboarding_lifecycle_and_multilingual_preferences(client: TestClient) -> None:
    """Verifies complete multi-step onboarding submission with Nepali, Hindi, or English preference."""
    email = f"test.onboarding.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Onboarding Student", "password": "Password123!"},
    )
    tokens = reg_resp.json()
    auth_header = {"Authorization": f"Bearer {tokens['access_token']}"}

    # 1. Check initial onboarding status (should be false)
    status_resp = client.get("/api/v1/onboarding/status", headers=auth_header)
    assert status_resp.status_code == 200
    assert status_resp.json()["onboarding_completed"] is False

    # 2. Submit multi-step onboarding wizard data (with Nepali preference)
    onboarding_payload = {
        "course": "B.Tech Computer Science & Engineering",
        "university": "Tribhuvan University / IOE Pulchowk Campus",
        "semester": "7th Semester",
        "academic_year": "Final Year",
        "target_gpa": 3.90,
        "daily_available_hours": 5,
        "preferred_study_times": ["early_morning", "evening"],
        "weekly_availability": {
            "Mon": 5,
            "Tue": 5,
            "Wed": 4,
            "Thu": 5,
            "Fri": 4,
            "Sat": 6,
            "Sun": 5,
        },
        "topic_difficulty_preference": "rigorous",
        "learning_goals": [
            "Ace Final Year Engineering Exams",
            "Master Distributed Systems & Operating Systems",
            "Prepare for Software Architecture Roles",
        ],
        "preferred_language": "ne",  # Nepali language preference
        "subjects": [
            {
                "code": "CS-401",
                "name": "Distributed Systems",
                "credits": 4,
                "exam_date": "2026-12-20",
                "target_grade": "A+",
            },
            {
                "code": "CS-402",
                "name": "Artificial Intelligence & Expert Systems",
                "credits": 4,
                "exam_date": "2026-12-24",
                "target_grade": "A",
            },
        ],
    }

    submit_resp = client.post(
        "/api/v1/onboarding/submit",
        json=onboarding_payload,
        headers=auth_header,
    )
    assert submit_resp.status_code == 200
    data = submit_resp.json()
    assert data["onboarding_completed"] is True
    assert data["preferred_language"] == "ne"
    assert data["course"] == "B.Tech Computer Science & Engineering"
    assert len(data["subjects"]) == 2
    assert data["subjects"][0]["code"] == "CS-401"

    # 3. Subsequent status check confirms completed
    post_status = client.get("/api/v1/onboarding/status", headers=auth_header)
    assert post_status.status_code == 200
    assert post_status.json()["onboarding_completed"] is True
    assert post_status.json()["enrolled_subjects_count"] == 2


def test_onboarding_requires_at_least_one_subject(client: TestClient) -> None:
    """Verifies that submitting onboarding without any subjects is rejected with 422."""
    email = f"test.no_subjects.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "No Subjects Student", "password": "Password123!"},
    )
    tokens = reg_resp.json()
    auth_header = {"Authorization": f"Bearer {tokens['access_token']}"}

    empty_subjects_payload = {
        "course": "B.Tech Computer Science",
        "semester": "7th Semester",
        "academic_year": "Final Year",
        "target_gpa": 3.8,
        "daily_available_hours": 4,
        "topic_difficulty_preference": "balanced",
        "preferred_language": "hi",  # Hindi preference
        "subjects": [],  # Empty!
    }

    resp = client.post(
        "/api/v1/onboarding/submit",
        json=empty_subjects_payload,
        headers=auth_header,
    )
    assert resp.status_code == 422
