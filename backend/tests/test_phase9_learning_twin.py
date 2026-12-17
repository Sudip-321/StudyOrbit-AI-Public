"""
Comprehensive Phase 9 Backend Test Suite (studyorbit_test_db isolated).

Covers:
- Deterministic mastery estimation (study-time/single-question safeguards, multi-source weighting)
- Evidence confidence tiers & explanations
- Forgetting-curve retention heuristic R(t) = exp(-t / S) & insufficient-data handling
- Timezone-aware study consistency streaks respecting planned rest days
- Exam readiness & academic workload calculations
- Idempotent learning event capture & duplicate prevention
- Learning Twin persistence, snapshots, subject/topic drilldowns & cross-student isolation
- Date-range analytics with separated objective / AI viva / confidence metrics
- Recommendation deduplication & Study Planner approval integration
- Isolated What-If capacity simulation & explicit apply
- Privacy opt-out gating for Gemini narrative
- A4 PDF export generation & ownership check
- LangGraph 'learning_twin' workflow & Admin aggregate RBAC monitoring
"""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academic import SubjectTopic, SubjectUnit
from app.models.learning import Flashcard, FlashcardDeck, FlashcardReview
from app.models.learning_twin import (
    AcademicLearningEvent,
    LearningRecommendation,
    LearningSnapshot,
)
from app.models.scheduling import (
    Examination,
    FocusTimerLog,
    RevisionSchedule,
    StudentAvailabilitySetting,
    StudySession,
)
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.user import User
from app.services.learning_evidence_service import learning_evidence_service
from app.services.learning_metrics_engine import (
    compute_exam_readiness,
    compute_retention_estimate,
    compute_study_consistency,
    compute_topic_mastery_and_gap,
    compute_workload_analysis,
)


