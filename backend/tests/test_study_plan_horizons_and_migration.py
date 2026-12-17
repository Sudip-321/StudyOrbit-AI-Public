"""
Regression & Migration-Upgrade Tests for Phase 10.2:
1. Full Alembic migration upgrade path from legacy Phase 3 study_plans schema
   (subject_code NOT NULL, start_date/end_date TIMESTAMPTZ NOT NULL) through
   Phase 10 -> Phase 10.2 in an isolated schema inside studyorbit_test_db.
2. End-to-end study plan generation, DB persistence, preview, approval, and
   calendar session visibility across ALL planning horizons:
   - today
   - tomorrow (with target_exam_date e.g. Dec 4, 2026)
   - weekly (with target_exam_date e.g. Dec 4, 2026)
   - monthly
   - exam_prep
   and BOTH single-subject (BTCS 704-18 Deep Learning -> real subject_code)
   and multi-subject plans (subject_code NULL, zero fake subject codes).
"""

import os
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models.academic import SubjectTopic, SubjectUnit
from app.models.scheduling import StudySession
from app.models.student_profile import StudentSubject
from app.models.study_plan import StudyPlan
from app.models.user import User
from app.services.availability_service import availability_service


@contextmanager
def _frozen_student_clock(fixed_local_dt: datetime):
    """
    Deterministic timezone-aware clock helper for planner/availability tests.
    Converts `fixed_local_dt` into each student setting's configured IANA timezone
    without mutating the host Windows system clock.
    """
    assert fixed_local_dt.tzinfo is not None, "fixed_local_dt must be timezone-aware"

    def _fake_now(setting):
        try:
            tz = ZoneInfo(setting.timezone)
        except Exception:
            tz = ZoneInfo("Asia/Kolkata")
        return fixed_local_dt.astimezone(tz)

    def _fake_today(setting):
        return _fake_now(setting).date()

    with (
        patch.object(availability_service, "get_student_now", side_effect=_fake_now),
        patch.object(availability_service, "get_student_today", side_effect=_fake_today),
    ):
        yield fixed_local_dt


def _mock_llm_response():
    return MagicMock(
        content=(
            '{"prioritized_order": ["Deep Learning Foundations"], '
            '"study_tips": ["Focus on backpropagation derivations first."], '
            '"pacing_strategy": "Balanced study blocks", '
            '"estimated_readiness_boost": "High"}'
        )
    )


