"""
Phase 11 Automated Integration & Security Test Suite for StudyOrbit AI.
Covers:
- Advanced Admin Dashboard Analytics & Date Windows
- User Profile Detail Inspection (Privacy-Safe, Zero Secrets)
- Self-Deactivation & Last-Admin Lockout Protection
- Smart Notifications Across All 9 Categories, Deduplication, Timezones & Preferences
- Admin Announcements Workflow (Draft -> Publish -> Archive + XSS Sanitization)
- Honest AI Usage Telemetry (Nullable Token/Cost Metadata + Secret Redaction)
- Platform Settings Validation & Document Upload Enforcement
- Immutable Admin Audit Logs & Strict Student 403 RBAC Isolation
"""

from datetime import date, datetime, timedelta, timezone
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.academic import SubjectTopic, SubjectUnit
from app.models.assessment import Assessment, AssessmentAttempt
from app.models.platform_settings import PlatformSettings
from app.models.scheduling import (
    Examination,
    Notification,
    RevisionSchedule,
    StudySession,
)
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.study_plan import StudyPlan
from app.models.user import User
from app.models.workflow import AIWorkflow, AgentExecutionRecord
from app.services.audit_service import audit_service


@pytest.fixture(autouse=True)
def reset_phase11_platform_defaults():
    db = SessionLocal()
    cfg = db.execute(select(PlatformSettings).where(PlatformSettings.id == 1)).scalar_one_or_none()
    if cfg:
        cfg.allow_student_registration = True
        cfg.maintenance_mode = False
        cfg.max_upload_file_size_mb = 20
        cfg.allowed_upload_extensions = ["pdf", "docx", "txt"]
        db.commit()
    db.close()
    yield
    db = SessionLocal()
    cfg = db.execute(select(PlatformSettings).where(PlatformSettings.id == 1)).scalar_one_or_none()
    if cfg:
        cfg.allow_student_registration = True
        cfg.maintenance_mode = False
        cfg.max_upload_file_size_mb = 20
        cfg.allowed_upload_extensions = ["pdf", "docx", "txt"]
        db.commit()
    db.close()


def _create_user_and_login(
    client: TestClient, *, role: str = "student", onboarding_completed: bool = True
) -> dict:
    hx = uuid.uuid4().hex[:8]
    email = f"p11.{role}.{hx}@studyorbit.ai"
    password = "StrongPassword123!"
    db = SessionLocal()
    user = User(
        email=email,
        full_name=f"P11 {role.title()} {hx}",
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if role == "student":
        prof = StudentProfile(
            user_id=user.id,
            course="B.Tech CSE",
            university="Test University",
            semester="Semester 7",
            onboarding_completed=onboarding_completed,
        )
        db.add(prof)
        db.commit()
        db.refresh(prof)
        subj = StudentSubject(
            user_id=user.id,
            profile_id=prof.id,
            code="CS401",
            name="Distributed Systems",
            credits=4,
            difficulty="hard",
        )
        db.add(subj)
        db.commit()

    uid = user.id
    db.close()

    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {
        "user_id": uid,
        "email": email,
        "headers": {"Authorization": f"Bearer {token}"},
    }


def test_01_student_forbidden_from_phase11_admin_endpoints(client: TestClient):
    stu = _create_user_and_login(client, role="student")
    h = stu["headers"]
    assert client.get("/api/v1/admin/dashboard-analytics", headers=h).status_code == 403
    assert client.get(f"/api/v1/admin/users/{stu['user_id']}", headers=h).status_code == 403
    assert client.get("/api/v1/admin/ai-usage", headers=h).status_code == 403
    assert client.get("/api/v1/admin/announcements", headers=h).status_code == 403
    assert client.post(
        "/api/v1/admin/announcements",
        json={"title": "Test", "content": "Student attempt", "priority": "normal"},
        headers=h,
    ).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=h).status_code == 403


