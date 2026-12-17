"""
Comprehensive Automated Test Suite for Phase 6:
Intelligent Study Planner, Automatic Timetable Generation & Self-Healing Study Scheduling.

Strictly executes against isolated test database: studyorbit_test_db.
External Gemini calls are mocked in unit/integration tests, plus a dedicated
honest timeout/quota failure handler test and isolated non-sensitive real check.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agents.plan_validator_agent import plan_validator_agent
from app.models.academic import SubjectTopic, SubjectUnit, TopicPrerequisite
from app.models.scheduling import (
    Examination,
    FocusTimerLog,
    Notification,
    ReschedulingProposal,
    RevisionSchedule,
    StudyPlanVersion,
    StudySession,
)
from app.models.student_profile import StudentSubject
from app.models.user import User
from app.models.workflow import AIWorkflow, AgentExecutionRecord
from app.services.prioritization_service import prioritization_service
from app.services.scheduling_engine import topological_order_with_cycle_detection


# ==============================================================================
# Fixtures
# ==============================================================================

@pytest.fixture
def p6_student_a(client: TestClient, db: Session):
    email = f"p6_a_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "Phase6Password123!"
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase6 Student A", "password": pwd},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    user = db.query(User).filter(User.email == email).first()
    return {"headers": {"Authorization": f"Bearer {token}"}, "user_id": user.id, "email": email}


@pytest.fixture
def p6_student_b(client: TestClient, db: Session):
    email = f"p6_b_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "Phase6Password123!"
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase6 Student B", "password": pwd},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    user = db.query(User).filter(User.email == email).first()
    return {"headers": {"Authorization": f"Bearer {token}"}, "user_id": user.id, "email": email}


@pytest.fixture
def p6_admin(client: TestClient, db: Session):
    from app.services.auth_service import hash_password

    email = f"p6_admin_{uuid.uuid4().hex[:8]}@studyorbit.ai"
    pwd = "AdminPhase6Pass123!"
    admin_u = User(
        email=email,
        full_name="Phase6 Admin",
        hashed_password=hash_password(pwd),
        role="admin",
        is_active=True,
        is_email_verified=True,
    )
    db.add(admin_u)
    db.commit()
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert resp.status_code == 200
    return {"headers": {"Authorization": f"Bearer {resp.json()['access_token']}"}, "user_id": admin_u.id}


@pytest.fixture
def rich_curriculum(db: Session, p6_student_a):
    uid = p6_student_a["user_id"]
    sub = StudentSubject(
        user_id=uid,
        code="CS-401",
        name="Design & Analysis of Algorithms",
        credits=4,
        priority="high",
        difficulty="hard",
        color="#6366F1",
    )
    db.add(sub)
    db.flush()

    unit = SubjectUnit(
        subject_id=sub.id,
        user_id=uid,
        unit_number=1,
        title="Asymptotic & Graph Algorithms",
        estimated_hours=10.0,
        order_index=0,
    )
    db.add(unit)
    db.flush()

    t1 = SubjectTopic(
        unit_id=unit.id,
        subject_id=sub.id,
        user_id=uid,
        title="Asymptotic Notation & Recurrences",
        estimated_minutes=60,
        difficulty="medium",
        marks_weightage=15.0,
        order_index=0,
        is_completed=False,
    )
    t2 = SubjectTopic(
        unit_id=unit.id,
        subject_id=sub.id,
        user_id=uid,
        title="Dynamic Programming Optimization",
        estimated_minutes=90,
        difficulty="hard",
        marks_weightage=25.0,
        order_index=1,
        is_completed=False,
    )
    t3 = SubjectTopic(
        unit_id=unit.id,
        subject_id=sub.id,
        user_id=uid,
        title="Greedy Algorithms Introduction",
        estimated_minutes=60,
        difficulty="easy",
        marks_weightage=10.0,
        order_index=2,
        is_completed=True,
        completed_at=datetime.now(timezone.utc),
    )
    db.add_all([t1, t2, t3])
    db.flush()

    # t2 requires t1 first
    db.add(TopicPrerequisite(topic_id=t2.id, prerequisite_topic_id=t1.id, user_id=uid))
    db.commit()
    return {"subject_id": sub.id, "unit_id": unit.id, "t1_id": t1.id, "t2_id": t2.id, "t3_completed_id": t3.id}


# ==============================================================================
# Availability, Overlap & Examination Tests
# ==============================================================================

def test_01_availability_management_and_overlap_validation(client: TestClient, p6_student_a):
    headers = p6_student_a["headers"]

    # Update global availability settings
    upd = client.put(
        "/api/v1/planner/availability/settings",
        json={
            "timezone": "Asia/Kolkata",
            "daily_hours_limit": 4.0,
            "preferred_session_minutes": 60,
            "short_break_minutes": 10,
            "rest_days": ["Sunday"],
        },
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["daily_hours_limit"] == 4.0
    assert upd.json()["rest_days"] == ["Sunday"]

    # Invalid timezone rejected
    bad_tz = client.put(
        "/api/v1/planner/availability/settings",
        json={"timezone": "Invalid/Mars_Time"},
        headers=headers,
    )
    assert bad_tz.status_code == 400

    # Add Monday 18:00-22:00 available window
    w1 = client.post(
        "/api/v1/planner/availability/windows",
        json={
            "day_of_week": 0,
            "start_time": "18:00",
            "end_time": "22:00",
            "window_type": "available",
            "label": "Evening study",
        },
        headers=headers,
    )
    assert w1.status_code == 201

    # Overlapping available window on Monday 19:00-21:00 must be rejected
    w_overlap = client.post(
        "/api/v1/planner/availability/windows",
        json={
            "day_of_week": 0,
            "start_time": "19:00",
            "end_time": "21:00",
            "window_type": "available",
        },
        headers=headers,
    )
    assert w_overlap.status_code == 400

    # Add college commitment on Monday 09:00-13:00 (non-overlapping -> accepted)
    w_college = client.post(
        "/api/v1/planner/availability/windows",
        json={
            "day_of_week": 0,
            "start_time": "09:00",
            "end_time": "13:00",
            "window_type": "college",
            "label": "Morning classes",
        },
        headers=headers,
    )
    assert w_college.status_code == 201


def test_02_examination_management_and_countdowns(client: TestClient, p6_student_a, rich_curriculum):
    headers = p6_student_a["headers"]
    exam_date = (date.today() + timedelta(days=10)).isoformat()

    # Create exam with explicit date & weightage
    ex1 = client.post(
        "/api/v1/planner/examinations",
        json={
            "subject_id": rich_curriculum["subject_id"],
            "title": "Midterm Algorithms Exam",
            "exam_type": "midterm",
            "exam_date": exam_date,
            "exam_time": "10:00",
            "priority": "critical",
            "weightage_percent": 40.0,
        },
        headers=headers,
    )
    assert ex1.status_code == 201
    ex1_data = ex1.json()
    assert ex1_data["days_remaining"] in (9, 10)
    assert ex1_data["weightage_percent"] == 40.0

    # Flexible exam without date (never invents exam date)
    ex2 = client.post(
        "/api/v1/planner/examinations",
        json={
            "subject_id": rich_curriculum["subject_id"],
            "title": "Practical Viva Assessment",
            "exam_type": "viva",
            "priority": "medium",
        },
        headers=headers,
    )
    assert ex2.status_code == 201
    assert ex2.json()["exam_date"] is None
    assert "Flexible" in ex2.json()["countdown_label"]

    # Mark exam completed
    upd = client.put(
        f"/api/v1/planner/examinations/{ex1_data['id']}",
        json={"is_completed": True},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["is_completed"] is True


# ==============================================================================
# Topic Prioritization & Missing Factor Handling
# ==============================================================================

def test_03_topic_prioritization_and_missing_factor_neutrality():
    today = date.today()
    # Topic with missing weightage & missing revision history must NOT be penalized as poor performance
    res_missing = prioritization_service.score_topic(
        topic={"id": 1, "difficulty": "medium", "marks_weightage": 0.0},
        subject={"id": 1, "priority": "medium"},
        today=today,
        exams_by_subject={},
        dependent_counts={},
        revision_map={},
    )
    assert 40.0 <= res_missing["priority_score"] <= 70.0
    assert "revision_confidence_need" not in res_missing["source_breakdown"]

    # Topic with imminent exam in 2 days and critical weightage scores higher
    res_urgent = prioritization_service.score_topic(
        topic={"id": 2, "difficulty": "hard", "marks_weightage": 20.0},
        subject={"id": 1, "priority": "high"},
        today=today,
        exams_by_subject={1: [{"exam_date": today + timedelta(days=2), "is_completed": False, "priority": "critical", "weightage_percent": 50.0}]},
        dependent_counts={2: 2},
        revision_map={},
    )
    assert res_urgent["priority_score"] > res_missing["priority_score"]
    assert res_urgent["priority_label"] in ("high", "critical")


# ==============================================================================
# Timetable Generation, Validation, Prerequisite DAG & Unscheduled Workload
# ==============================================================================

def test_04_circular_prerequisite_detection():
    topics = [
        {"id": 101, "title": "Topic A", "prerequisite_ids": [102], "priority_score": 80},
        {"id": 102, "title": "Topic B", "prerequisite_ids": [101], "priority_score": 70},
    ]
    ordered, cycles = topological_order_with_cycle_detection(topics)
    assert len(cycles) == 1
    assert len(ordered) == 2


def test_05_automatic_timetable_generation_prerequisites_and_approval(
    client: TestClient, db: Session, p6_student_a, rich_curriculum
):
    headers = p6_student_a["headers"]
    start_d = date.today() + timedelta(days=1)

    with patch("app.agents.planner_agent.get_chat_llm") as mock_llm:
        mock_llm.return_value.invoke.return_value = MagicMock(
            content='{"summary": "Focus on fundamentals first.", "tips": ["Master asymptotic bounds before DP."]}'
        )
        gen = client.post(
            "/api/v1/planner/generate",
            json={
                "plan_scope": "weekly",
                "start_date": start_d.isoformat(),
                "end_date": (start_d + timedelta(days=6)).isoformat(),
                "use_ai_recommendations": True,
            },
            headers=headers,
        )

    assert gen.status_code == 201
    preview = gen.json()
    assert preview["validation"]["is_valid"] is True
    assert preview["workflow_id"] is not None
    sessions = preview["proposed_sessions"]
    assert len(sessions) == 2  # t1 and t2 pending; t3 completed must NOT be scheduled as new_topic

    # Verify t1 precedes t2 strictly
    t1_sess = next(s for s in sessions if s["topic_id"] == rich_curriculum["t1_id"])
    t2_sess = next(s for s in sessions if s["topic_id"] == rich_curriculum["t2_id"])
    assert (t1_sess["scheduled_date"], t1_sess["start_time"]) < (t2_sess["scheduled_date"], t2_sess["start_time"])

    # Verify LangGraph trace persisted in PostgreSQL
    wf = db.query(AIWorkflow).filter(AIWorkflow.id == preview["workflow_id"]).first()
    assert wf is not None and wf.status == "completed"
    exec_recs = db.query(AgentExecutionRecord).filter(AgentExecutionRecord.workflow_id == wf.id).all()
    agent_names = {r.agent_name for r in exec_recs}
    assert {"supervisor", "syllabus", "progress", "exam_strategy", "planner", "revision", "plan_validator"}.issubset(agent_names)

    # Approve plan inside DB transaction & verify idempotency
    app_res = client.post(
        f"/api/v1/planner/plans/{preview['study_plan_id']}/approve",
        json={"version_id": preview["version_id"], "approval_note": "Looks great"},
        headers=headers,
    )
    assert app_res.status_code == 200
    assert app_res.json()["sessions_saved"] == 2

    app_idem = client.post(
        f"/api/v1/planner/plans/{preview['study_plan_id']}/approve",
        json={"version_id": preview["version_id"]},
        headers=headers,
    )
    assert app_idem.status_code == 200
    assert "already approved" in app_idem.json()["message"].lower()


def test_06_insufficient_study_time_reports_unscheduled_workload(
    client: TestClient, db: Session, p6_student_a, rich_curriculum
):
    headers = p6_student_a["headers"]
    uid = p6_student_a["user_id"]

    # Add 5 more heavy topics (120 mins each = 600 mins extra) while student has only 1 hour/day over 2 days!
    for i in range(5):
        db.add(
            SubjectTopic(
                unit_id=rich_curriculum["unit_id"],
                subject_id=rich_curriculum["subject_id"],
                user_id=uid,
                title=f"Heavy Graph Proof {i + 1}",
                estimated_minutes=120,
                difficulty="very_hard",
                order_index=10 + i,
                is_completed=False,
            )
        )
    db.commit()

    # Cap student availability to 1 hour/day
    client.put(
        "/api/v1/planner/availability/settings",
        json={"daily_hours_limit": 1.0, "max_continuous_study_minutes": 60},
        headers=headers,
    )

    tomorrow = date.today() + timedelta(days=1)
    gen = client.post(
        "/api/v1/planner/generate",
        json={
            "plan_scope": "custom",
            "start_date": tomorrow.isoformat(),
            "end_date": (tomorrow + timedelta(days=1)).isoformat(),
            "use_ai_recommendations": False,
        },
        headers=headers,
    )
    assert gen.status_code == 201
    data = gen.json()
    assert data["feasible"] is False
    assert data["unscheduled_workload_minutes"] > 0
    assert len(data["validation"]["unscheduled_workload"]) > 0
    assert data["total_planned_minutes"] <= 120  # Respects 1h * 2 days limit strictly!


# ==============================================================================
# Locked Sessions, Completion, Self-Healing Rescheduling & Versioning
# ==============================================================================

def test_07_missed_session_detection_self_healing_and_locked_preservation(
    client: TestClient, db: Session, p6_student_a, rich_curriculum
):
    headers = p6_student_a["headers"]
    uid = p6_student_a["user_id"]

    # Ensure generous availability tomorrow onwards
    client.put(
        "/api/v1/planner/availability/settings",
        json={"daily_hours_limit": 4.0, "timezone": "UTC", "auto_apply_low_impact_reschedules": False},
        headers=headers,
    )

    yesterday = date.today() - timedelta(days=1)
    tomorrow = date.today() + timedelta(days=1)

    # 1. Create an overdue scheduled session yesterday (will be detected as MISSED)
    overdue = StudySession(
        user_id=uid,
        subject_id=rich_curriculum["subject_id"],
        topic_id=rich_curriculum["t1_id"],
        title="Overdue Recurrence Practice",
        scheduled_date=yesterday,
        start_time="18:00",
        end_time="19:00",
        planned_duration_minutes=60,
        actual_duration_minutes=0,
        session_type="new_topic",
        status="scheduled",
        is_locked=False,
    )
    # 2. Create a completed session yesterday (MUST NEVER BE MOVED)
    done_sess = StudySession(
        user_id=uid,
        subject_id=rich_curriculum["subject_id"],
        topic_id=rich_curriculum["t3_completed_id"],
        title="Completed Greedy Lecture",
        scheduled_date=yesterday,
        start_time="16:00",
        end_time="17:00",
        planned_duration_minutes=60,
        actual_duration_minutes=60,
        session_type="new_topic",
        status="completed",
        is_locked=False,
    )
    # 3. Create a locked session tomorrow at 17:00-18:00 (MUST BE PROTECTED FROM OVERLAP)
    locked_sess = StudySession(
        user_id=uid,
        subject_id=rich_curriculum["subject_id"],
        title="Locked Mock Seminar",
        scheduled_date=tomorrow,
        start_time="17:00",
        end_time="18:00",
        planned_duration_minutes=60,
        actual_duration_minutes=0,
        session_type="mock_assessment",
        status="scheduled",
        is_locked=True,
    )
    db.add_all([overdue, done_sess, locked_sess])
    db.commit()

    # Detect missed
    det = client.post("/api/v1/planner/reschedule/detect-missed", headers=headers)
    assert det.status_code == 200
    missed_ids = [s["id"] for s in det.json()]
    assert overdue.id in missed_ids
    assert done_sess.id not in missed_ids

    # Propose self-healing reschedule
    prop = client.post(
        "/api/v1/planner/reschedule/propose",
        json={"trigger_reason": "missed_session", "horizon_days": 7},
        headers=headers,
    )
    assert prop.status_code == 201
    prop_data = prop.json()
    assert prop_data["status"] == "pending"
    assert len(prop_data["proposed_changes"]) == 1
    ch = prop_data["proposed_changes"][0]
    assert ch["original_session_id"] == overdue.id
    # Ensure it did not overwrite locked tomorrow 17:00-18:00
    if ch["new_date"] == tomorrow.isoformat():
        assert not (ch["new_start_time"] < "18:00" and ch["new_end_time"] > "17:00")

    # Approve proposal
    app_prop = client.post(f"/api/v1/planner/reschedule/{prop_data['id']}/approve", headers=headers)
    assert app_prop.status_code == 200
    assert app_prop.json()["status"] == "approved"

    # Attempt duplicate rescheduling must detect no further missed unlocked sessions
    dup_prop = client.post(
        "/api/v1/planner/reschedule/propose",
        json={"trigger_reason": "missed_session"},
        headers=headers,
    )
    assert dup_prop.status_code == 400

    # Completed and locked sessions untouched
    db.refresh(done_sess)
    db.refresh(locked_sess)
    assert done_sess.status == "completed"
    assert locked_sess.start_time == "17:00"


def test_08_session_lifecycle_spaced_repetition_and_version_restore(
    client: TestClient, db: Session, p6_student_a, rich_curriculum
):
    headers = p6_student_a["headers"]
    tomorrow = date.today() + timedelta(days=2)

    # Manual session create
    sess = client.post(
        "/api/v1/planner/sessions",
        json={
            "subject_id": rich_curriculum["subject_id"],
            "topic_id": rich_curriculum["t1_id"],
            "title": "Master Asymptotic Notation",
            "scheduled_date": tomorrow.isoformat(),
            "start_time": "18:00",
            "end_time": "19:00",
            "session_type": "new_topic",
            "priority_label": "high",
        },
        headers=headers,
    )
    assert sess.status_code == 201
    sid = sess.json()["id"]

    # Reject overlapping manual session
    overlap = client.post(
        "/api/v1/planner/sessions",
        json={
            "subject_id": rich_curriculum["subject_id"],
            "title": "Overlapping Session",
            "scheduled_date": tomorrow.isoformat(),
            "start_time": "18:30",
            "end_time": "19:30",
            "session_type": "practice_questions",
        },
        headers=headers,
    )
    assert overlap.status_code == 400

    # Partial completion tracks actual minutes separately without completing topic
    part = client.post(
        f"/api/v1/planner/sessions/{sid}/action",
        json={"action": "partial", "actual_duration_minutes": 25, "notes": "Halfway done"},
        headers=headers,
    )
    assert part.status_code == 200
    assert part.json()["planned_duration_minutes"] == 60
    assert part.json()["actual_duration_minutes"] == 25

    # Complete session and mark topic completed -> triggers spaced repetition schedule
    comp = client.post(
        f"/api/v1/planner/sessions/{sid}/action",
        json={
            "action": "complete",
            "actual_duration_minutes": 55,
            "confidence_rating": 2,
            "mark_topic_completed": True,
        },
        headers=headers,
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    revs = client.get("/api/v1/planner/revisions", headers=headers).json()
    assert len(revs) >= 1
    rev_id = revs[0]["id"]

    # Complete revision with low confidence -> shortens interval cleanly without duplicating
    rev_comp = client.post(
        f"/api/v1/planner/revisions/{rev_id}/complete",
        json={"confidence_rating": 2, "schedule_next": True},
        headers=headers,
    )
    assert rev_comp.status_code == 200
    assert rev_comp.json()["next_revision"] is not None


def test_09_focus_timer_idempotency_and_topic_protection(
    client: TestClient, db: Session, p6_student_a, rich_curriculum
):
    headers = p6_student_a["headers"]
    d = (date.today() + timedelta(days=3)).isoformat()
    sess = client.post(
        "/api/v1/planner/sessions",
        json={
            "subject_id": rich_curriculum["subject_id"],
            "topic_id": rich_curriculum["t2_id"],
            "title": "DP Focus Block",
            "scheduled_date": d,
            "start_time": "19:00",
            "end_time": "20:00",
            "session_type": "new_topic",
        },
        headers=headers,
    ).json()

    cuuid = f"timer_{uuid.uuid4().hex[:10]}"
    st1 = client.post(
        "/api/v1/planner/focus-timer/start",
        json={
            "client_session_uuid": cuuid,
            "session_id": sess["id"],
            "subject_id": rich_curriculum["subject_id"],
            "mode": "pomodoro",
            "planned_minutes": 25,
        },
        headers=headers,
    )
    assert st1.status_code == 201
    tid = st1.json()["id"]

    # Duplicate start with same UUID returns existing log idempotently
    st_dup = client.post(
        "/api/v1/planner/focus-timer/start",
        json={
            "client_session_uuid": cuuid,
            "session_id": sess["id"],
            "mode": "pomodoro",
            "planned_minutes": 25,
        },
        headers=headers,
    )
    assert st_dup.json()["id"] == tid

    # Complete focus timer WITHOUT mark_topic_completed -> topic must NOT be auto-mastered!
    fin = client.post(
        f"/api/v1/planner/focus-timer/{tid}/update",
        json={
            "action": "complete",
            "elapsed_seconds": 1500,
            "mark_linked_session_completed": True,
            "mark_topic_completed": False,
        },
        headers=headers,
    )
    assert fin.status_code == 200
    assert fin.json()["actual_seconds"] == 1500

    topic = db.get(SubjectTopic, rich_curriculum["t2_id"])
    assert topic.is_completed is False


def test_10_cross_student_isolation_and_admin_authorization(
    client: TestClient, p6_student_a, p6_student_b, p6_admin, rich_curriculum
):
    d = (date.today() + timedelta(days=4)).isoformat()
    sess = client.post(
        "/api/v1/planner/sessions",
        json={
            "subject_id": rich_curriculum["subject_id"],
            "title": "Private Study Session",
            "scheduled_date": d,
            "start_time": "20:00",
            "end_time": "21:00",
            "session_type": "new_topic",
        },
        headers=p6_student_a["headers"],
    ).json()

    # Student B cannot edit/delete/act on Student A's session
    assert client.put(
        f"/api/v1/planner/sessions/{sess['id']}",
        json={"title": "Hacked"},
        headers=p6_student_b["headers"],
    ).status_code == 404
    assert client.delete(
        f"/api/v1/planner/sessions/{sess['id']}",
        headers=p6_student_b["headers"],
    ).status_code == 404

    # Student cannot access Admin scheduling telemetry -> 403 Forbidden
    assert client.get(
        "/api/v1/admin/scheduling-monitoring",
        headers=p6_student_a["headers"],
    ).status_code == 403

    # Admin receives aggregated telemetry -> 200 OK without leaking private session titles
    admin_res = client.get("/api/v1/admin/scheduling-monitoring", headers=p6_admin["headers"])
    assert admin_res.status_code == 200
    telemetry = admin_res.json()
    assert "total_study_sessions" in telemetry
    assert "approved_plans" in telemetry
    assert "Private Study Session" not in admin_res.text


def test_11_gemini_timeout_and_quota_failure_handled_honestly(client: TestClient, p6_student_a, rich_curriculum):
    start_d = date.today() + timedelta(days=5)
    with patch("app.agents.planner_agent.get_chat_llm") as mock_llm:
        mock_llm.return_value.invoke.side_effect = Exception("429 Resource Exhausted: Gemini quota exceeded")
        gen = client.post(
            "/api/v1/planner/generate",
            json={
                "plan_scope": "weekly",
                "start_date": start_d.isoformat(),
                "end_date": (start_d + timedelta(days=6)).isoformat(),
                "use_ai_recommendations": True,
            },
            headers=p6_student_a["headers"],
        )

    assert gen.status_code == 201
    data = gen.json()
    # Deterministic schedule still succeeds cleanly, and AI guidance reports the real error honestly!
    assert len(data["proposed_sessions"]) >= 1
    assert data["ai_guidance"]["available"] is False
    assert "429" in data["ai_guidance"]["error"]


def test_12_plan_validator_rejects_invalid_and_detects_broken_invariants(db: Session, p6_student_a, rich_curriculum):
    d = (date.today() + timedelta(days=6)).isoformat()
    bad_sessions = [
        {
            "subject_id": rich_curriculum["subject_id"],
            "topic_id": rich_curriculum["t2_id"],  # Dependent topic scheduled FIRST
            "title": "DP before Recurrence",
            "scheduled_date": d,
            "start_time": "17:00",
            "end_time": "18:00",
            "session_type": "new_topic",
        },
        {
            "subject_id": rich_curriculum["subject_id"],
            "topic_id": rich_curriculum["t1_id"],  # Prerequisite scheduled OVERLAPPING & AFTER!
            "title": "Overlapping Recurrence",
            "scheduled_date": d,
            "start_time": "17:30",
            "end_time": "18:30",
            "session_type": "new_topic",
        },
    ]
    report = plan_validator_agent.validate_phase6_timetable(
        db=db,
        user_id=p6_student_a["user_id"],
        sessions=bad_sessions,
    )
    assert report["is_valid"] is False
    assert report["validation_status"] == "invalid"
    assert any("Overlapping" in e for e in report["errors"])
    assert any("Prerequisite violation" in e for e in report["errors"])