def test_alembic_existing_database_migration_upgrade_path(monkeypatch):
    """
    Reproduces an existing database created at Phase 3 (study_plans.subject_code NOT NULL,
    start_date/end_date TIMESTAMPTZ NOT NULL) with pre-existing records, upgrades via Alembic
    all the way through Phase 10 -> phase102_study_plans_schema_001, and verifies:
    - Legacy records are preserved without deletion or reset
    - subject_code is nullable (supports multi-subject plans with NULL)
    - start_date & end_date are DATE and nullable
    - Both single-subject and multi-subject inserts succeed cleanly
    """
    assert "studyorbit_test_db" in str(engine.url)
    schema_name = f"mig_upgrade_verify_{uuid.uuid4().hex[:8]}"
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    monkeypatch.chdir(backend_dir)
    alembic_cfg = Config(os.path.join(backend_dir, "alembic.ini"))

    with engine.connect() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema_name};"))
        conn.execute(text(f"SET search_path TO {schema_name};"))
        conn.commit()

        try:
            alembic_cfg.attributes["connection"] = conn
            # 1. Start from legacy Phase 3 schema
            command.upgrade(alembic_cfg, "phase3_auth_onboarding_001")

            # Verify Phase 3 created restrictive subject_code NOT NULL and TIMESTAMPTZ dates
            cols_p3 = {
                r[0]: (r[1], r[2])
                for r in conn.execute(
                    text(
                        """
                        SELECT column_name, data_type, is_nullable
                        FROM information_schema.columns
                        WHERE table_schema = :sch AND table_name = 'study_plans'
                        """
                    ),
                    {"sch": schema_name},
                ).fetchall()
            }
            assert cols_p3["subject_code"][1] == "NO"
            assert cols_p3["start_date"][0] != "date"
            assert cols_p3["start_date"][1] == "NO"

            # Insert an existing Phase 3 user & study_plan record that must survive all upgrades
            user_id = conn.execute(
                text(
                    """
                    INSERT INTO users (email, full_name, hashed_password, role, is_active, is_superuser)
                    VALUES (:email, 'Legacy Student', 'hash', 'student', true, false)
                    RETURNING id
                    """
                ),
                {"email": f"legacy_{uuid.uuid4().hex[:6]}@example.com"},
            ).scalar_one()

            legacy_plan_id = conn.execute(
                text(
                    """
                    INSERT INTO study_plans
                        (user_id, title, subject_code, description, start_date, end_date, status)
                    VALUES
                        (:uid, 'Legacy Phase 3 Plan', 'BTCS 704-18', 'Preserved record',
                         '2026-12-01T00:00:00Z', '2026-12-07T00:00:00Z', 'active')
                    RETURNING id
                    """
                ),
                {"uid": user_id},
            ).scalar_one()
            conn.commit()

            # 2. Upgrade existing database schema through Phase 6..10 -> Phase 10.2 head
            command.upgrade(alembic_cfg, "head")

            # 3. Verify upgraded study_plans columns in the upgraded schema
            cols_head = {
                r[0]: (r[1].lower(), r[2].upper())
                for r in conn.execute(
                    text(
                        """
                        SELECT column_name, data_type, is_nullable
                        FROM information_schema.columns
                        WHERE table_schema = :sch AND table_name = 'study_plans'
                        """
                    ),
                    {"sch": schema_name},
                ).fetchall()
            }
            assert cols_head["subject_code"][1] == "YES"
            assert cols_head["start_date"] == ("date", "YES")
            assert cols_head["end_date"] == ("date", "YES")
            assert cols_head["total_hours_allocated"][1] == "YES"
            assert cols_head["hours_completed"][1] == "YES"

            # 4. Verify legacy row was preserved intact with DATE values converted cleanly
            legacy_row = conn.execute(
                text("SELECT title, subject_code, start_date, end_date FROM study_plans WHERE id = :pid"),
                {"pid": legacy_plan_id},
            ).fetchone()
            assert legacy_row is not None
            assert legacy_row[0] == "Legacy Phase 3 Plan"
            assert legacy_row[1] == "BTCS 704-18"
            assert legacy_row[2] == date(2026, 12, 1)
            assert legacy_row[3] == date(2026, 12, 7)

            # 5. Verify inserting both NULL subject_code (multi-subject) and explicit subject_code succeed
            multi_id = conn.execute(
                text(
                    """
                    INSERT INTO study_plans
                        (user_id, title, subject_code, plan_scope, start_date, end_date, status,
                         is_active_plan, total_planned_minutes, unscheduled_workload_minutes)
                    VALUES
                        (:uid, 'Multi-Subject Weekly Plan', NULL, 'weekly', '2026-12-03', '2026-12-09',
                         'pending_approval', false, 180, 0)
                    RETURNING id
                    """
                ),
                {"uid": user_id},
            ).scalar_one()
            assert multi_id > legacy_plan_id
            conn.commit()
        finally:
            conn.execute(text("SET search_path TO public;"))
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE;"))
            conn.commit()


