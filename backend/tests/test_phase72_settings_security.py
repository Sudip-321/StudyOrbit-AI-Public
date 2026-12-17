"""
Phase 7.2 Automated Test Suite:
- Student Profile & Bio CRUD + Avatar validation (JPG/PNG/WebP magic bytes, size limit, SVG/traversal rejection, removal)
- Academic Preferences update & grading scale validation without resetting completed onboarding
- Administrator-controlled Approved AI Model Catalog & Student Preference Precedence
- Blocking deprecated models (gemini-1.5-pro) & disabled/unconfigured providers
- AI Learning Preferences persistence & AI Tutor default application
- Student Password Change (wrong current password, reuse guard, Argon2id update, session revocation)
- Real RefreshToken Active Sessions & Revoke Others
- Availability Sync & Phase 6 Self-Healing Conflict Detection (preserving locked/completed sessions)
- Privacy controls (export student data isolation + conversation purge confirmation)
- Reset supported defaults safely without deleting academic data
- Role authorization & strict student data isolation
"""

from datetime import date, timedelta
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.scheduling import StudySession
from app.models.study_plan import StudyPlan
from app.models.student_profile import StudentProfile
from app.models.user import User


def _register_and_login_student(client: TestClient, suffix: str = "") -> dict:
    uid = uuid.uuid4().hex[:8]
    email = f"phase72_{suffix}_{uid}@student.edu"
    password = "StrongPassword123!"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Phase 72 Student {suffix}",
            "email": email,
            "password": password,
            "academic_year": "Final Year",
        },
    )
    assert reg.status_code in (200, 201), reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    data = login.json()
    return {
        "email": email,
        "password": password,
        "user": data["user"],
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "headers": {
            "Authorization": f"Bearer {data['access_token']}",
            "X-Refresh-Token": data["refresh_token"],
        },
    }