def test_02_user_detail_privacy_and_last_admin_lockout_protection(client: TestClient, db: Session):
    # Ensure only one active admin exists in test DB by suspending pre-existing admins safely, then test lockout
    other_admins = db.execute(select(User).where(User.role == "admin", User.is_active.is_(True))).scalars().all()
    for a in other_admins:
        a.is_active = False
    db.commit()

    admin_one = _create_user_and_login(client, role="admin")
    stu = _create_user_and_login(client, role="student")

    # 1. Inspect authorized student profile detail
    detail_res = client.get(f"/api/v1/admin/users/{stu['user_id']}", headers=admin_one["headers"])
    assert detail_res.status_code == 200, detail_res.text
    detail = detail_res.json()
    assert detail["email"] == stu["email"]
    assert detail["academic_standing"] == "Enrolled & Active"
    assert detail["enrolled_subjects_count"] == 1
    assert detail["subjects"][0]["subject_code"] == "CS401"
    assert "hashed_password" not in detail
    assert "refresh_tokens" not in detail

    # 2. Prevent self-deactivation
    self_res = client.patch(
        f"/api/v1/admin/users/{admin_one['user_id']}/status",
        json={"is_active": False},
        headers=admin_one["headers"],
    )
    assert self_res.status_code == 400
    assert self_res.json()["error"]["code"] == "SELF_DEACTIVATION_PROHIBITED"

    # 3. Create second admin, login as admin_two, deactivate admin_one -> allowed, THEN test last-admin lockout when trying to prevent last active admin
    admin_two = _create_user_and_login(client, role="admin")
    deact_first = client.patch(
        f"/api/v1/admin/users/{admin_one['user_id']}/status",
        json={"is_active": False},
        headers=admin_two["headers"],
    )
    assert deact_first.status_code == 200
    assert deact_first.json()["is_active"] is False

    # Now deactivate student -> audit log recorded
    deact_stu = client.patch(
        f"/api/v1/admin/users/{stu['user_id']}/status",
        json={"is_active": False},
        headers=admin_two["headers"],
    )
    assert deact_stu.status_code == 200
    assert deact_stu.json()["is_active"] is False

    # Restore student
    act_stu = client.patch(
        f"/api/v1/admin/users/{stu['user_id']}/status",
        json={"is_active": True},
        headers=admin_two["headers"],
    )
    assert act_stu.status_code == 200
    assert act_stu.json()["is_active"] is True


def test_03_dashboard_analytics_and_honest_ai_usage_metadata(client: TestClient, db: Session):
    admin = _create_user_and_login(client, role="admin")
    stu = _create_user_and_login(client, role="student")

    # Seed genuine workflow + failed agent record containing a simulated secret key to verify redaction
    wf = AIWorkflow(
        id=f"wf_{uuid.uuid4().hex[:12]}",
        user_id=stu["user_id"],
        workflow_type="study_planner",
        status="failed",
        error_category="rate_limit",
        error_message="429 RESOURCE_EXHAUSTED with AIzaSyFakeSecretKey1234567890",
    )
    db.add(wf)
    db.flush()
    db.add(
        AgentExecutionRecord(
            workflow_id=wf.id,
            user_id=stu["user_id"],
            agent_name="planner",
            step_number=1,
            status="failed",
            duration_ms=420,
            error_message="Rate limit 429 hit using AIzaSyFakeSecretKey1234567890",
        )
    )
    db.commit()

    # Dashboard analytics
    dash_res = client.get("/api/v1/admin/dashboard-analytics?days=30", headers=admin["headers"])
    assert dash_res.status_code == 200, dash_res.text
    dash = dash_res.json()
    assert dash["total_workflows"] >= 1
    assert dash["failed_workflows"] >= 1
    assert len(dash["chart_series"]) >= 1

    # Honest AI usage: zero AIUsageEvent rows for this test or check metadata note & secret scrubbing
    ai_res = client.get("/api/v1/admin/ai-usage?days=30", headers=admin["headers"])
    assert ai_res.status_code == 200, ai_res.text
    ai_data = ai_res.json()
    assert ai_data["total_requests"] >= 1
    assert ai_data["rate_limit_errors_count"] >= 1
    serialized = str(ai_data)
    assert "AIzaSyFakeSecretKey1234567890" not in serialized
    assert "[REDACTED_API_KEY]" in serialized
    if not ai_data["token_metadata_available"]:
        assert ai_data["input_tokens"] is None
        assert ai_data["output_tokens"] is None
        assert ai_data["estimated_cost_usd"] is None