@pytest.fixture
def horizon_student(client: TestClient, db: Session):
    """Creates a student with BTCS 704-18 Deep Learning + a second subject for single/multi-subject tests."""
    email = f"horizon_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "HorizonPassword123!"
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Horizon Test Student", "password": pwd},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user = db.query(User).filter(User.email == email).first()

    # Configure generous daily availability windows so all horizons schedule reliably
    client.put(
        "/api/v1/planner/availability/settings",
        json={
            "timezone": "Asia/Kolkata",
            "daily_hours_limit": 6.0,
            "preferred_session_minutes": 60,
            "short_break_minutes": 10,
            "long_break_minutes": 20,
            "max_continuous_study_minutes": 180,
            "rest_days": [],
        },
        headers=headers,
    )
    for dow in range(7):
        client.post(
            "/api/v1/planner/availability/windows",
            json={
                "day_of_week": dow,
                "start_time": "08:00",
                "end_time": "22:00",
                "window_type": "available",
                "label": "Daily Study Block",
            },
            headers=headers,
        )

    # Subject 1: exact reported subject BTCS 704-18 Deep Learning
    dl_subj = StudentSubject(
        user_id=user.id,
        code="BTCS 704-18",
        name="Deep Learning",
        credits=4,
        priority="high",
        difficulty="hard",
        color="#6366F1",
        syllabus_status="analyzed",
    )
    db.add(dl_subj)
    db.flush()

    dl_unit = SubjectUnit(
        user_id=user.id,
        subject_id=dl_subj.id,
        unit_number=1,
        title="Neural Networks & Backpropagation",
        estimated_hours=4.0,
    )
    db.add(dl_unit)
    db.flush()

    dl_t1 = SubjectTopic(
        user_id=user.id,
        subject_id=dl_subj.id,
        unit_id=dl_unit.id,
        title="Perceptron & Activation Functions",
        estimated_minutes=60,
        difficulty="medium",
        marks_weightage=15.0,
        order_index=1,
    )
    dl_t2 = SubjectTopic(
        user_id=user.id,
        subject_id=dl_subj.id,
        unit_id=dl_unit.id,
        title="Backpropagation & Gradient Descent",
        estimated_minutes=60,
        difficulty="hard",
        marks_weightage=20.0,
        order_index=2,
    )
    db.add_all([dl_t1, dl_t2])

    # Subject 2: Distributed Systems for multi-subject verification
    ds_subj = StudentSubject(
        user_id=user.id,
        code="BTCS 701-18",
        name="Distributed Systems",
        credits=4,
        priority="medium",
        difficulty="medium",
        color="#10B981",
        syllabus_status="analyzed",
    )
    db.add(ds_subj)
    db.flush()

    ds_unit = SubjectUnit(
        user_id=user.id,
        subject_id=ds_subj.id,
        unit_number=1,
        title="Consensus & Replication",
        estimated_hours=3.0,
    )
    db.add(ds_unit)
    db.flush()

    ds_t1 = SubjectTopic(
        user_id=user.id,
        subject_id=ds_subj.id,
        unit_id=ds_unit.id,
        title="Raft Consensus Protocol",
        estimated_minutes=60,
        difficulty="medium",
        marks_weightage=12.0,
        order_index=1,
    )
    db.add(ds_t1)
    db.commit()

    return {
        "headers": headers,
        "user_id": user.id,
        "dl_subject_id": dl_subj.id,
        "ds_subject_id": ds_subj.id,
    }