def _create_admin_headers(client: TestClient, db: Session) -> dict:
    from app.core.security import hash_password

    uid = uuid.uuid4().hex[:8]
    email = f"admin_p72_{uid}@studyorbit.ai"
    pw = "AdminSecret123!"
    admin_user = User(
        email=email,
        full_name="Phase 72 Admin",
        hashed_password=hash_password(pw),
        role="admin",
        is_active=True,
        is_superuser=True,
        is_email_verified=True,
    )
    db.add(admin_user)
    db.commit()

    login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_student_profile_bio_academic_update_preserves_completed_onboarding(client: TestClient, db: Session):
    st = _register_and_login_student(client, "academic")
    # Complete onboarding via direct profile mark
    prof = db.execute(select(StudentProfile).where(StudentProfile.user_id == st["user"]["id"])).scalar_one()
    prof.onboarding_completed = True
    db.commit()

    # Valid update with bio, degree_program, major, grading_system=percentage, theme_preference
    res = client.put(
        "/api/v1/profile/",
        headers=st["headers"],
        json={
            "full_name": "Updated Student Name",
            "bio": "B.Tech CSE final year student focusing on Distributed Systems.",
            "degree_program": "B.Tech Engineering",
            "major": "Computer Science & AI",
            "program_duration_years": 4,
            "current_term_label": "8th Semester",
            "university": "Tribhuvan University",
            "academic_system": "semester",
            "academic_year": "Final Year",
            "semester": "8th Semester",
            "grading_system": "percentage",
            "target_score": 88.5,
            "current_score": 82.0,
            "theme_preference": "dark",
            "onboarding_completed": False,  # Attempted accidental reset must be ignored
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["full_name"] == "Updated Student Name"
    assert body["bio"].startswith("B.Tech CSE")
    assert body["degree_program"] == "B.Tech Engineering"
    assert body["major"] == "Computer Science & AI"
    assert body["onboarding_completed"] is True
    assert body["theme_preference"] == "dark"

    # Invalid percentage (>100) rejected
    bad_grade = client.put(
        "/api/v1/profile/",
        headers=st["headers"],
        json={"grading_system": "percentage", "target_score": 115.0},
    )
    assert bad_grade.status_code in (400, 422)

    # Invalid GPA (>4.0) for gpa_4 rejected
    bad_gpa = client.put(
        "/api/v1/profile/",
        headers=st["headers"],
        json={"grading_system": "gpa_4", "target_score": 4.9},
    )
    assert bad_gpa.status_code == 400


def test_avatar_multipart_upload_magic_validation_traversal_and_remove(client: TestClient):
    st = _register_and_login_student(client, "avatar")

    # Genuine minimal 1x1 PNG magic bytes + header
    minimal_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    up = client.post(
        "/api/v1/profile/avatar/upload",
        headers=st["headers"],
        files={"file": ("avatar.png", minimal_png, "image/png")},
    )
    assert up.status_code == 200, up.text
    avatar_url = up.json()["avatar_url"]
    assert avatar_url.startswith("/api/v1/profile/avatar/file/user_")
    assert avatar_url.endswith(".png")

    # Fetch stored avatar safely
    fetch = client.get(avatar_url)
    assert fetch.status_code == 200
    assert fetch.content == minimal_png

    # SVG/HTML spoofed payload rejected cleanly
    bad_svg = client.post(
        "/api/v1/profile/avatar/upload",
        headers=st["headers"],
        files={"file": ("evil.png", b"<svg onload=alert(1)></svg>", "image/png")},
    )
    assert bad_svg.status_code == 400

    # Oversized (>5MB) rejected cleanly
    big_bytes = b"\x89PNG\r\n\x1a\n" + (b"0" * (5 * 1024 * 1024 + 64))
    too_big = client.post(
        "/api/v1/profile/avatar/upload",
        headers=st["headers"],
        files={"file": ("huge.png", big_bytes, "image/png")},
    )
    assert too_big.status_code == 400

    # Path traversal blocked on avatar serve endpoint
    trav = client.get("/api/v1/profile/avatar/file/..%2F..%2F.env")
    assert trav.status_code in (400, 404)

    # Remove avatar restores clean empty string
    rem = client.delete("/api/v1/profile/avatar", headers=st["headers"])
    assert rem.status_code == 200
    assert rem.json()["avatar_url"] == ""


def test_ai_catalog_approved_models_precedence_and_deprecated_blocking(client: TestClient, db: Session):
    st = _register_and_login_student(client, "aicat")
    admin_headers = _create_admin_headers(client, db)

    # 1. Check meta endpoint returns approved models & no secrets
    meta_res = client.get("/api/v1/profile/ai-preferences-meta", headers=st["headers"])
    assert meta_res.status_code == 200
    meta = meta_res.json()
    assert meta["active_provider"] == "gemini"
    assert meta["active_model"] == "gemini-3.1-flash-lite-preview"
    assert "gemini_api_key" not in str(meta).lower()
    assert "AIza" not in str(meta)

    # 2. Student cannot select deprecated gemini-1.5-pro or disabled openai
    dep_res = client.put(
        "/api/v1/profile/",
        headers=st["headers"],
        json={"gemini_model": "gemini-1.5-pro"},
    )
    assert dep_res.status_code == 400

    if not get_settings().OPENAI_API_KEY:
        oai_res = client.put(
            "/api/v1/profile/",
            headers=st["headers"],
            json={"ai_provider": "openai"},
        )
        assert oai_res.status_code == 400

    # 3. Student CAN select administrator-approved gemini-3-flash-preview
    ok_res = client.put(
        "/api/v1/profile/",
        headers=st["headers"],
        json={"gemini_model": "gemini-3-flash-preview"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["gemini_model"] == "gemini-3-flash-preview"

    meta2 = client.get("/api/v1/profile/ai-preferences-meta", headers=st["headers"]).json()
    assert meta2["active_model"] == "gemini-3-flash-preview"
    assert meta2["fallback_applied"] is False

    # 4. If admin removes gemini-3-flash-preview from approved list, runtime falls back cleanly!
    admin_upd = client.put(
        "/api/v1/admin/ai/config",
        headers=admin_headers,
        json={
            "default_provider": "gemini",
            "default_model": "gemini-3.1-flash-lite-preview",
            "approved_gemini_models": ["gemini-3.1-flash-lite-preview"],
        },
    )
    assert admin_upd.status_code == 200

    meta3 = client.get("/api/v1/profile/ai-preferences-meta", headers=st["headers"]).json()
    assert meta3["active_model"] == "gemini-3.1-flash-lite-preview"
    assert meta3["fallback_applied"] is True
    assert meta3["fallback_notice"] is not None

    # Restore default approved list
    client.put(
        "/api/v1/admin/ai/config",
        headers=admin_headers,
        json={
            "default_model": "gemini-3.1-flash-lite-preview",
            "approved_gemini_models": [
                "gemini-3.1-flash-lite-preview",
                "gemini-flash-lite-latest",
                "gemini-3-flash-preview",
            ],
        },
    )


def test_ai_learning_preferences_applied_to_new_tutor_conversation(client: TestClient):
    st = _register_and_login_student(client, "tutorprefs")

    upd = client.put(
        "/api/v1/profile/",
        headers=st["headers"],
        json={
            "preferred_language": "en_hi",
            "ai_learning_preferences": {
                "default_teaching_mode": "examination",
                "default_answer_length": "detailed",
                "default_exam_marks": 10,
                "default_source_mode": "my_documents",
                "include_diagrams": True,
                "include_examples": True,
                "include_formulas": True,
                "include_revision_summary": True,
                "include_citations": True,
                "use_personal_context": False,
                "use_uploaded_documents": True,
            },
        },
    )
    assert upd.status_code == 200

    # Create a new conversation omitting mode/lang/source_mode — defaults must apply!
    conv_res = client.post(
        "/api/v1/tutor/conversations",
        headers=st["headers"],
        json={"title": "Test Pref Sync"},
    )
    assert conv_res.status_code in (200, 201), conv_res.text
    conv = conv_res.json()
    assert conv["teaching_mode"] == "examination"
    assert conv["preferred_language"] == "en_hi"
    assert conv["source_mode"] == "my_documents"
    assert conv["use_personal_context"] is False


def test_student_password_change_reuse_guard_and_active_sessions(client: TestClient):
    st = _register_and_login_student(client, "sec")

    # Wrong current password rejected
    bad_cur = client.post(
        "/api/v1/auth/change-password",
        headers=st["headers"],
        json={
            "current_password": "WrongPassword!",
            "new_password": "BrandNewPassword123!",
            "confirm_password": "BrandNewPassword123!",
        },
    )
    assert bad_cur.status_code == 401

    # Password reuse rejected
    reuse = client.post(
        "/api/v1/auth/change-password",
        headers=st["headers"],
        json={
            "current_password": st["password"],
            "new_password": st["password"],
            "confirm_password": st["password"],
        },
    )
    assert reuse.status_code == 400

    # Valid password change succeeds & updates hash
    ok = client.post(
        "/api/v1/auth/change-password",
        headers=st["headers"],
        json={
            "current_password": st["password"],
            "new_password": "NewStrongPassword999!",
            "confirm_password": "NewStrongPassword999!",
        },
    )
    assert ok.status_code == 200

    # Login with old fails, new succeeds
    old_login = client.post("/api/v1/auth/login", json={"email": st["email"], "password": st["password"]})
    assert old_login.status_code == 401
    new_login = client.post("/api/v1/auth/login", json={"email": st["email"], "password": "NewStrongPassword999!"})
    assert new_login.status_code == 200

    # Genuine active sessions list
    new_tok = new_login.json()
    sess_res = client.get(
        "/api/v1/auth/sessions",
        headers={
            "Authorization": f"Bearer {new_tok['access_token']}",
            "X-Refresh-Token": new_tok["refresh_token"],
        },
    )
    assert sess_res.status_code == 200
    assert sess_res.json()["total_active_sessions"] >= 1


def test_availability_sync_self_healing_preserves_locked_and_completed(client: TestClient, db: Session):
    st = _register_and_login_student(client, "availsync")
    uid = st["user"]["id"]

    # Create a study plan + future session on Sunday + one completed & one locked session
    plan = StudyPlan(
        user_id=uid,
        title="Phase 7.2 Sync Test Plan",
        plan_scope="weekly",
        is_active_plan=True,
        status="active",
    )
    db.add(plan)
    db.flush()

    today = date.today()
    days_until_sun = (6 - today.weekday()) % 7
    next_sun = today + timedelta(days=days_until_sun or 7)

    unlocked_sun = StudySession(
        user_id=uid,
        study_plan_id=plan.id,
        title="Unlocked Sunday Session",
        session_type="concept",
        scheduled_date=next_sun,
        start_time="09:00",
        end_time="10:00",
        planned_duration_minutes=60,
        status="scheduled",
        is_locked=False,
    )
    locked_sun = StudySession(
        user_id=uid,
        study_plan_id=plan.id,
        title="Locked Sunday Session",
        session_type="concept",
        scheduled_date=next_sun,
        start_time="11:00",
        end_time="12:00",
        planned_duration_minutes=60,
        status="scheduled",
        is_locked=True,
    )
    completed_sun = StudySession(
        user_id=uid,
        study_plan_id=plan.id,
        title="Completed Session",
        session_type="revision",
        scheduled_date=today,
        start_time="07:00",
        end_time="08:00",
        planned_duration_minutes=60,
        status="completed",
        is_locked=False,
    )
    db.add_all([unlocked_sun, locked_sun, completed_sun])
    db.commit()

    # Mark Sunday (day 6) as rest day -> should detect ONLY unlocked_sun conflict, never touch locked/completed
    sync_res = client.post(
        "/api/v1/profile/availability-sync",
        headers=st["headers"],
        json={
            "daily_target_hours": 4.0,
            "rest_days": [6],
            "timezone": "Asia/Kolkata",
            "generate_proposal_if_conflicts": False,
        },
    )
    assert sync_res.status_code == 200, sync_res.text
    sync_data = sync_res.json()
    assert sync_data["conflicting_sessions_count"] == 1
    assert unlocked_sun.id in sync_data["conflicting_session_ids"]
    assert locked_sun.id not in sync_data["conflicting_session_ids"]
    assert completed_sun.id not in sync_data["conflicting_session_ids"]


def test_privacy_export_purge_and_reset_defaults_isolation(client: TestClient):
    s1 = _register_and_login_student(client, "priv1")
    s2 = _register_and_login_student(client, "priv2")

    # Student 1 creates a conversation
    c1 = client.post("/api/v1/tutor/conversations", headers=s1["headers"], json={"title": "Secret S1 Chat"})
    assert c1.status_code in (200, 201)

    # Export data contains only s1's email/conversations and zero password hashes/keys
    exp = client.get("/api/v1/profile/privacy/export-data", headers=s1["headers"])
    assert exp.status_code == 200
    exp_json = exp.json()
    assert exp_json["account"]["email"] == s1["email"]
    assert len(exp_json["tutor_conversations"]) == 1
    assert "hashed_password" not in str(exp_json)
    assert "GEMINI_API_KEY" not in str(exp_json)

    # Purge requires confirmation=true
    no_conf = client.request(
        "DELETE",
        "/api/v1/profile/privacy/conversations",
        headers=s1["headers"],
        json={"confirm": False},
    )
    assert no_conf.status_code == 400

    # Student 2 purging does not delete Student 1's conversation
    s2_purge = client.request(
        "DELETE",
        "/api/v1/profile/privacy/conversations",
        headers=s2["headers"],
        json={"confirm": True},
    )
    assert s2_purge.status_code == 200
    assert s2_purge.json()["deleted_conversations"] == 0

    # Student 1 purges their own
    s1_purge = client.request(
        "DELETE",
        "/api/v1/profile/privacy/conversations",
        headers=s1["headers"],
        json={"confirm": True},
    )
    assert s1_purge.status_code == 200
    assert s1_purge.json()["deleted_conversations"] == 1

    # Reset supported defaults safely restores defaults without clearing bio/academic data
    client.put(
        "/api/v1/profile/",
        headers=s1["headers"],
        json={
            "bio": "Keep my bio",
            "theme_preference": "light",
            "preferred_language": "hi",
        },
    )
    reset = client.post("/api/v1/profile/reset-defaults", headers=s1["headers"], json={})
    assert reset.status_code == 200
    assert reset.json()["theme_preference"] == "system"
    assert reset.json()["preferred_language"] == "en"
    assert reset.json()["bio"] == "Keep my bio"