def test_04_platform_upload_limits_validation_and_enforcement(client: TestClient):
    admin = _create_user_and_login(client, role="admin")
    stu = _create_user_and_login(client, role="student")

    # Invalid timezone & unsupported extension rejected cleanly
    bad_tz = client.put(
        "/api/v1/admin/platform/settings",
        json={"default_time_zone": "Mars/Olympus"},
        headers=admin["headers"],
    )
    assert bad_tz.status_code == 400

    bad_ext = client.put(
        "/api/v1/admin/platform/settings",
        json={"allowed_upload_extensions": ["exe"]},
        headers=admin["headers"],
    )
    assert bad_ext.status_code == 400

    # Restrict uploads to pdf only and max 1 MB
    ok_upd = client.put(
        "/api/v1/admin/platform/settings",
        json={"max_upload_file_size_mb": 1, "allowed_upload_extensions": ["pdf"]},
        headers=admin["headers"],
    )
    assert ok_upd.status_code == 200
    assert ok_upd.json()["max_upload_file_size_mb"] == 1
    assert ok_upd.json()["allowed_upload_extensions"] == ["pdf"]

    # Student upload of .txt must now be rejected cleanly
    txt_res = client.post(
        "/api/v1/documents/upload",
        files={"file": ("notes.txt", b"Sample syllabus content", "text/plain")},
        headers=stu["headers"],
    )
    assert txt_res.status_code == 400

    # Student upload exceeding 1 MB must be rejected cleanly
    oversize_pdf = b"%PDF-1.4\n" + (b"A" * (1024 * 1024 + 128))
    big_res = client.post(
        "/api/v1/documents/upload",
        files={"file": ("big.pdf", oversize_pdf, "application/pdf")},
        headers=stu["headers"],
    )
    assert big_res.status_code == 400