@pytest.mark.parametrize(
    "plan_scope",
    ["today", "tomorrow", "weekly", "monthly", "exam_prep"],
)
def test_all_planning_horizons_single_subject_generate_approve_calendar(
    client: TestClient, db: Session, horizon_student, plan_scope: str
):
    """
    Verifies single-subject planning (BTCS 704-18 Deep Learning) across ALL horizons
    (today, tomorrow, weekly, monthly, exam_prep) using a deterministic morning
    Asia/Kolkata test clock and exam dates relative to that clock.
    """
    headers = horizon_student["headers"]
    user_id = horizon_student["user_id"]
    dl_id = horizon_student["dl_subject_id"]

    fixed_morning = datetime(2026, 12, 4, 9, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    clock_today = fixed_morning.date()
    target_exam = (
        (clock_today + timedelta(days=5)).isoformat()
        if plan_scope == "exam_prep"
        else clock_today.isoformat()
    )

    with _frozen_student_clock(fixed_morning):
        with patch("app.agents.planner_agent.get_chat_llm") as mock_llm:
            mock_llm.return_value.invoke.return_value = _mock_llm_response()
            gen_resp = client.post(
                "/api/v1/planner/generate",
                json={
                    "plan_scope": plan_scope,
                    "target_exam_date": target_exam,
                    "subject_ids": [dl_id],
                    "focus_goal": f"Focus on BTCS 704-18 Deep Learning ({plan_scope})",
                    "include_revisions": True,
                    "use_ai_recommendations": True,
                    "preserve_locked_sessions": True,
                },
                headers=headers,
            )

        assert gen_resp.status_code == 201, f"{plan_scope} failed: {gen_resp.text}"
        preview = gen_resp.json()
        assert preview["plan_scope"] == plan_scope
        assert len(preview["proposed_sessions"]) >= 1
        assert preview["validation"]["is_valid"] is True

        # Confirm DB persisted StudyPlan with real subject_code (not fake)
        db.expire_all()
        sp = db.get(StudyPlan, preview["study_plan_id"])
        assert sp is not None
        assert sp.user_id == user_id
        assert sp.subject_code == "BTCS 704-18"
        assert sp.status == "pending_approval"

        # Approve and persist into StudySession calendar rows
        app_resp = client.post(
            f"/api/v1/planner/plans/{preview['study_plan_id']}/approve",
            json={
                "version_id": preview["version_id"],
                "edited_sessions": preview["proposed_sessions"],
                "approval_note": f"Approved {plan_scope} test plan",
            },
            headers=headers,
        )
        assert app_resp.status_code == 200, app_resp.text
        app_data = app_resp.json()
        assert app_data["status"] == "approved"
        assert app_data["sessions_saved"] == len(preview["proposed_sessions"])

        # Verify sessions appear in calendar endpoints (/sessions and scope-matching /schedule/*)
        sess_resp = client.get("/api/v1/planner/sessions", headers=headers)
        assert sess_resp.status_code == 200
        scheduled_items = [s for s in sess_resp.json() if s["study_plan_id"] == preview["study_plan_id"]]
        assert len(scheduled_items) == len(preview["proposed_sessions"])
        assert all(s["subject_code"] == "BTCS 704-18" for s in scheduled_items)

        # Check calendar schedule views
        if plan_scope in ("today", "tomorrow"):
            target_d = preview["start_date"]
            daily_resp = client.get(f"/api/v1/planner/schedule/daily?target_date={target_d}", headers=headers)
            assert daily_resp.status_code == 200
            assert any(s["study_plan_id"] == preview["study_plan_id"] for s in daily_resp.json())
        elif plan_scope == "weekly":
            wk_resp = client.get(f"/api/v1/planner/schedule/weekly?start_date={preview['start_date']}", headers=headers)
            assert wk_resp.status_code == 200
            assert any(s["study_plan_id"] == preview["study_plan_id"] for s in wk_resp.json())
        elif plan_scope == "monthly":
            mo_resp = client.get(f"/api/v1/planner/schedule/monthly?start_date={preview['start_date']}", headers=headers)
            assert mo_resp.status_code == 200
            assert any(s["study_plan_id"] == preview["study_plan_id"] for s in mo_resp.json())


def test_multi_subject_plans_persist_null_subject_code_without_fake_values(
    client: TestClient, db: Session, horizon_student
):
    """
    Verifies both explicit multi-subject (`subject_ids=[id1, id2]`) and all-subjects (`subject_ids=None`)
    generate, save with subject_code=NULL (no fake codes), approve, and display both subjects
    on the student's study calendar under a deterministic morning clock.
    """
    headers = horizon_student["headers"]
    dl_id = horizon_student["dl_subject_id"]
    ds_id = horizon_student["ds_subject_id"]
    fixed_morning = datetime(2026, 12, 4, 9, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    target_exam = (fixed_morning.date() + timedelta(days=2)).isoformat()

    with _frozen_student_clock(fixed_morning):
        for subject_filter, scope_name in [([dl_id, ds_id], "weekly"), (None, "tomorrow")]:
            with patch("app.agents.planner_agent.get_chat_llm") as mock_llm:
                mock_llm.return_value.invoke.return_value = _mock_llm_response()
                gen_resp = client.post(
                    "/api/v1/planner/generate",
                    json={
                        "plan_scope": scope_name,
                        "target_exam_date": target_exam,
                        "subject_ids": subject_filter,
                        "focus_goal": "Multi-subject preparation plan",
                        "include_revisions": True,
                        "use_ai_recommendations": False,
                        "preserve_locked_sessions": True,
                    },
                    headers=headers,
                )

            assert gen_resp.status_code == 201, f"Multi-subject {scope_name} failed: {gen_resp.text}"
            preview = gen_resp.json()
            assert len(preview["proposed_sessions"]) >= 2

            db.expire_all()
            sp = db.get(StudyPlan, preview["study_plan_id"])
            assert sp is not None
            assert sp.subject_code is None  # Must stay NULL rather than inserting a fake subject code

            subject_codes_in_preview = {s["subject_code"] for s in preview["proposed_sessions"]}
            assert "BTCS 704-18" in subject_codes_in_preview
            assert "BTCS 701-18" in subject_codes_in_preview

            app_resp = client.post(
                f"/api/v1/planner/plans/{preview['study_plan_id']}/approve",
                json={"version_id": preview["version_id"]},
                headers=headers,
            )
            assert app_resp.status_code == 200
            assert app_resp.json()["sessions_saved"] == len(preview["proposed_sessions"])

            cal_resp = client.get(
                f"/api/v1/planner/sessions?start_date={preview['start_date']}&end_date={preview['end_date']}",
                headers=headers,
            )
            assert cal_resp.status_code == 200
            saved_codes = {
                s["subject_code"]
                for s in cal_resp.json()
                if s["study_plan_id"] == preview["study_plan_id"]
            }
            assert saved_codes == {"BTCS 704-18", "BTCS 701-18"}


def test_insufficient_remaining_study_time_preserves_deadline_constraints(
    client: TestClient, horizon_student
):
    """
    Reproduces late-evening execution (21:30 IST) when the student's daily availability
    window ends at 22:00 IST (only 30 minutes left today, insufficient for 60-minute topics):
    - `today` (and same-day `exam_prep` due today) must NOT fabricate past or after-22:00 blocks,
      returning 0 proposed sessions and honestly reporting unscheduled_workload.
    - `tomorrow` at the same late-evening timestamp MUST still schedule cleanly into tomorrow's window.
    """
    headers = horizon_student["headers"]
    dl_id = horizon_student["dl_subject_id"]
    late_evening_ist = datetime(2026, 12, 4, 21, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
    clock_today = late_evening_ist.date()

    with _frozen_student_clock(late_evening_ist):
        # 1. Insufficient time remaining today -> planner preserves constraints and reports deficit
        for constrained_scope in ("today", "exam_prep"):
            resp = client.post(
                "/api/v1/planner/generate",
                json={
                    "plan_scope": constrained_scope,
                    "target_exam_date": clock_today.isoformat(),
                    "subject_ids": [dl_id],
                    "focus_goal": "Late evening feasibility check",
                    "include_revisions": False,
                    "use_ai_recommendations": False,
                    "preserve_locked_sessions": True,
                },
                headers=headers,
            )
            assert resp.status_code == 201, resp.text
            data = resp.json()
            assert data["proposed_sessions"] == []
            assert data["total_planned_minutes"] == 0
            assert data["unscheduled_workload_minutes"] == 120
            assert data["feasible"] is False
            unsched = data["validation"]["unscheduled_workload"]
            assert len(unsched) == 2
            assert all(item["estimated_minutes"] == 60 for item in unsched)
            assert all(item.get("reason") for item in unsched)

        # 2. Tomorrow still has a full 08:00-22:00 window and schedules both 60m topics
        tmrw_resp = client.post(
            "/api/v1/planner/generate",
            json={
                "plan_scope": "tomorrow",
                "target_exam_date": (clock_today + timedelta(days=1)).isoformat(),
                "subject_ids": [dl_id],
                "focus_goal": "Tomorrow preparation check from late evening",
                "include_revisions": False,
                "use_ai_recommendations": False,
                "preserve_locked_sessions": True,
            },
            headers=headers,
        )
        assert tmrw_resp.status_code == 201, tmrw_resp.text
        tmrw_data = tmrw_resp.json()
        assert len(tmrw_data["proposed_sessions"]) == 2
        assert tmrw_data["validation"]["is_valid"] is True