def _register_and_login(client: TestClient, role: str = "student", db: Session | None = None) -> dict:
    email = f"{role}.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    pw = "StrongPass@123"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"Phase9 {role.title()}", "password": pw, "role": role},
    )
    assert reg.status_code == 201
    if role == "admin" and db is not None:
        u = db.execute(select(User).where(User.email == email)).scalar_one()
        u.role = "admin"
        db.commit()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert login.status_code == 200
    data = login.json()
    return {
        "user_id": data["user"]["id"],
        "email": email,
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


# ==============================================================================
# 1. Deterministic Metrics Engine Unit Tests
# ==============================================================================


def test_01_mastery_guards_study_time_and_single_question():
    # Case A: 180 minutes of study time + topic marked complete, ZERO evaluations -> CANNOT be mastery
    study_only = compute_topic_mastery_and_gap(
        topic_difficulty="hard",
        topic_is_completed=True,
        completed_study_minutes=180,
        distinct_questions=0,
        assessment_attempts=0,
        objective_correct=0,
        objective_incorrect=0,
        objective_accuracy_percent=None,
        flashcard_reviews=0,
        flashcard_recall_rate_percent=None,
        revisions_completed=0,
        viva_turns=0,
        subjective_viva_score_percent=None,
        student_confidence_rating=5.0,
        last_activity_at=datetime.now(timezone.utc),
    )
    assert study_only["learning_state_category"] == "Learning"
    assert study_only["estimated_mastery_percent"] is None
    assert study_only["evidence_confidence_level"] == "Insufficient evidence"

    # Case B: 1 single correct answer -> NEVER Strong Performance
    single_q = compute_topic_mastery_and_gap(
        topic_difficulty="medium",
        topic_is_completed=True,
        completed_study_minutes=45,
        distinct_questions=1,
        assessment_attempts=1,
        objective_correct=1,
        objective_incorrect=0,
        objective_accuracy_percent=100.0,
        flashcard_reviews=0,
        flashcard_recall_rate_percent=None,
        revisions_completed=0,
        viva_turns=0,
        subjective_viva_score_percent=None,
        student_confidence_rating=None,
        last_activity_at=datetime.now(timezone.utc),
    )
    assert single_q["learning_state_category"] == "Insufficient Evidence"
    assert single_q["estimated_mastery_percent"] is None
    assert single_q["evidence_confidence_level"] == "Insufficient evidence"


def test_02_mastery_multi_source_and_weakness_explanation():
    weak = compute_topic_mastery_and_gap(
        topic_difficulty="medium",
        topic_is_completed=False,
        completed_study_minutes=60,
        distinct_questions=5,
        assessment_attempts=2,
        objective_correct=2,
        objective_incorrect=3,
        objective_accuracy_percent=40.0,
        flashcard_reviews=4,
        flashcard_recall_rate_percent=50.0,
        revisions_completed=0,
        viva_turns=0,
        subjective_viva_score_percent=None,
        student_confidence_rating=2.0,
        last_activity_at=datetime.now(timezone.utc),
    )
    assert weak["learning_state_category"] == "Needs Practice"
    assert weak["strength_gap_label"] == "Needs additional practice"
    assert "3 of the last 5" in weak["strength_gap_explanation"]
    assert weak["evidence_confidence_level"] in ("Moderate evidence", "Strong evidence")

    strong = compute_topic_mastery_and_gap(
        topic_difficulty="hard",
        topic_is_completed=True,
        completed_study_minutes=120,
        distinct_questions=6,
        assessment_attempts=2,
        objective_correct=5,
        objective_incorrect=1,
        objective_accuracy_percent=85.0,
        flashcard_reviews=5,
        flashcard_recall_rate_percent=90.0,
        revisions_completed=2,
        viva_turns=0,
        subjective_viva_score_percent=None,
        student_confidence_rating=4.5,
        last_activity_at=datetime.now(timezone.utc),
    )
    assert strong["learning_state_category"] == "Strong Performance"
    assert strong["evidence_confidence_level"] == "Strong evidence"
    assert strong["estimated_mastery_percent"] >= 75.0


def test_03_retention_forgetting_curve_and_insufficient_evidence():
    now = datetime.now(timezone.utc)
    empty_ret = compute_retention_estimate(
        last_reviewed_at=now,
        flashcard_reviews=0,
        flashcard_recall_rate_percent=None,
        revisions_completed=0,
        objective_accuracy_percent=None,
        assessment_attempts=0,
        now=now,
    )
    assert empty_ret["insufficient_evidence"] is True
    assert empty_ret["estimated_retention"] is None
    assert "Complete revision sessions and flashcard reviews" in empty_ret["message"]

    reviewed = compute_retention_estimate(
        last_reviewed_at=now - timedelta(days=3),
        flashcard_reviews=6,
        flashcard_recall_rate_percent=85.0,
        revisions_completed=2,
        objective_accuracy_percent=80.0,
        assessment_attempts=2,
        now=now,
    )
    assert reviewed["insufficient_evidence"] is False
    assert 0.05 <= reviewed["estimated_retention"] <= 1.0
    assert reviewed["memory_stability_days"] >= 2.5
    assert reviewed["recommended_next_revision"] is not None


def test_04_consistency_streaks_respect_rest_days():
    today = date(2026, 12, 2)  # Wednesday
    # Active Mon, Tue, Wed AND Fri/Sat before Sunday rest day -> Sunday rest day should bridge streak!
    sun = today - timedelta(days=3)  # Nov 29 = Sunday
    assert sun.strftime("%A") == "Sunday"
    active = {
        today,
        today - timedelta(days=1),
        today - timedelta(days=2),
        today - timedelta(days=4),
        today - timedelta(days=5),
    }
    mins = {d: 45 for d in active}
    res = compute_study_consistency(
        active_dates_local=active,
        daily_minutes_by_date=mins,
        today_local=today,
        rest_days=["Sunday"],
        daily_target_hours=1.0,
    )
    assert res["current_streak_days"] == 5
    assert res["longest_streak_days"] == 5


def test_05_readiness_and_workload_calculations():
    empty_r = compute_exam_readiness(
        total_topics=0,
        completed_topics=0,
        completed_attempts=0,
        objective_avg_percent=None,
        viva_avg_percent=None,
        total_revisions=0,
        completed_revisions=0,
        due_or_overdue_revisions=0,
        pending_workload_hours=0.0,
        available_hours_before_exam=None,
        nearest_exam_days=None,
    )
    assert empty_r["insufficient_data"] is True
    assert empty_r["readiness_indicator"] is None
    assert empty_r["label"] == "Not enough data"

    wl = compute_workload_analysis(
        pending_syllabus_hours=40.0,
        pending_revision_hours=8.0,
        scheduled_study_hours_7d=25.0,
        available_hours_7d=15.0,
        recorded_study_hours_7d=5.0,
        unscheduled_minutes=120,
        upcoming_exams_7d_or_14d=1,
    )
    assert wl["workload_status"] == "exceeds_capacity"
    assert "exceeds your available study time" in wl["advisory_message"]


# ==============================================================================
# 2. End-to-End Integration, Event Deduplication & Security Tests
# ==============================================================================


def test_06_idempotent_event_collection_prevents_duplicates(db: Session, client: TestClient):
    auth = _register_and_login(client, "student")
    uid = auth["user_id"]

    ev1 = learning_evidence_service.record_event(
        db,
        user_id=uid,
        event_type="study_session_completed",
        source_table="study_sessions",
        source_record_id=9991,
        metadata={"actual_minutes": 45},
        commit=True,
    )
    assert ev1 is not None

    # Duplicate event with same key MUST return None and not duplicate DB rows
    ev2 = learning_evidence_service.record_event(
        db,
        user_id=uid,
        event_type="study_session_completed",
        source_table="study_sessions",
        source_record_id=9991,
        metadata={"actual_minutes": 45},
        commit=True,
    )
    assert ev2 is None
    count = db.query(AcademicLearningEvent).filter(AcademicLearningEvent.user_id == uid).count()
    assert count == 1


def test_07_learning_twin_empty_and_populated_lifecycle_isolation(db: Session, client: TestClient):
    stu_a = _register_and_login(client, "student")
    stu_b = _register_and_login(client, "student")
    uid = stu_a["user_id"]

    # 1. Empty state returns zero fake metrics
    empty_res = client.get("/api/v1/learning-twin", headers=stu_a["headers"])
    assert empty_res.status_code == 200
    empty_body = empty_res.json()
    assert empty_body["has_sufficient_history"] is False
    assert empty_body["readiness"]["readiness_indicator"] is None
    assert "empty_state_message" in empty_body

    # 2. Seed authentic PostgreSQL records for Student A
    subj = StudentSubject(user_id=uid, code="CS901", name="Distributed Systems", credits=4)
    db.add(subj)
    db.flush()
    unit = SubjectUnit(user_id=uid, subject_id=subj.id, unit_number=1, title="Consensus", estimated_hours=6.0)
    db.add(unit)
    db.flush()
    topic = SubjectTopic(
        user_id=uid,
        subject_id=subj.id,
        unit_id=unit.id,
        title="Raft Consensus Algorithm",
        difficulty="hard",
        estimated_minutes=90,
        is_completed=False,
    )
    db.add(topic)
    db.flush()

    now_utc = datetime.now(timezone.utc)
    sess = StudySession(
        user_id=uid,
        subject_id=subj.id,
        unit_id=unit.id,
        topic_id=topic.id,
        title="Study Raft",
        scheduled_date=date.today(),
        start_time="17:00",
        end_time="18:00",
        planned_duration_minutes=60,
        actual_duration_minutes=50,
        status="completed",
        confidence_rating=3,
        completed_at=now_utc,
    )
    db.add(sess)

    # Seed TopicAssessmentEvidence showing 2 correct, 3 incorrect
    from app.models.assessment import TopicAssessmentEvidence
    ev_row = TopicAssessmentEvidence(
        user_id=uid,
        subject_id=subj.id,
        unit_id=unit.id,
        topic_id=topic.id,
        topic_label="Raft Consensus Algorithm",
        total_questions_attempted=5,
        correct_count=2,
        incorrect_count=3,
        total_marks_possible=5.0,
        total_marks_earned=2.0,
        accuracy_percent=40.0,
        evidence_status="needs_additional_practice",
        last_assessed_at=now_utc,
    )
    db.add(ev_row)

    deck = FlashcardDeck(user_id=uid, subject_id=subj.id, title="Distributed Flashcards")
    db.add(deck)
    db.flush()
    card = Flashcard(
        deck_id=deck.id,
        user_id=uid,
        subject_id=subj.id,
        topic_id=topic.id,
        front_text="What is a Raft term?",
        back_text="Monotonically increasing logical clock.",
        content_hash=uuid.uuid4().hex,
    )
    db.add(card)
    db.flush()
    db.add(
        FlashcardReview(
            flashcard_id=card.id,
            user_id=uid,
            rating="good",
            previous_interval_days=1,
            new_interval_days=3,
            next_review_date=date.today() + timedelta(days=3),
            reviewed_at=now_utc - timedelta(days=1),
        )
    )
    db.add(
        RevisionSchedule(
            user_id=uid,
            subject_id=subj.id,
            topic_id=topic.id,
            interval_days=1,
            due_date=date.today(),
            status="completed",
            completed_at=now_utc - timedelta(days=1),
        )
    )
    db.commit()

    # 3. Recompute Twin and verify accuracy, retention, snapshots & recommendations
    recomp = client.post("/api/v1/learning-twin/recompute", headers=stu_a["headers"])
    assert recomp.status_code == 200
    body = recomp.json()
    assert body["has_sufficient_history"] is True
    assert body["total_recorded_study_minutes"] >= 50
    assert len(body["topic_states"]) == 1
    ts = body["topic_states"][0]
    assert ts["learning_state_category"] == "Needs Practice"
    assert ts["strength_gap_label"] == "Needs additional practice"
    assert ts["estimated_retention"] is not None
    assert len(body["recommendations"]) >= 1
    assert len(body["snapshots"]) >= 1

    # Calling GET again without data changes should NOT create duplicate recommendations or spam snapshots
    snap_before = db.query(LearningSnapshot).filter(LearningSnapshot.user_id == uid).count()
    rec_before = db.query(LearningRecommendation).filter(LearningRecommendation.user_id == uid).count()
    recomp2 = client.get("/api/v1/learning-twin", headers=stu_a["headers"])
    assert recomp2.status_code == 200
    assert db.query(LearningSnapshot).filter(LearningSnapshot.user_id == uid).count() == snap_before
    assert db.query(LearningRecommendation).filter(LearningRecommendation.user_id == uid).count() == rec_before

    # 4. Recommendation Study Planner integration (suggest_session)
    rec_id = body["recommendations"][0]["id"]
    act_res = client.post(
        f"/api/v1/learning-twin/recommendations/{rec_id}/action?action=suggest_session",
        headers=stu_a["headers"],
    )
    assert act_res.status_code == 200

    # 5. Date-range analytics endpoint
    for rk in ("today", "7d", "30d", "term"):
        an_res = client.get(f"/api/v1/learning-twin/analytics?range_key={rk}", headers=stu_a["headers"])
        assert an_res.status_code == 200
        an_json = an_res.json()
        assert "daily_planned_vs_actual_series" in an_json
        assert "consistency_calendar_30d" in an_json
        assert len(an_json["consistency_calendar_30d"]) == 30

    # 6. What-If simulation does NOT mutate live schedule until applied
    before_setting = db.execute(
        select(StudentAvailabilitySetting).where(StudentAvailabilitySetting.user_id == uid)
    ).scalar_one()
    orig_hours = before_setting.daily_hours_limit

    sim_res = client.post(
        "/api/v1/learning-twin/what-if",
        json={"hypothetical_daily_hours": 6.5, "days_horizon": 7, "extra_subject_hours": 2.0},
        headers=stu_a["headers"],
    )
    assert sim_res.status_code == 201
    sim_id = sim_res.json()["id"]
    assert sim_res.json()["is_applied"] is False
    db.refresh(before_setting)
    assert before_setting.daily_hours_limit == orig_hours

    apply_res = client.post(f"/api/v1/learning-twin/what-if/{sim_id}/apply", headers=stu_a["headers"])
    assert apply_res.status_code == 200
    assert apply_res.json()["is_applied"] is True
    db.refresh(before_setting)
    assert before_setting.daily_hours_limit == 6.5

    # 7. PDF Export + Cross-student isolation check
    exp_res = client.post("/api/v1/learning-twin/export/pdf?report_type=comprehensive&range_key=30d", headers=stu_a["headers"])
    assert exp_res.status_code == 201
    exp_id = exp_res.json()["export_id"]
    dl_a = client.get(f"/api/v1/learning-twin/exports/{exp_id}/download", headers=stu_a["headers"])
    assert dl_a.status_code == 200
    assert dl_a.headers["content-type"].startswith("application/pdf")

    # Student B gets 404 on Student A's export, subject, and topic!
    assert client.get(f"/api/v1/learning-twin/exports/{exp_id}/download", headers=stu_b["headers"]).status_code == 404
    assert client.get(f"/api/v1/learning-twin/subjects/{subj.id}", headers=stu_b["headers"]).status_code == 404
    assert client.get(f"/api/v1/learning-twin/topics/{topic.id}", headers=stu_b["headers"]).status_code == 404


def test_08_privacy_opt_out_langgraph_and_admin_monitoring(db: Session, client: TestClient):
    stu = _register_and_login(client, "student", db=db)
    adm = _register_and_login(client, "admin", db=db)

    # Opt out of AI personalization in StudentProfile
    prof = db.execute(select(StudentProfile).where(StudentProfile.user_id == stu["user_id"])).scalar_one()
    prof.privacy_preferences = {**(prof.privacy_preferences or {}), "use_personal_context_in_tutor": False}
    db.commit()

    # Calling narrative endpoint MUST respect opt-out without calling Gemini
    with patch("app.agents.llm_factory.get_chat_llm") as mock_llm:
        narr_res = client.post("/api/v1/learning-twin/narrative", headers=stu["headers"])
        assert narr_res.status_code == 200
        assert narr_res.json().get("privacy_blocked") is True
        mock_llm.assert_not_called()

    # Re-enable and verify mocked Gemini prose explanation succeeds
    prof.privacy_preferences = {**(prof.privacy_preferences or {}), "use_personal_context_in_tutor": True}
    db.commit()

    # Seed 1 study log so twin has history
    db.add(
        FocusTimerLog(
            user_id=stu["user_id"],
            mode="pomodoro",
            planned_minutes=25,
            actual_seconds=1200,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=25),
            ended_at=datetime.now(timezone.utc),
            status="completed",
            client_session_uuid=uuid.uuid4().hex,
        )
    )
    db.commit()

    fake_llm = MagicMock()
    fake_llm.invoke.return_value = MagicMock(content="Consistent progress observed across your recent 20-minute focus session.")
    with patch("app.agents.llm_factory.get_chat_llm", return_value=fake_llm):
        narr_ok = client.post("/api/v1/learning-twin/narrative", headers=stu["headers"])
        assert narr_ok.status_code == 200
        assert narr_ok.json()["generated"] is True

    # LangGraph 'learning_twin' workflow executes cleanly
    wf_res = client.post(
        "/api/v1/workflows/start",
        json={"workflow_type": "learning_twin", "request_text": "Update my digital learning twin and study plan."},
        headers=stu["headers"],
    )
    assert wf_res.status_code == 201
    wf_body = wf_res.json()
    assert wf_body["workflow_type"] == "learning_twin"
    assert wf_body["final_result"]["learning_twin"] is not None

    # Admin RBAC check for Phase 9 operational monitoring
    assert client.get("/api/v1/admin/learning-twin-monitoring", headers=stu["headers"]).status_code == 403
    adm_res = client.get("/api/v1/admin/learning-twin-monitoring", headers=adm["headers"])
    assert adm_res.status_code == 200
    adm_json = adm_res.json()
    assert adm_json["total_student_twins"] >= 1
    assert adm_json["related_workflow_executions"] >= 1