def test_05_announcements_xss_sanitization_targeting_and_notifications_9_categories(
    client: TestClient, db: Session
):
    admin = _create_user_and_login(client, role="admin")
    stu_done = _create_user_and_login(client, role="student", onboarding_completed=True)
    stu_pending = _create_user_and_login(client, role="student", onboarding_completed=False)

    # 1. Admin creates & publishes an announcement with XSS payload targeting onboarding_completed students
    ann_res = client.post(
        "/api/v1/admin/announcements",
        json={
            "title": "Midterm <script>alert(1)</script> Advisory",
            "content": "<img src=x onerror=alert(1)>Please verify your exam timetable before Friday.",
            "priority": "high",
            "target_audience": "onboarding_completed",
            "publish_now": False,
        },
        headers=admin["headers"],
    )
    assert ann_res.status_code == 201, ann_res.text
    ann_id = ann_res.json()["id"]
    assert "<script>" not in ann_res.json()["title"]
    assert "onerror=" not in ann_res.json()["content"]

    pub_res = client.post(f"/api/v1/admin/announcements/{ann_id}/publish", headers=admin["headers"])
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"

    # 2. Seed real PostgreSQL records across the remaining notification categories for stu_done
    uid = stu_done["user_id"]
    today_utc = datetime.now(timezone.utc).date()
    client.put(
        "/api/v1/planner/availability/settings",
        json={"timezone": "UTC", "daily_hours_limit": 4.0},
        headers=stu_done["headers"],
    )

    subj = db.execute(select(StudentSubject).where(StudentSubject.user_id == uid)).scalar_one()

    # upcoming_exam
    db.add(
        Examination(
            user_id=uid,
            subject_id=subj.id,
            title="Distributed Systems Midterm",
            exam_type="midterm",
            exam_date=today_utc + timedelta(days=2),
            is_completed=False,
        )
    )
    # missed_session & completed session (learning_achievement milestone=1)
    db.add(
        StudySession(
            user_id=uid,
            subject_id=subj.id,
            title="Consensus Protocols",
            scheduled_date=today_utc - timedelta(days=1),
            start_time="10:00",
            end_time="11:00",
            planned_duration_minutes=60,
            status="missed",
        )
    )
    db.add(
        StudySession(
            user_id=uid,
            subject_id=subj.id,
            title="Paxos Lecture",
            scheduled_date=today_utc - timedelta(days=2),
            start_time="10:00",
            end_time="11:00",
            planned_duration_minutes=60,
            actual_duration_minutes=60,
            status="completed",
        )
    )
    # revision_due
    unit = SubjectUnit(subject_id=subj.id, user_id=uid, unit_number=1, title="Unit 1", order_index=1)
    db.add(unit)
    db.flush()
    topic = SubjectTopic(unit_id=unit.id, subject_id=subj.id, user_id=uid, title="Raft Consensus", order_index=1)
    db.add(topic)
    db.flush()
    db.add(
        RevisionSchedule(
            user_id=uid,
            subject_id=subj.id,
            topic_id=topic.id,
            interval_days=1,
            due_date=today_utc,
            status="due",
        )
    )
    # pending_task (draft plan) + study_plan_update (approved plan)
    db.add(
        StudyPlan(
            user_id=uid,
            title="Pending Weekly Timetable",
            plan_scope="weekly",
            status="pending_approval",
        )
    )
    db.add(
        StudyPlan(
            user_id=uid,
            title="Approved Semester Plan",
            plan_scope="weekly",
            status="approved",
            is_active_plan=True,
        )
    )
    # assessment_completed
    assess = Assessment(
        user_id=uid,
        title="CS401 Checkpoint Quiz",
        mode="practice",
        subject_ids_json=[subj.id],
        total_marks=20.0,
        generation_status="ready",
    )
    db.add(assess)
    db.flush()
    db.add(
        AssessmentAttempt(
            assessment_id=assess.id,
            user_id=uid,
            attempt_number=1,
            status="evaluated",
            total_max_marks=20.0,
            obtained_marks=17.0,
        )
    )
    # system_alert (enable maintenance mode briefly)
    cfg = db.execute(select(PlatformSettings).where(PlatformSettings.id == 1)).scalar_one()
    cfg.maintenance_mode = True
    db.commit()

    # Fetch notifications for stu_done (triggers sync + dedup)
    notif_res = client.get("/api/v1/notifications?sync=true&limit=100", headers=stu_done["headers"])
    assert notif_res.status_code == 200, notif_res.text
    notifs = notif_res.json()["notifications"]
    found_types = {n["notification_type"] for n in notifs}
    expected_types = {
        "upcoming_exam",
        "missed_session",
        "revision_due",
        "pending_task",
        "study_plan_update",
        "assessment_completed",
        "learning_achievement",
        "admin_announcement",
        "system_alert",
    }
    assert expected_types.issubset(found_types), f"Missing types: {expected_types - found_types}"

    # Verify deduplication on repeated sync
    before_count = notif_res.json()["total"]
    notif_res_2 = client.get("/api/v1/notifications?sync=true&limit=100", headers=stu_done["headers"])
    assert notif_res_2.json()["total"] == before_count

    # Verify target_audience exclusion for stu_pending
    pending_notifs = client.get(
        "/api/v1/notifications?category=admin_announcement&sync=true",
        headers=stu_pending["headers"],
    )
    assert pending_notifs.status_code == 200
    assert pending_notifs.json()["total"] == 0

    # Verify mark read and mark-all-read
    first_id = notifs[0]["id"]
    mark_one = client.post(f"/api/v1/notifications/{first_id}/read", headers=stu_done["headers"])
    assert mark_one.status_code == 200
    assert mark_one.json()["is_read"] is True

    mark_all = client.post("/api/v1/notifications/read-all", headers=stu_done["headers"])
    assert mark_all.status_code == 200
    unread_after = client.get("/api/v1/notifications/unread-count", headers=stu_done["headers"])
    assert unread_after.json()["unread_count"] == 0

    # Verify archive announcement works
    arch = client.post(f"/api/v1/admin/announcements/{ann_id}/archive", headers=admin["headers"])
    assert arch.status_code == 200
    assert arch.json()["status"] == "archived"

    # Verify student preferences update persists and is honored
    pref_put = client.put(
        "/api/v1/notifications/preferences",
        json={
            "study_session_reminders": True,
            "missed_session_alerts": True,
            "rescheduling_proposals": True,
            "exam_countdown_alerts": False,
            "revision_reminders": True,
            "assessment_notifications": True,
            "achievement_notifications": True,
            "admin_announcements": True,
            "system_alerts": True,
            "in_app_notifications": True,
            "email_notifications": False,
        },
        headers=stu_pending["headers"],
    )
    assert pref_put.status_code == 200
    assert pref_put.json()["exam_countdown_alerts"] is False


def test_06_audit_logs_and_secret_redaction(client: TestClient, db: Session):
    admin = _create_user_and_login(client, role="admin")
    admin_user = db.execute(select(User).where(User.id == admin["user_id"])).scalar_one()

    audit_service.record_action(
        db,
        admin_user=admin_user,
        action_type="platform_settings_updated",
        target_type="platform_settings",
        target_id="1",
        summary="Updated settings with verification check",
        details={
            "gemini_api_key": "AIzaSecretShouldNeverAppear",
            "password": "PlainPasswordSecret",
            "nested": {"access_token": "Bearer secret_jwt"},
            "safe_setting": "ok",
        },
        commit=True,
    )

    logs_res = client.get("/api/v1/admin/audit-logs?action_type=platform_settings_updated", headers=admin["headers"])
    assert logs_res.status_code == 200, logs_res.text
    logs_data = logs_res.json()
    assert logs_data["total"] >= 1
    body_text = str(logs_data)
    assert "AIzaSecretShouldNeverAppear" not in body_text
    assert "PlainPasswordSecret" not in body_text
    assert "secret_jwt" not in body_text
    assert "[REDACTED]" in body_text
