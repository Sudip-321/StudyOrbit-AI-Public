"""
Digital Learning Twin & Personalized Academic Intelligence Service for StudyOrbit AI (Phase 9).

Coordinates:
- Evidence synchronization & incremental TopicLearningState persistence
- Subject profiles, unit/topic drilldowns, and evidence source attribution
- Deduplicated actionable recommendations & Study Planner approval integration
- Date-range Learning Analytics aggregations & chart datasets (timezone-aware)
- Isolated What-If capacity & workload simulations
- Real A4 PDF Learning Twin report generation reusing StudyOrbitPDF
- Privacy-gated optional Gemini explanation
- Aggregate Admin operational telemetry (zero student PII)
"""

from __future__ import annotations

import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import SubjectTopic, SubjectUnit
from app.models.assessment import (
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentRevisionRecommendation,
    AttemptAnswer,
    TopicAssessmentEvidence,
    VivaSession,
    VivaTurn,
)
from app.models.learning import AcademicExportRecord, Flashcard, FlashcardReview
from app.models.learning_twin import (
    AcademicLearningEvent,
    LearningRecommendation,
    LearningSnapshot,
    LearningTwinJobRun,
    StudentLearningTwin,
    TopicLearningState,
    WhatIfSimulation,
)
from app.models.scheduling import (
    Examination,
    FocusTimerLog,
    ReschedulingProposal,
    RevisionSchedule,
    StudySession,
)
from app.models.study_plan import StudyPlan
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.workflow import AIWorkflow
from app.schemas.learning_twin import (
    AdminLearningTwinMonitoring,
    LearningAnalyticsResponse,
    LearningEventRead,
    LearningRecommendationRead,
    LearningSnapshotRead,
    StudentLearningTwinResponse,
    SubjectLearningProfileRead,
    TopicLearningStateRead,
    UnitLearningProfileRead,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)
from app.services.availability_service import availability_service
from app.services.export_service import (
    EXPORT_BASE_DIR,
    StudyOrbitPDF,
    _find_unicode_font_path,
    _render_markdown_to_plain_sections,
)
from app.services.learning_evidence_service import (
    ALGORITHM_VERSION,
    learning_evidence_service,
)
from app.services.learning_metrics_engine import (
    compute_exam_readiness,
    compute_retention_estimate,
    compute_study_consistency,
    compute_topic_mastery_and_gap,
    compute_workload_analysis,
)

logger = get_logger("studyorbit.services.learning_twin")


def _to_local_date(dt: Optional[datetime], tz_name: str) -> Optional[date]:
    if dt is None:
        return None
    aware = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    try:
        tz = ZoneInfo(tz_name or "Asia/Kolkata")
        return aware.astimezone(tz).date()
    except Exception:
        return aware.date()


class LearningTwinService:
    """Core orchestration service for Student Digital Learning Twin & Analytics."""

    def _log_job_run(
        self,
        db: Session,
        *,
        operation_type: str,
        status_str: str,
        duration_ms: int,
        events_processed: int = 0,
        error_category: Optional[str] = None,
    ) -> None:
        try:
            db.add(
                LearningTwinJobRun(
                    operation_type=operation_type,
                    status=status_str,
                    duration_ms=max(0, duration_ms),
                    events_processed=events_processed,
                    error_category=error_category,
                )
            )
            db.commit()
        except Exception:
            db.rollback()

    def _check_privacy(self, db: Session, user_id: int) -> Tuple[bool, bool, Optional[StudentProfile]]:
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()
        prefs = (profile.privacy_preferences if profile else {}) or {}
        save_analytics = bool(prefs.get("save_study_analytics", True))
        use_ai_personal = bool(prefs.get("use_personal_context_in_tutor", True))
        return save_analytics, use_ai_personal, profile

    def recompute_twin(
        self, db: Session, user_id: int, trigger_event: str = "manual_sync"
    ) -> StudentLearningTwinResponse:
        """
        Synchronizes genuine database evidence, runs deterministic mastery/retention/readiness/workload
        calculations, updates StudentLearningTwin & TopicLearningState rows, captures meaningful snapshots,
        and generates deduplicated recommendations.
        """
        t0 = time.perf_counter()
        events_inserted = 0
        try:
            save_analytics, use_ai_personal, profile = self._check_privacy(db, user_id)
            events_inserted = learning_evidence_service.sync_existing_records_to_events(db, user_id)

            setting = availability_service.get_or_create_settings(db, user_id)
            tz_name = setting.timezone or "Asia/Kolkata"
            today_local = availability_service.get_student_today(setting)
            now_utc = datetime.now(timezone.utc)

            subjects = db.execute(
                select(StudentSubject)
                .where(StudentSubject.user_id == user_id)
                .options(joinedload(StudentSubject.units))
                .order_by(StudentSubject.id.asc())
            ).unique().scalars().all()

            topics = db.execute(
                select(SubjectTopic).where(SubjectTopic.user_id == user_id).order_by(SubjectTopic.order_index.asc())
            ).scalars().all()

            exams = db.execute(
                select(Examination)
                .where(Examination.user_id == user_id, Examination.is_completed.is_(False))
                .order_by(Examination.exam_date.asc().nulls_last())
            ).scalars().all()

            sessions = db.execute(
                select(StudySession).where(StudySession.user_id == user_id)
            ).scalars().all()

            standalone_timers = db.execute(
                select(FocusTimerLog).where(
                    FocusTimerLog.user_id == user_id,
                    FocusTimerLog.session_id.is_(None),
                    FocusTimerLog.actual_seconds > 0,
                )
            ).scalars().all()

            attempts = db.execute(
                select(AssessmentAttempt)
                .where(
                    AssessmentAttempt.user_id == user_id,
                    AssessmentAttempt.status.in_(["submitted", "completed", "evaluated", "expired"]),
                )
                .options(selectinload(AssessmentAttempt.answers), joinedload(AssessmentAttempt.assessment))
            ).unique().scalars().all()

            vivas = db.execute(
                select(VivaSession)
                .where(VivaSession.user_id == user_id)
                .options(selectinload(VivaSession.turns))
            ).unique().scalars().all()

            flashcards = db.execute(
                select(Flashcard).where(Flashcard.user_id == user_id)
            ).scalars().all()
            flashcard_map = {c.id: c for c in flashcards}

            reviews = db.execute(
                select(FlashcardReview).where(FlashcardReview.user_id == user_id)
            ).scalars().all()

            revisions = db.execute(
                select(RevisionSchedule).where(RevisionSchedule.user_id == user_id)
            ).scalars().all()

            # Load existing assessment questions for topic attribution
            q_ids: List[int] = []
            for att in attempts:
                for ans in att.answers:
                    q_ids.append(ans.question_id)
            q_map: Dict[int, AssessmentQuestion] = {}
            if q_ids:
                q_rows = db.execute(
                    select(AssessmentQuestion).where(AssessmentQuestion.id.in_(set(q_ids)))
                ).scalars().all()
                q_map = {q.id: q for q in q_rows}

            # Topic assessment evidence fallback map
            ev_rows = db.execute(
                select(TopicAssessmentEvidence).where(TopicAssessmentEvidence.user_id == user_id)
            ).scalars().all()
            ev_by_topic = {e.topic_id: e for e in ev_rows if e.topic_id}

            # Nearest upcoming exam per subject and overall
            nearest_exam_by_subj: Dict[int, Examination] = {}
            nearest_exam_days: Optional[int] = None
            for ex in exams:
                if ex.exam_date and ex.exam_date >= today_local:
                    if ex.subject_id not in nearest_exam_by_subj:
                        nearest_exam_by_subj[ex.subject_id] = ex
                    delta_d = (ex.exam_date - today_local).days
                    if nearest_exam_days is None or delta_d < nearest_exam_days:
                        nearest_exam_days = delta_d

            # Build daily activity + study minutes map (timezone-aware, no double counting!)
            active_dates_local: set[date] = set()
            daily_minutes: Dict[date, int] = {}

            def add_minutes(d_local: Optional[date], mins: int) -> None:
                if not d_local or mins <= 0:
                    return
                daily_minutes[d_local] = daily_minutes.get(d_local, 0) + mins
                if daily_minutes[d_local] >= 10:
                    active_dates_local.add(d_local)

            total_recorded_minutes = 0
            minutes_by_topic: Dict[int, int] = {}
            minutes_by_subject: Dict[int, int] = {}
            confidence_by_topic: Dict[int, List[int]] = {}
            last_act_by_topic: Dict[int, datetime] = {}

            for s in sessions:
                act_m = int(s.actual_duration_minutes or 0)
                if act_m > 0:
                    total_recorded_minutes += act_m
                    d_loc = _to_local_date(s.completed_at or s.started_at, tz_name) or s.scheduled_date
                    add_minutes(d_loc, act_m)
                    if s.topic_id:
                        minutes_by_topic[s.topic_id] = minutes_by_topic.get(s.topic_id, 0) + act_m
                        dt_ref = s.completed_at or s.started_at or s.updated_at
                        if dt_ref and (s.topic_id not in last_act_by_topic or dt_ref > last_act_by_topic[s.topic_id]):
                            last_act_by_topic[s.topic_id] = dt_ref
                    if s.subject_id:
                        minutes_by_subject[s.subject_id] = minutes_by_subject.get(s.subject_id, 0) + act_m
                if s.confidence_rating is not None and s.topic_id:
                    confidence_by_topic.setdefault(s.topic_id, []).append(int(s.confidence_rating))

            for ft in standalone_timers:
                mins = round((ft.actual_seconds or 0) / 60.0)
                if mins > 0:
                    total_recorded_minutes += mins
                    d_loc = _to_local_date(ft.ended_at or ft.started_at, tz_name)
                    add_minutes(d_loc, mins)
                    if ft.topic_id:
                        minutes_by_topic[ft.topic_id] = minutes_by_topic.get(ft.topic_id, 0) + mins
                    if ft.subject_id:
                        minutes_by_subject[ft.subject_id] = minutes_by_subject.get(ft.subject_id, 0) + mins

            # Assessment aggregation by topic & overall objective avg
            obj_marks_earned = 0.0
            obj_marks_max = 0.0
            topic_q_stats: Dict[int, Dict[str, Any]] = {}

            for att in attempts:
                d_loc = _to_local_date(att.submitted_at or att.started_at, tz_name)
                if d_loc:
                    active_dates_local.add(d_loc)
                for ans in att.answers:
                    if ans.scoring_status == "auto_scored":
                        obj_marks_earned += float(ans.awarded_marks or 0.0)
                        obj_marks_max += float(ans.max_marks or 1.0)
                    q = q_map.get(ans.question_id)
                    if not q or not q.topic_id or ans.scoring_status in ("unanswered", "pending_ai", "ai_failed"):
                        continue
                    tb = topic_q_stats.setdefault(
                        q.topic_id,
                        {
                            "attempts": set(),
                            "question_ids": set(),
                            "correct": 0,
                            "incorrect": 0,
                            "earned": 0.0,
                            "possible": 0.0,
                            "last_at": None,
                            "refs": [],
                        },
                    )
                    tb["attempts"].add(att.id)
                    tb["question_ids"].add(q.question_bank_item_id or q.id)
                    if ans.is_correct is True:
                        tb["correct"] += 1
                    elif ans.is_correct is False:
                        tb["incorrect"] += 1
                    tb["earned"] += float(ans.awarded_marks or 0.0)
                    tb["possible"] += float(ans.max_marks or 1.0)
                    att_dt = att.submitted_at or att.started_at
                    if att_dt and (tb["last_at"] is None or att_dt > tb["last_at"]):
                        tb["last_at"] = att_dt
                    if len(tb["refs"]) < 5:
                        tb["refs"].append({"type": "assessment_attempt", "id": att.id, "label": f"Assessment #{att.assessment_id}"})

            objective_avg_pct = (
                round((obj_marks_earned / obj_marks_max) * 100.0, 1) if obj_marks_max > 0 else None
            )

            # Viva aggregation (AI-estimated subjective clearly separated!)
            viva_scores_all: List[float] = []
            viva_by_topic: Dict[int, Dict[str, Any]] = {}
            completed_vivas_count = 0
            for vs in vivas:
                if vs.status == "completed":
                    completed_vivas_count += 1
                    d_loc = _to_local_date(vs.completed_at or vs.created_at, tz_name)
                    if d_loc:
                        active_dates_local.add(d_loc)
                    if vs.max_score > 0:
                        pct = round((vs.overall_ai_estimated_score / vs.max_score) * 100.0, 1)
                        viva_scores_all.append(pct)
                eval_turns = [t for t in vs.turns if t.evaluation_status == "evaluated"]
                if vs.topic_id and eval_turns:
                    vb = viva_by_topic.setdefault(vs.topic_id, {"turns": 0, "earned": 0.0, "max_m": 0.0, "last_at": None, "refs": []})
                    vb["turns"] += len(eval_turns)
                    vb["earned"] += sum(float(t.ai_estimated_marks or 0.0) for t in eval_turns)
                    vb["max_m"] += sum(float(t.max_marks or 1.0) for t in eval_turns)
                    v_dt = vs.completed_at or vs.updated_at or vs.created_at
                    if v_dt and (vb["last_at"] is None or v_dt > vb["last_at"]):
                        vb["last_at"] = v_dt
                    if len(vb["refs"]) < 3:
                        vb["refs"].append({"type": "viva_session", "id": vs.id, "label": vs.title[:50]})

            viva_avg_pct = round(sum(viva_scores_all) / len(viva_scores_all), 1) if viva_scores_all else None

            # Flashcard reviews by topic
            fc_by_topic: Dict[int, Dict[str, Any]] = {}
            for rev in reviews:
                d_loc = _to_local_date(rev.reviewed_at, tz_name)
                if d_loc:
                    active_dates_local.add(d_loc)
                card = flashcard_map.get(rev.flashcard_id)
                if card and card.topic_id:
                    fb = fc_by_topic.setdefault(card.topic_id, {"count": 0, "positive": 0, "last_at": None})
                    fb["count"] += 1
                    if rev.rating in ("good", "easy"):
                        fb["positive"] += 1
                    if rev.reviewed_at and (fb["last_at"] is None or rev.reviewed_at > fb["last_at"]):
                        fb["last_at"] = rev.reviewed_at

            # Revisions by topic
            rev_by_topic: Dict[int, Dict[str, Any]] = {}
            completed_revisions_count = 0
            due_revisions_count = 0
            pending_revisions_list: List[RevisionSchedule] = []
            for r in revisions:
                if r.status == "completed":
                    completed_revisions_count += 1
                    d_loc = _to_local_date(r.completed_at, tz_name)
                    if d_loc:
                        active_dates_local.add(d_loc)
                    rb = rev_by_topic.setdefault(r.topic_id, {"completed": 0, "last_at": None})
                    rb["completed"] += 1
                    if r.completed_at and (rb["last_at"] is None or r.completed_at > rb["last_at"]):
                        rb["last_at"] = r.completed_at
                elif r.status in ("due", "scheduled"):
                    if r.due_date <= today_local or r.status == "due":
                        due_revisions_count += 1
                    pending_revisions_list.append(r)

            # Upsert TopicLearningState for each confirmed SubjectTopic
            subj_map = {s.id: s for s in subjects}
            unit_map: Dict[int, SubjectUnit] = {}
            for s in subjects:
                for u in s.units:
                    unit_map[u.id] = u

            existing_states = {
                row.topic_id: row
                for row in db.execute(
                    select(TopicLearningState).where(TopicLearningState.user_id == user_id)
                ).scalars().all()
            }

            topic_states_reads: List[TopicLearningStateRead] = []
            topics_completed_cnt = sum(1 for t in topics if t.is_completed)
            pending_syllabus_minutes = sum(int(t.estimated_minutes or 60) for t in topics if not t.is_completed)

            for tp in topics:
                q_stat = topic_q_stats.get(tp.id)
                ev_fallback = ev_by_topic.get(tp.id)
                fc_stat = fc_by_topic.get(tp.id)
                rv_stat = rev_by_topic.get(tp.id)
                vv_stat = viva_by_topic.get(tp.id)
                conf_vals = confidence_by_topic.get(tp.id, [])
                conf_rating = round(sum(conf_vals) / len(conf_vals), 2) if conf_vals else None

                attempts_cnt = len(q_stat["attempts"]) if q_stat else (1 if ev_fallback and ev_fallback.total_questions_attempted > 0 else 0)
                distinct_q = len(q_stat["question_ids"]) if q_stat else (ev_fallback.total_questions_attempted if ev_fallback else 0)
                obj_corr = q_stat["correct"] if q_stat else (ev_fallback.correct_count if ev_fallback else 0)
                obj_inc = q_stat["incorrect"] if q_stat else (ev_fallback.incorrect_count if ev_fallback else 0)
                obj_acc: Optional[float] = None
                if q_stat and q_stat["possible"] > 0:
                    obj_acc = round((q_stat["earned"] / q_stat["possible"]) * 100.0, 1)
                elif ev_fallback and ev_fallback.total_questions_attempted > 0:
                    obj_acc = round(ev_fallback.accuracy_percent, 1)

                fc_cnt = fc_stat["count"] if fc_stat else 0
                fc_recall = round((fc_stat["positive"] / fc_cnt) * 100.0, 1) if fc_cnt > 0 else None
                rev_cnt = rv_stat["completed"] if rv_stat else 0
                viva_turns_cnt = vv_stat["turns"] if vv_stat else 0
                viva_score = (
                    round((vv_stat["earned"] / vv_stat["max_m"]) * 100.0, 1)
                    if vv_stat and vv_stat["max_m"] > 0
                    else None
                )

                study_mins = minutes_by_topic.get(tp.id, 0)
                candidates_dt = [
                    x
                    for x in [
                        q_stat["last_at"] if q_stat else (ev_fallback.last_assessed_at if ev_fallback else None),
                        fc_stat["last_at"] if fc_stat else None,
                        rv_stat["last_at"] if rv_stat else None,
                        vv_stat["last_at"] if vv_stat else None,
                        last_act_by_topic.get(tp.id),
                        tp.completed_at,
                    ]
                    if x is not None
                ]
                last_activity_at = max(candidates_dt) if candidates_dt else None

                reviewed_dt_candidates = [
                    x
                    for x in [
                        fc_stat["last_at"] if fc_stat else None,
                        rv_stat["last_at"] if rv_stat else None,
                        q_stat["last_at"] if q_stat else (ev_fallback.last_assessed_at if ev_fallback else None),
                    ]
                    if x is not None
                ]
                last_reviewed_at = max(reviewed_dt_candidates) if reviewed_dt_candidates else None

                nearest_ex = nearest_exam_by_subj.get(tp.subject_id)
                ret_info = compute_retention_estimate(
                    last_reviewed_at=last_reviewed_at,
                    flashcard_reviews=fc_cnt,
                    flashcard_recall_rate_percent=fc_recall,
                    revisions_completed=rev_cnt,
                    objective_accuracy_percent=obj_acc,
                    assessment_attempts=attempts_cnt,
                    nearest_exam_date=nearest_ex.exam_date if nearest_ex else None,
                    today_local=today_local,
                    now=now_utc,
                )

                mastery_info = compute_topic_mastery_and_gap(
                    topic_difficulty=tp.difficulty,
                    topic_is_completed=tp.is_completed,
                    completed_study_minutes=study_mins,
                    distinct_questions=distinct_q,
                    assessment_attempts=attempts_cnt,
                    objective_correct=obj_corr,
                    objective_incorrect=obj_inc,
                    objective_accuracy_percent=obj_acc,
                    flashcard_reviews=fc_cnt,
                    flashcard_recall_rate_percent=fc_recall,
                    revisions_completed=rev_cnt,
                    viva_turns=viva_turns_cnt,
                    subjective_viva_score_percent=viva_score,
                    student_confidence_rating=conf_rating,
                    last_activity_at=last_activity_at,
                    estimated_retention=ret_info["estimated_retention"],
                    now=now_utc,
                )

                refs: List[Dict[str, Any]] = []
                if q_stat:
                    refs.extend(q_stat["refs"])
                if vv_stat:
                    refs.extend(vv_stat["refs"])
                if fc_cnt > 0:
                    refs.append({"type": "flashcard_reviews", "id": tp.id, "label": f"{fc_cnt} flashcard review(s)"})
                if rev_cnt > 0:
                    refs.append({"type": "revisions", "id": tp.id, "label": f"{rev_cnt} revision(s) completed"})
                if study_mins > 0:
                    refs.append({"type": "study_time", "id": tp.id, "label": f"{study_mins} study min(s)"})

                ev_count = distinct_q + fc_cnt + rev_cnt + viva_turns_cnt + (1 if study_mins > 0 else 0)

                row = existing_states.get(tp.id)
                if not row:
                    row = TopicLearningState(
                        user_id=user_id,
                        subject_id=tp.subject_id,
                        unit_id=tp.unit_id,
                        topic_id=tp.id,
                    )
                    db.add(row)
                row.subject_id = tp.subject_id
                row.unit_id = tp.unit_id
                row.learning_evidence_count = ev_count
                row.completed_study_minutes = study_mins
                row.assessment_attempts_count = attempts_cnt
                row.distinct_questions_count = distinct_q
                row.objective_accuracy_percent = obj_acc
                row.subjective_viva_score_percent = viva_score
                row.flashcard_reviews_count = fc_cnt
                row.flashcard_recall_rate_percent = fc_recall
                row.revisions_completed_count = rev_cnt
                row.student_confidence_rating = conf_rating
                row.last_reviewed_at = last_reviewed_at
                row.last_activity_at = last_activity_at
                row.estimated_mastery_percent = mastery_info["estimated_mastery_percent"]
                row.learning_state_category = mastery_info["learning_state_category"]
                row.evidence_confidence_level = mastery_info["evidence_confidence_level"]
                row.evidence_confidence_reason = mastery_info["evidence_confidence_reason"]
                row.strength_gap_label = mastery_info["strength_gap_label"]
                row.strength_gap_explanation = mastery_info["strength_gap_explanation"]
                row.estimated_retention = ret_info["estimated_retention"]
                row.memory_stability_days = ret_info["memory_stability_days"]
                row.recommended_next_revision = ret_info["recommended_next_revision"]
                row.source_references_json = refs[:8]
                row.algorithm_version = ALGORITHM_VERSION

                subj = subj_map.get(tp.subject_id)
                unit = unit_map.get(tp.unit_id) if tp.unit_id else None
                topic_states_reads.append(
                    TopicLearningStateRead(
                        topic_id=tp.id,
                        subject_id=tp.subject_id,
                        subject_code=subj.code if subj else None,
                        subject_name=subj.name if subj else None,
                        unit_id=tp.unit_id,
                        unit_title=unit.title if unit else None,
                        topic_title=tp.title,
                        difficulty=tp.difficulty,
                        is_completed=tp.is_completed,
                        learning_evidence_count=ev_count,
                        completed_study_minutes=study_mins,
                        assessment_attempts_count=attempts_cnt,
                        distinct_questions_count=distinct_q,
                        objective_accuracy_percent=obj_acc,
                        subjective_viva_score_percent=viva_score,
                        flashcard_reviews_count=fc_cnt,
                        flashcard_recall_rate_percent=fc_recall,
                        revisions_completed_count=rev_cnt,
                        student_confidence_rating=conf_rating,
                        last_reviewed_at=last_reviewed_at,
                        last_activity_at=last_activity_at,
                        estimated_mastery_percent=mastery_info["estimated_mastery_percent"],
                        learning_state_category=mastery_info["learning_state_category"],
                        evidence_confidence_level=mastery_info["evidence_confidence_level"],
                        evidence_confidence_reason=mastery_info["evidence_confidence_reason"],
                        strength_gap_label=mastery_info["strength_gap_label"],
                        strength_gap_explanation=mastery_info["strength_gap_explanation"],
                        estimated_retention=ret_info["estimated_retention"],
                        memory_stability_days=ret_info["memory_stability_days"],
                        recommended_next_revision=ret_info["recommended_next_revision"],
                        source_references=refs[:8],
                        algorithm_version=ALGORITHM_VERSION,
                    )
                )

            # Consistency & Streaks
            consistency = compute_study_consistency(
                active_dates_local=active_dates_local,
                daily_minutes_by_date=daily_minutes,
                today_local=today_local,
                rest_days=list(setting.rest_days or []),
                daily_target_hours=float(setting.daily_hours_limit or 4.0),
            )

            # Workload Analysis & Active Plan unscheduled workload
            active_plan = db.execute(
                select(StudyPlan)
                .where(StudyPlan.user_id == user_id, StudyPlan.is_active_plan.is_(True))
                .order_by(StudyPlan.updated_at.desc())
            ).scalars().first()
            unsched_mins = int(active_plan.unscheduled_workload_minutes) if active_plan else 0

            horizon_end = today_local + timedelta(days=6)
            scheduled_7d_mins = sum(
                int(s.planned_duration_minutes or 0)
                for s in sessions
                if today_local <= s.scheduled_date <= horizon_end and s.status in ("scheduled", "in_progress")
            )
            recorded_7d_mins = sum(
                m for d_k, m in daily_minutes.items() if today_local - timedelta(days=6) <= d_k <= today_local
            )

            # Compute weekly free hours respecting rest days
            non_rest_count = sum(
                1
                for i in range(7)
                if (today_local + timedelta(days=i)).strftime("%A").lower()
                not in {r.lower() for r in (setting.rest_days or [])}
            )
            available_7d_hours = round(float(setting.daily_hours_limit or 4.0) * max(1, non_rest_count), 1)
            pending_rev_hours = round((len(pending_revisions_list) * 30.0) / 60.0, 1)
            pending_syl_hours = round(pending_syllabus_minutes / 60.0, 1)

            workload = compute_workload_analysis(
                pending_syllabus_hours=pending_syl_hours,
                pending_revision_hours=pending_rev_hours,
                scheduled_study_hours_7d=round(scheduled_7d_mins / 60.0, 1),
                available_hours_7d=available_7d_hours,
                recorded_study_hours_7d=round(recorded_7d_mins / 60.0, 1),
                unscheduled_minutes=unsched_mins,
                upcoming_exams_7d_or_14d=sum(
                    1 for ex in exams if ex.exam_date and 0 <= (ex.exam_date - today_local).days <= 14
                ),
            )

            available_before_exam: Optional[float] = None
            if nearest_exam_days is not None:
                available_before_exam = round(
                    max(1, nearest_exam_days) * float(setting.daily_hours_limit or 4.0) * (non_rest_count / 7.0),
                    1,
                )
            else:
                available_before_exam = available_7d_hours

            readiness = compute_exam_readiness(
                total_topics=len(topics),
                completed_topics=topics_completed_cnt,
                completed_attempts=len(attempts),
                objective_avg_percent=objective_avg_pct,
                viva_avg_percent=viva_avg_pct,
                total_revisions=len(revisions),
                completed_revisions=completed_revisions_count,
                due_or_overdue_revisions=due_revisions_count,
                pending_workload_hours=round(pending_syl_hours + pending_rev_hours, 1),
                available_hours_before_exam=available_before_exam,
                nearest_exam_days=nearest_exam_days,
            )

            total_evidence = (
                sum(ts.learning_evidence_count for ts in topic_states_reads)
                + len(attempts)
                + completed_vivas_count
                + len(reviews)
                + completed_revisions_count
            )

            # Upsert StudentLearningTwin
            twin = db.execute(
                select(StudentLearningTwin).where(StudentLearningTwin.user_id == user_id)
            ).scalar_one_or_none()
            if not twin:
                twin = StudentLearningTwin(user_id=user_id)
                db.add(twin)

            twin.algorithm_version = ALGORITHM_VERSION
            twin.last_recomputed_at = now_utc
            twin.last_event_at = max(
                (ts.last_activity_at for ts in topic_states_reads if ts.last_activity_at),
                default=None,
            )
            twin.evidence_count = total_evidence
            twin.total_recorded_study_minutes = total_recorded_minutes
            twin.total_assessment_attempts = len(attempts)
            twin.total_viva_sessions = completed_vivas_count
            twin.total_flashcard_reviews = len(reviews)
            twin.total_completed_revisions = completed_revisions_count
            twin.current_streak_days = consistency["current_streak_days"]
            twin.longest_streak_days = consistency["longest_streak_days"]
            twin.active_study_days_30d = consistency["active_study_days_30d"]
            twin.daily_target_completion_rate = consistency["daily_target_completion_rate"]
            twin.weekly_target_completion_rate = consistency["weekly_target_completion_rate"]
            twin.overall_readiness_indicator = readiness["readiness_indicator"]
            twin.readiness_status = readiness["readiness_status"]
            twin.readiness_factors_json = readiness
            twin.workload_summary_json = workload
            twin.profile_summary_json = {
                "total_subjects": len(subjects),
                "total_topics": len(topics),
                "completed_topics": topics_completed_cnt,
                "objective_average_percent": objective_avg_pct,
                "viva_average_percent": viva_avg_pct,
            }

            db.flush()

            # Build Subject Learning Profiles
            subject_profiles = self._build_subject_profiles(
                subjects=subjects,
                topic_reads=topic_states_reads,
                minutes_by_subject=minutes_by_subject,
                nearest_exam_by_subj=nearest_exam_by_subj,
                pending_revisions=pending_revisions_list,
                today_local=today_local,
            )

            # Generate & sync deduplicated personalized recommendations
            recs = self._sync_recommendations(
                db=db,
                user_id=user_id,
                topic_reads=topic_states_reads,
                subject_profiles=subject_profiles,
                workload=workload,
                pending_revisions=pending_revisions_list,
                today_local=today_local,
                nearest_exam_by_subj=nearest_exam_by_subj,
            )

            # Meaningful Snapshot creation (only if evidence exists and changed meaningfully)
            if total_evidence > 0 or total_recorded_minutes > 0 or topics_completed_cnt > 0:
                self._maybe_create_snapshot(
                    db=db,
                    user_id=user_id,
                    trigger_event=trigger_event,
                    total_study_minutes=total_recorded_minutes,
                    topics_completed=topics_completed_cnt,
                    total_topics=len(topics),
                    objective_accuracy=objective_avg_pct,
                    readiness_indicator=readiness["readiness_indicator"],
                    due_revisions=due_revisions_count,
                )

            db.commit()
            db.refresh(twin)

            snapshots = list(
                db.execute(
                    select(LearningSnapshot)
                    .where(LearningSnapshot.user_id == user_id)
                    .order_by(LearningSnapshot.snapshot_at.desc())
                    .limit(12)
                ).scalars().all()
            )

            dur_ms = int((time.perf_counter() - t0) * 1000)
            self._log_job_run(
                db,
                operation_type="recompute_twin",
                status_str="completed",
                duration_ms=dur_ms,
                events_processed=events_inserted,
            )

            has_history = (
                total_evidence > 0
                or total_recorded_minutes > 0
                or len(attempts) > 0
                or completed_vivas_count > 0
                or len(reviews) > 0
            )

            retention_topics_with_data = [t for t in topic_states_reads if t.estimated_retention is not None]
            retention_msg = (
                f"Tracking retention estimates for {len(retention_topics_with_data)} topic(s) using R(t) = exp(-t / S)."
                if retention_topics_with_data
                else "Complete revision sessions and flashcard reviews to build your retention insights."
            )

            return StudentLearningTwinResponse(
                algorithm_version=ALGORITHM_VERSION,
                last_updated_at=twin.last_recomputed_at,
                has_sufficient_history=has_history,
                empty_state_message=(
                    None
                    if has_history
                    else "Your learning profile will become more informative as you complete study sessions, quizzes and revision activities."
                ),
                personalization_enabled=save_analytics,
                ai_insights_enabled=use_ai_personal,
                evidence_count=twin.evidence_count,
                total_recorded_study_minutes=twin.total_recorded_study_minutes,
                total_assessment_attempts=twin.total_assessment_attempts,
                total_viva_sessions=twin.total_viva_sessions,
                total_flashcard_reviews=twin.total_flashcard_reviews,
                total_completed_revisions=twin.total_completed_revisions,
                consistency=consistency,
                readiness=readiness,
                workload=workload,
                subject_profiles=subject_profiles,
                topic_states=topic_states_reads,
                due_revisions_count=due_revisions_count,
                retention_summary_message=retention_msg,
                recommendations=[self._rec_to_read(r) for r in recs],
                snapshots=[
                    LearningSnapshotRead(
                        id=sn.id,
                        trigger_event=sn.trigger_event,
                        snapshot_at=sn.snapshot_at,
                        total_study_minutes=sn.total_study_minutes,
                        topics_completed=sn.topics_completed,
                        total_topics=sn.total_topics,
                        objective_accuracy_percent=sn.objective_accuracy_percent,
                        readiness_indicator=sn.readiness_indicator,
                        due_revisions_count=sn.due_revisions_count,
                        state_delta=sn.state_delta_json or {},
                    )
                    for sn in snapshots
                ],
                ai_narrative_explanation=twin.ai_narrative_explanation if use_ai_personal else None,
            )
        except Exception as exc:
            dur_ms = int((time.perf_counter() - t0) * 1000)
            self._log_job_run(
                db,
                operation_type="recompute_twin",
                status_str="failed",
                duration_ms=dur_ms,
                error_category=exc.__class__.__name__,
            )
            raise

    def _build_subject_profiles(
        self,
        *,
        subjects: List[StudentSubject],
        topic_reads: List[TopicLearningStateRead],
        minutes_by_subject: Dict[int, int],
        nearest_exam_by_subj: Dict[int, Examination],
        pending_revisions: List[RevisionSchedule],
        today_local: date,
    ) -> List[SubjectLearningProfileRead]:
        topics_by_subj: Dict[int, List[TopicLearningStateRead]] = {}
        for tr in topic_reads:
            topics_by_subj.setdefault(tr.subject_id, []).append(tr)

        rev_cnt_by_subj: Dict[int, int] = {}
        for r in pending_revisions:
            rev_cnt_by_subj[r.subject_id] = rev_cnt_by_subj.get(r.subject_id, 0) + 1

        profiles: List[SubjectLearningProfileRead] = []
        for s in subjects:
            s_topics = topics_by_subj.get(s.id, [])
            completed_cnt = sum(1 for t in s_topics if t.is_completed)
            pending_cnt = len(s_topics) - completed_cnt
            subj_mins = minutes_by_subject.get(s.id, 0) + sum(
                t.completed_study_minutes for t in s_topics if minutes_by_subject.get(s.id, 0) == 0
            )
            obj_vals = [t.objective_accuracy_percent for t in s_topics if t.objective_accuracy_percent is not None]
            subj_obj_avg = round(sum(obj_vals) / len(obj_vals), 1) if obj_vals else None
            total_attempts = sum(t.assessment_attempts_count for t in s_topics)

            # Determine subject learning state honestly without claiming mastery on missing topic evidence
            if not s_topics or all(t.learning_state_category in ("Not Started", "Insufficient Evidence") for t in s_topics):
                est_state = "Not Started" if all(t.learning_state_category == "Not Started" for t in s_topics) else "Insufficient Evidence"
                conf_level = "Insufficient evidence"
            else:
                evaluable = [t for t in s_topics if t.estimated_mastery_percent is not None]
                if not evaluable:
                    est_state = "Learning"
                    conf_level = "Insufficient evidence"
                else:
                    avg_m = sum(t.estimated_mastery_percent for t in evaluable if t.estimated_mastery_percent is not None) / len(evaluable)
                    if avg_m < 55:
                        est_state = "Needs Practice"
                    elif avg_m >= 75 and len(evaluable) >= 2:
                        est_state = "Strong Performance"
                    else:
                        est_state = "Developing Understanding"

                    conf_ranks = {"Insufficient evidence": 0, "Limited evidence": 1, "Moderate evidence": 2, "Strong evidence": 3}
                    avg_rank = sum(conf_ranks.get(t.evidence_confidence_level, 0) for t in evaluable) / len(evaluable)
                    conf_level = "Strong evidence" if avg_rank >= 2.5 else "Moderate evidence" if avg_rank >= 1.5 else "Limited evidence"

            unit_reads: List[UnitLearningProfileRead] = []
            for u in sorted(s.units, key=lambda x: x.unit_number):
                u_topics = [t for t in s_topics if t.unit_id == u.id]
                unit_reads.append(
                    UnitLearningProfileRead(
                        unit_id=u.id,
                        unit_number=u.unit_number,
                        unit_title=u.title,
                        total_topics=len(u_topics),
                        completed_topics=sum(1 for t in u_topics if t.is_completed),
                        topics=u_topics,
                    )
                )

            ex = nearest_exam_by_subj.get(s.id)
            days_to_ex = (ex.exam_date - today_local).days if ex and ex.exam_date else None

            profiles.append(
                SubjectLearningProfileRead(
                    subject_id=s.id,
                    subject_code=s.code,
                    subject_name=s.name,
                    color=s.color or "#6366F1",
                    total_units=len(s.units),
                    total_topics=len(s_topics),
                    completed_topics=completed_cnt,
                    pending_topics=pending_cnt,
                    recorded_study_minutes=subj_mins,
                    assessment_attempts=total_attempts,
                    objective_accuracy_percent=subj_obj_avg,
                    estimated_learning_state=est_state,
                    pending_revisions_count=rev_cnt_by_subj.get(s.id, 0),
                    upcoming_exam_title=ex.title if ex else None,
                    upcoming_exam_date=ex.exam_date if ex else None,
                    days_to_exam=days_to_ex,
                    evidence_confidence_level=conf_level,
                    units=unit_reads,
                )
            )
        return profiles

    def _sync_recommendations(
        self,
        *,
        db: Session,
        user_id: int,
        topic_reads: List[TopicLearningStateRead],
        subject_profiles: List[SubjectLearningProfileRead],
        workload: Dict[str, Any],
        pending_revisions: List[RevisionSchedule],
        today_local: date,
        nearest_exam_by_subj: Dict[int, Examination],
    ) -> List[LearningRecommendation]:
        """Creates genuine, non-duplicate active recommendations directly from evidence."""
        candidates: List[Dict[str, Any]] = []

        # 1. Topics needing additional practice based on genuine evidence
        for t in topic_reads:
            ex = nearest_exam_by_subj.get(t.subject_id)
            deadline = ex.exam_date if ex else None
            if t.strength_gap_label == "Needs additional practice":
                candidates.append(
                    {
                        "dedup_key": f"practice_topic:{t.topic_id}",
                        "subject_id": t.subject_id,
                        "topic_id": t.topic_id,
                        "title": f"Practice {t.topic_title}",
                        "recommendation_type": "practice_questions",
                        "supporting_evidence": t.strength_gap_explanation,
                        "recommended_action": "Open AI Tutor to clarify core concepts, then solve 5 targeted practice questions.",
                        "action_target": "quiz",
                        "priority": "high",
                        "estimated_duration_minutes": 40,
                        "academic_deadline": deadline,
                    }
                )
            elif t.strength_gap_label == "Revision recommended" or (
                t.estimated_retention is not None and t.estimated_retention < 0.72
            ):
                candidates.append(
                    {
                        "dedup_key": f"revise_retention:{t.topic_id}",
                        "subject_id": t.subject_id,
                        "topic_id": t.topic_id,
                        "title": f"Spaced Review: {t.topic_title}",
                        "recommendation_type": "review_topic",
                        "supporting_evidence": (
                            f"Estimated retention indicator is {round((t.estimated_retention or 0.65) * 100)}% "
                            f"(S = {t.memory_stability_days or 2.5}d heuristic)."
                        ),
                        "recommended_action": "Complete an active recall session or schedule a spaced revision block.",
                        "action_target": "planner",
                        "priority": "medium",
                        "estimated_duration_minutes": 30,
                        "academic_deadline": deadline,
                    }
                )

        # 2. Due flashcards / revisions
        due_revs = [r for r in pending_revisions if r.due_date <= today_local or r.status == "due"]
        if due_revs:
            first_rev = due_revs[0]
            candidates.append(
                {
                    "dedup_key": f"due_revisions:{first_rev.subject_id}",
                    "subject_id": first_rev.subject_id,
                    "topic_id": first_rev.topic_id,
                    "title": f"Complete {len(due_revs)} Due Revision Checkpoint(s)",
                    "recommendation_type": "review_flashcards",
                    "supporting_evidence": f"{len(due_revs)} scheduled spaced repetition checkpoint(s) are due today or earlier.",
                    "recommended_action": "Review due flashcards and mark completed revision items.",
                    "action_target": "flashcards",
                    "priority": "high",
                    "estimated_duration_minutes": min(60, len(due_revs) * 15),
                    "academic_deadline": today_local,
                }
            )

        # 3. Workload capacity warning
        if workload.get("workload_status") == "exceeds_capacity":
            candidates.append(
                {
                    "dedup_key": "workload_rebalance",
                    "subject_id": None,
                    "topic_id": None,
                    "title": "Rebalance Weekly Study Workload",
                    "recommendation_type": "adjust_workload",
                    "supporting_evidence": (
                        f"Scheduled & pending revision demand exceeds weekly study capacity ({workload.get('available_hours_7d')}h)."
                    ),
                    "recommended_action": "Use What-If Planning or adjust daily availability windows in Settings.",
                    "action_target": "planner",
                    "priority": "high",
                    "estimated_duration_minutes": 15,
                    "academic_deadline": None,
                }
            )

        # 4. Upcoming exam with pending syllabus or zero mock exams
        for sp in subject_profiles:
            if sp.days_to_exam is not None and sp.days_to_exam <= 14:
                if sp.pending_topics > 0:
                    candidates.append(
                        {
                            "dedup_key": f"exam_unfinished_units:{sp.subject_id}",
                            "subject_id": sp.subject_id,
                            "topic_id": None,
                            "title": f"Allocate Time for {sp.subject_code} Before Exam",
                            "recommendation_type": "allocate_unit_time",
                            "supporting_evidence": (
                                f"{sp.pending_topics} syllabus topic(s) remain incomplete with {sp.days_to_exam} day(s) until {sp.upcoming_exam_title}."
                            ),
                            "recommended_action": "Schedule focused study blocks and take a timed mock exam or viva practice.",
                            "action_target": "viva" if sp.assessment_attempts > 0 else "mock_exam",
                            "priority": "high",
                            "estimated_duration_minutes": 45,
                            "academic_deadline": sp.upcoming_exam_date,
                        }
                    )

        # Persist cleanly without duplicating existing active/dismissed dedup_keys
        existing = db.execute(
            select(LearningRecommendation).where(LearningRecommendation.user_id == user_id)
        ).scalars().all()
        existing_by_key = {r.dedup_key: r for r in existing}

        for cand in candidates[:12]:
            dkey = cand["dedup_key"]
            cur = existing_by_key.get(dkey)
            if cur:
                if cur.status == "active":
                    cur.title = cand["title"]
                    cur.supporting_evidence = cand["supporting_evidence"]
                    cur.recommended_action = cand["recommended_action"]
                    cur.priority = cand["priority"]
                    cur.estimated_duration_minutes = cand["estimated_duration_minutes"]
                    cur.academic_deadline = cand["academic_deadline"]
            else:
                new_rec = LearningRecommendation(
                    user_id=user_id,
                    subject_id=cand["subject_id"],
                    topic_id=cand["topic_id"],
                    title=cand["title"],
                    recommendation_type=cand["recommendation_type"],
                    supporting_evidence=cand["supporting_evidence"],
                    recommended_action=cand["recommended_action"],
                    action_target=cand["action_target"],
                    priority=cand["priority"],
                    estimated_duration_minutes=cand["estimated_duration_minutes"],
                    academic_deadline=cand["academic_deadline"],
                    status="active",
                    dedup_key=dkey,
                )
                db.add(new_rec)
                existing_by_key[dkey] = new_rec

        db.flush()
        active_recs = db.execute(
            select(LearningRecommendation)
            .where(
                LearningRecommendation.user_id == user_id,
                LearningRecommendation.status == "active",
            )
            .order_by(LearningRecommendation.created_at.desc())
        ).scalars().all()
        return list(active_recs)

    def _rec_to_read(self, r: LearningRecommendation) -> LearningRecommendationRead:
        return LearningRecommendationRead(
            id=r.id,
            subject_id=r.subject_id,
            topic_id=r.topic_id,
            title=r.title,
            recommendation_type=r.recommendation_type,
            supporting_evidence=r.supporting_evidence,
            recommended_action=r.recommended_action,
            action_target=r.action_target,
            priority=r.priority,
            estimated_duration_minutes=r.estimated_duration_minutes,
            academic_deadline=r.academic_deadline,
            status=r.status,
            created_at=r.created_at or datetime.now(timezone.utc),
        )

    def _maybe_create_snapshot(
        self,
        *,
        db: Session,
        user_id: int,
        trigger_event: str,
        total_study_minutes: int,
        topics_completed: int,
        total_topics: int,
        objective_accuracy: Optional[float],
        readiness_indicator: Optional[float],
        due_revisions: int,
    ) -> None:
        last_snap = db.execute(
            select(LearningSnapshot)
            .where(LearningSnapshot.user_id == user_id)
            .order_by(LearningSnapshot.snapshot_at.desc())
            .limit(1)
        ).scalar_one_or_none()

        if last_snap:
            changed = (
                abs(total_study_minutes - last_snap.total_study_minutes) >= 5
                or topics_completed != last_snap.topics_completed
                or total_topics != last_snap.total_topics
                or objective_accuracy != last_snap.objective_accuracy_percent
                or readiness_indicator != last_snap.readiness_indicator
            )
            if not changed:
                return

        delta = {}
        if last_snap:
            delta = {
                "study_minutes_delta": total_study_minutes - last_snap.total_study_minutes,
                "topics_completed_delta": topics_completed - last_snap.topics_completed,
                "accuracy_delta": (
                    round(objective_accuracy - last_snap.objective_accuracy_percent, 1)
                    if objective_accuracy is not None and last_snap.objective_accuracy_percent is not None
                    else None
                ),
                "readiness_delta": (
                    round(readiness_indicator - last_snap.readiness_indicator, 1)
                    if readiness_indicator is not None and last_snap.readiness_indicator is not None
                    else None
                ),
            }

        snap = LearningSnapshot(
            user_id=user_id,
            trigger_event=trigger_event,
            total_study_minutes=total_study_minutes,
            topics_completed=topics_completed,
            total_topics=total_topics,
            objective_accuracy_percent=objective_accuracy,
            readiness_indicator=readiness_indicator,
            due_revisions_count=due_revisions,
            state_delta_json=delta,
            summary_json={"trigger": trigger_event},
        )
        db.add(snap)

    # ------------------------------------------------------------------
    # Analytics Dashboard Data (Date-Range Filterable & Timezone-Aware)
    # ------------------------------------------------------------------

    def get_analytics(
        self,
        db: Session,
        user_id: int,
        range_key: str = "30d",
        start_date_param: Optional[date] = None,
        end_date_param: Optional[date] = None,
    ) -> LearningAnalyticsResponse:
        t0 = time.perf_counter()
        setting = availability_service.get_or_create_settings(db, user_id)
        tz_name = setting.timezone or "Asia/Kolkata"
        today_local = availability_service.get_student_today(setting)

        if range_key == "today":
            s_date, e_date = today_local, today_local
        elif range_key == "7d":
            s_date, e_date = today_local - timedelta(days=6), today_local
        elif range_key == "term":
            s_date, e_date = today_local - timedelta(days=120), today_local
        elif range_key == "custom" and start_date_param and end_date_param:
            s_date = min(start_date_param, end_date_param)
            e_date = max(start_date_param, end_date_param)
        else:
            range_key = "30d"
            s_date, e_date = today_local - timedelta(days=29), today_local

        subjects = db.execute(
            select(StudentSubject).where(StudentSubject.user_id == user_id)
        ).scalars().all()
        subj_map = {s.id: s for s in subjects}

        topics = db.execute(
            select(SubjectTopic).where(SubjectTopic.user_id == user_id)
        ).scalars().all()

        topic_states = db.execute(
            select(TopicLearningState).where(TopicLearningState.user_id == user_id)
        ).scalars().all()
        if not topic_states and topics:
            self.recompute_twin(db, user_id, trigger_event="analytics_sync")
            topic_states = db.execute(
                select(TopicLearningState).where(TopicLearningState.user_id == user_id)
            ).scalars().all()

        sessions = db.execute(
            select(StudySession).where(StudySession.user_id == user_id)
        ).scalars().all()

        standalone_timers = db.execute(
            select(FocusTimerLog).where(
                FocusTimerLog.user_id == user_id,
                FocusTimerLog.session_id.is_(None),
                FocusTimerLog.actual_seconds > 0,
            )
        ).scalars().all()

        attempts = db.execute(
            select(AssessmentAttempt)
            .where(
                AssessmentAttempt.user_id == user_id,
                AssessmentAttempt.status.in_(["submitted", "completed", "evaluated", "expired"]),
            )
            .options(joinedload(AssessmentAttempt.assessment), selectinload(AssessmentAttempt.answers))
            .order_by(AssessmentAttempt.submitted_at.asc().nulls_last())
        ).unique().scalars().all()

        vivas = db.execute(
            select(VivaSession)
            .where(VivaSession.user_id == user_id, VivaSession.status == "completed")
            .order_by(VivaSession.completed_at.asc().nulls_last())
        ).scalars().all()

        reviews = db.execute(
            select(FlashcardReview)
            .where(FlashcardReview.user_id == user_id)
            .order_by(FlashcardReview.reviewed_at.asc())
        ).scalars().all()

        revisions = db.execute(
            select(RevisionSchedule).where(RevisionSchedule.user_id == user_id)
        ).scalars().all()

        # Time breakdowns
        day_buckets: Dict[date, Dict[str, int]] = {}
        subj_study_mins: Dict[Optional[int], int] = {}
        total_range_mins = 0
        daily_today_mins = 0
        weekly_mins = 0
        monthly_mins = 0
        planned_range_mins = 0
        completed_sess_cnt = 0
        missed_sess_cnt = 0
        conf_vals: List[int] = []

        for s in sessions:
            act_m = int(s.actual_duration_minutes or 0)
            plan_m = int(s.planned_duration_minutes or 0)
            s_day = _to_local_date(s.completed_at or s.started_at, tz_name) or s.scheduled_date
            if s.scheduled_date == today_local:
                planned_range_mins += plan_m if s_date == e_date == today_local else 0
            if s_date <= s.scheduled_date <= e_date:
                if s_date != e_date or s.scheduled_date == today_local:
                    planned_range_mins += plan_m
                b = day_buckets.setdefault(s.scheduled_date, {"planned": 0, "actual": 0})
                b["planned"] += plan_m
                if s.status == "completed":
                    completed_sess_cnt += 1
                elif s.status == "missed":
                    missed_sess_cnt += 1
            if act_m > 0:
                if s_day == today_local:
                    daily_today_mins += act_m
                if today_local - timedelta(days=6) <= s_day <= today_local:
                    weekly_mins += act_m
                if today_local - timedelta(days=29) <= s_day <= today_local:
                    monthly_mins += act_m
                if s_date <= s_day <= e_date:
                    total_range_mins += act_m
                    b = day_buckets.setdefault(s_day, {"planned": 0, "actual": 0})
                    b["actual"] += act_m
                    subj_study_mins[s.subject_id] = subj_study_mins.get(s.subject_id, 0) + act_m
            if s.confidence_rating is not None and s_date <= s_day <= e_date:
                conf_vals.append(int(s.confidence_rating))

        for ft in standalone_timers:
            mins = round((ft.actual_seconds or 0) / 60.0)
            if mins <= 0:
                continue
            f_day = _to_local_date(ft.ended_at or ft.started_at, tz_name) or today_local
            if f_day == today_local:
                daily_today_mins += mins
            if today_local - timedelta(days=6) <= f_day <= today_local:
                weekly_mins += mins
            if today_local - timedelta(days=29) <= f_day <= today_local:
                monthly_mins += mins
            if s_date <= f_day <= e_date:
                total_range_mins += mins
                b = day_buckets.setdefault(f_day, {"planned": 0, "actual": 0})
                b["actual"] += mins
                subj_study_mins[ft.subject_id] = subj_study_mins.get(ft.subject_id, 0) + mins

        # Daily series (bounded <= 31 points cleanly aggregated for longer ranges)
        span_days = (e_date - s_date).days + 1
        daily_series: List[Dict[str, Any]] = []
        if span_days <= 31:
            for i in range(span_days):
                cur_d = s_date + timedelta(days=i)
                val = day_buckets.get(cur_d, {"planned": 0, "actual": 0})
                daily_series.append(
                    {
                        "date": cur_d.isoformat(),
                        "label": cur_d.strftime("%b %d"),
                        "planned_minutes": val["planned"],
                        "actual_minutes": val["actual"],
                    }
                )
        else:
            for d_k in sorted(day_buckets.keys()):
                daily_series.append(
                    {
                        "date": d_k.isoformat(),
                        "label": d_k.strftime("%b %d"),
                        "planned_minutes": day_buckets[d_k]["planned"],
                        "actual_minutes": day_buckets[d_k]["actual"],
                    }
                )

        # Subject distribution
        subject_dist = []
        for sid, mins in subj_study_mins.items():
            sub = subj_map.get(sid) if sid else None
            subject_dist.append(
                {
                    "subject_id": sid,
                    "name": f"{sub.code} - {sub.name}" if sub else "General Study",
                    "minutes": mins,
                    "hours": round(mins / 60.0, 2),
                }
            )

        # Separated Scores (Objective quizzes, Mock exams, AI-estimated Viva, Student confidence)
        quiz_pcts: List[float] = []
        mock_pcts: List[float] = []
        assess_trend: List[Dict[str, Any]] = []

        for att in attempts:
            a_day = _to_local_date(att.submitted_at or att.started_at, tz_name) or today_local
            if not (s_date <= a_day <= e_date):
                continue
            pct = (
                round(att.objective_score_percent, 1)
                if att.objective_score_percent is not None
                else (round((att.obtained_marks / att.max_marks) * 100.0, 1) if att.max_marks > 0 else 0.0)
            )
            mode = att.assessment.mode if att.assessment else "practice"
            if mode in ("mock_exam", "paper"):
                mock_pcts.append(pct)
            else:
                quiz_pcts.append(pct)
            assess_trend.append(
                {
                    "date": a_day.isoformat(),
                    "label": a_day.strftime("%b %d"),
                    "title": att.assessment.title if att.assessment else f"Assessment #{att.assessment_id}",
                    "objective_score_percent": pct,
                    "mode": mode,
                }
            )

        viva_pcts: List[float] = []
        for vs in vivas:
            v_day = _to_local_date(vs.completed_at or vs.created_at, tz_name) or today_local
            if s_date <= v_day <= e_date and vs.max_score > 0:
                vp = round((vs.overall_ai_estimated_score / vs.max_score) * 100.0, 1)
                viva_pcts.append(vp)
                assess_trend.append(
                    {
                        "date": v_day.isoformat(),
                        "label": v_day.strftime("%b %d"),
                        "title": vs.title,
                        "ai_viva_percent": vp,
                        "mode": "viva",
                    }
                )
        assess_trend.sort(key=lambda x: x["date"])

        # Topic Learning State Breakdown & Confidence Distribution
        state_counts: Dict[str, int] = {}
        conf_counts: Dict[str, int] = {}
        for ts in topic_states:
            state_counts[ts.learning_state_category] = state_counts.get(ts.learning_state_category, 0) + 1
            conf_counts[ts.evidence_confidence_level] = conf_counts.get(ts.evidence_confidence_level, 0) + 1
        topic_state_breakdown = [{"state": k, "count": v} for k, v in state_counts.items()]
        conf_distribution = [{"level": k, "count": v} for k, v in conf_counts.items()]

        # Revision stats
        rev_completed = sum(1 for r in revisions if r.status == "completed")
        rev_due = sum(1 for r in revisions if r.status in ("due", "scheduled") and r.due_date <= today_local)
        rev_upcoming = sum(1 for r in revisions if r.status == "scheduled" and r.due_date > today_local)
        revision_series = [
            {"status": "Completed", "count": rev_completed},
            {"status": "Due / Overdue", "count": rev_due},
            {"status": "Upcoming", "count": rev_upcoming},
        ]

        # Flashcard recall performance
        rating_counts = {"again": 0, "hard": 0, "good": 0, "easy": 0}
        fc_in_range = 0
        for rv in reviews:
            r_day = _to_local_date(rv.reviewed_at, tz_name) or today_local
            if s_date <= r_day <= e_date:
                fc_in_range += 1
                if rv.rating in rating_counts:
                    rating_counts[rv.rating] += 1
        pos_fc = rating_counts["good"] + rating_counts["easy"]
        fc_recall_pct = round((pos_fc / fc_in_range) * 100.0, 1) if fc_in_range > 0 else None
        fc_series = [{"rating": k.capitalize(), "count": v} for k, v in rating_counts.items()]

        # Syllabus coverage chart per subject
        syl_series = []
        for sub in subjects:
            sub_t = [t for t in topics if t.subject_id == sub.id]
            comp = sum(1 for t in sub_t if t.is_completed)
            syl_series.append(
                {
                    "subject": sub.code or sub.name,
                    "completed": comp,
                    "pending": len(sub_t) - comp,
                    "coverage_percent": round((comp / len(sub_t)) * 100.0, 1) if sub_t else 0.0,
                }
            )

        # Consistency calendar (last 30 local days)
        cal_30 = []
        for i in range(29, -1, -1):
            d_k = today_local - timedelta(days=i)
            act_m = day_buckets.get(d_k, {}).get("actual", 0)
            cal_30.append(
                {
                    "date": d_k.isoformat(),
                    "minutes": act_m,
                    "active": act_m >= 10,
                    "is_rest_day": d_k.strftime("%A") in (setting.rest_days or []),
                }
            )

        self._log_job_run(
            db,
            operation_type="analytics_query",
            status_str="completed",
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )

        return LearningAnalyticsResponse(
            range_key=range_key,
            start_date=s_date,
            end_date=e_date,
            timezone=tz_name,
            total_study_minutes=total_range_mins,
            daily_study_minutes=daily_today_mins,
            weekly_study_minutes=weekly_mins,
            monthly_study_minutes=monthly_mins,
            planned_study_minutes=planned_range_mins,
            completed_sessions_count=completed_sess_cnt,
            missed_sessions_count=missed_sess_cnt,
            completed_topics_count=sum(1 for t in topics if t.is_completed),
            total_topics_count=len(topics),
            completed_revisions_count=rev_completed,
            pending_revisions_count=rev_due + rev_upcoming,
            objective_average_percent=round(sum(quiz_pcts) / len(quiz_pcts), 1) if quiz_pcts else None,
            quiz_attempts_count=len(quiz_pcts),
            mock_exam_average_percent=round(sum(mock_pcts) / len(mock_pcts), 1) if mock_pcts else None,
            mock_exam_attempts_count=len(mock_pcts),
            ai_estimated_viva_average_percent=round(sum(viva_pcts) / len(viva_pcts), 1) if viva_pcts else None,
            viva_sessions_count=len(viva_pcts),
            student_confidence_average=round(sum(conf_vals) / len(conf_vals), 2) if conf_vals else None,
            flashcard_reviews_count=fc_in_range,
            flashcard_positive_recall_percent=fc_recall_pct,
            daily_planned_vs_actual_series=daily_series,
            subject_study_distribution=subject_dist,
            assessment_trend_series=assess_trend,
            topic_state_breakdown=topic_state_breakdown,
            revision_completion_series=revision_series,
            flashcard_recall_series=fc_series,
            syllabus_coverage_series=syl_series,
            confidence_distribution=conf_distribution,
            consistency_calendar_30d=cal_30,
        )

    # ------------------------------------------------------------------
    # Recommendations Management & Study Planner Integration
    # ------------------------------------------------------------------

    def act_on_recommendation(
        self, db: Session, user_id: int, rec_id: int, action: str
    ) -> Dict[str, Any]:
        rec = db.execute(
            select(LearningRecommendation).where(
                LearningRecommendation.id == rec_id,
                LearningRecommendation.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not rec:
            raise AppException("Recommendation not found.", status_code=404, code="RECOMMENDATION_NOT_FOUND")

        if action == "dismiss":
            rec.status = "dismissed"
            db.commit()
            return {"recommendation": self._rec_to_read(rec), "proposal_created": False}
        elif action == "complete":
            rec.status = "completed"
            db.commit()
            return {"recommendation": self._rec_to_read(rec), "proposal_created": False}
        elif action == "suggest_session":
            # Prevent duplicate pending Study Planner revision recommendations
            existing_prop = db.execute(
                select(AssessmentRevisionRecommendation).where(
                    AssessmentRevisionRecommendation.user_id == user_id,
                    AssessmentRevisionRecommendation.topic_id == rec.topic_id,
                    AssessmentRevisionRecommendation.status == "pending",
                )
            ).scalar_one_or_none()
            created_prop = None
            if not existing_prop and rec.topic_id:
                setting = availability_service.get_or_create_settings(db, user_id)
                today_local = availability_service.get_student_today(setting)
                free_slots = availability_service.compute_free_slots_for_date_range(
                    db=db,
                    user_id=user_id,
                    start_date=today_local,
                    end_date=today_local + timedelta(days=7),
                )
                sug_date = today_local + timedelta(days=1)
                sug_start = "17:00"
                sug_end = "17:45"
                dur = rec.estimated_duration_minutes or 45
                for d_k, day_info in sorted(free_slots.items()):
                    ivs = day_info.get("free_intervals") or [] if isinstance(day_info, dict) else []
                    if ivs and (day_info.get("max_minutes", 0) >= dur if isinstance(day_info, dict) else True):
                        s0, e0 = ivs[0]
                        if (e0 - s0) >= dur:
                            sug_date = d_k
                            sug_start = f"{s0 // 60:02d}:{s0 % 60:02d}"
                            e_m = s0 + dur
                            sug_end = f"{e_m // 60:02d}:{e_m % 60:02d}"
                            break
                prop = AssessmentRevisionRecommendation(
                    user_id=user_id,
                    subject_id=rec.subject_id,
                    topic_id=rec.topic_id,
                    topic_label=rec.title.replace("Practice ", "").replace("Spaced Review: ", "")[:200],
                    reason=rec.supporting_evidence,
                    priority=rec.priority,
                    recommended_duration_minutes=dur,
                    suggested_date=sug_date,
                    suggested_start_time=sug_start,
                    suggested_end_time=sug_end,
                    status="pending",
                )
                db.add(prop)
                db.flush()
                created_prop = prop.id
            rec.status = "completed"
            db.commit()
            return {
                "recommendation": self._rec_to_read(rec),
                "proposal_created": created_prop is not None,
                "planner_proposal_id": created_prop,
                "message": "Suggested study session queued for your review in Smart Study Planner (requires your approval).",
            }
        raise AppException("Unsupported recommendation action.", status_code=400, code="INVALID_ACTION")

    # ------------------------------------------------------------------
    # What-If Academic Workload Simulator (Module 21)
    # ------------------------------------------------------------------

    def run_what_if_simulation(
        self, db: Session, user_id: int, req: WhatIfSimulationRequest
    ) -> WhatIfSimulationResponse:
        setting = availability_service.get_or_create_settings(db, user_id)
        today_local = availability_service.get_student_today(setting)

        pending_topics = db.execute(
            select(SubjectTopic).where(
                SubjectTopic.user_id == user_id, SubjectTopic.is_completed.is_(False)
            )
        ).scalars().all()
        pending_rev = db.execute(
            select(RevisionSchedule).where(
                RevisionSchedule.user_id == user_id,
                RevisionSchedule.status.in_(["scheduled", "due"]),
            )
        ).scalars().all()

        non_rest_in_horizon = sum(
            1
            for i in range(req.days_horizon)
            if (today_local + timedelta(days=i)).strftime("%A").lower()
            not in {r.lower() for r in (setting.rest_days or [])}
        )
        effective_days = max(1, non_rest_in_horizon)
        current_daily = float(setting.daily_hours_limit or 4.0)
        current_capacity_h = round(current_daily * effective_days, 1)
        projected_capacity_h = round(req.hypothetical_daily_hours * effective_days, 1)

        base_syl_h = sum(float(t.estimated_minutes or 60) / 60.0 for t in pending_topics)
        base_rev_h = len(pending_rev) * 0.5
        horizon_factor = min(1.0, req.days_horizon / 14.0)
        projected_demand_h = round(
            base_syl_h * horizon_factor
            + base_rev_h
            + req.extra_subject_hours
            + (req.additional_revision_minutes_per_week / 60.0) * (req.days_horizon / 7.0),
            1,
        )

        unscheduled_h = max(0.0, round(projected_demand_h - projected_capacity_h, 1))
        feasible = unscheduled_h == 0.0
        exam_days_note = None
        if req.hypothetical_exam_date:
            d_left = (req.hypothetical_exam_date - today_local).days
            exam_days_note = f"Hypothetical exam deadline in {max(0, d_left)} day(s)."

        outcome = {
            "baseline_capacity_hours": current_capacity_h,
            "projected_available_capacity_hours": projected_capacity_h,
            "projected_required_workload_hours": projected_demand_h,
            "projected_unscheduled_workload_hours": unscheduled_h,
            "capacity_delta_hours": round(projected_capacity_h - current_capacity_h, 1),
            "feasibility_status": "Feasible" if feasible else "Exceeds Hypothetical Capacity",
            "exam_horizon_note": exam_days_note,
        }

        sim = WhatIfSimulation(
            user_id=user_id,
            label=req.label or "What-If Capacity Simulation",
            input_parameters_json=req.model_dump(mode="json"),
            projected_outcome_json=outcome,
            is_applied=False,
        )
        db.add(sim)
        db.commit()
        db.refresh(sim)

        return WhatIfSimulationResponse(
            id=sim.id,
            label=sim.label,
            is_applied=sim.is_applied,
            input_parameters=sim.input_parameters_json,
            projected_outcome=sim.projected_outcome_json,
            created_at=sim.created_at,
        )

    def apply_what_if_simulation(
        self, db: Session, user_id: int, sim_id: int
    ) -> WhatIfSimulationResponse:
        """Applies daily availability hours change ONLY when explicitly approved by student."""
        sim = db.execute(
            select(WhatIfSimulation).where(
                WhatIfSimulation.id == sim_id, WhatIfSimulation.user_id == user_id
            )
        ).scalar_one_or_none()
        if not sim:
            raise AppException("Simulation not found.", status_code=404, code="SIMULATION_NOT_FOUND")

        new_daily = float((sim.input_parameters_json or {}).get("hypothetical_daily_hours") or 4.0)
        setting = availability_service.get_or_create_settings(db, user_id)
        setting.daily_hours_limit = new_daily
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()
        if profile:
            profile.daily_available_hours = max(1, min(16, int(round(new_daily))))
        sim.is_applied = True
        db.commit()
        db.refresh(sim)

        return WhatIfSimulationResponse(
            id=sim.id,
            label=sim.label,
            is_applied=True,
            input_parameters=sim.input_parameters_json,
            projected_outcome=sim.projected_outcome_json,
            created_at=sim.created_at,
        )

    # ------------------------------------------------------------------
    # Privacy-Gated Optional Gemini Narrative Explanation (Module 3 & 31)
    # ------------------------------------------------------------------

    def generate_ai_narrative(self, db: Session, user_id: int) -> Dict[str, Any]:
        """
        Generates an understandable educational explanation of deterministic Learning Twin state
        using Gemini. Respects student privacy opt-out and never invents numerical statistics.
        """
        _, use_ai_personal, profile = self._check_privacy(db, user_id)
        if not use_ai_personal:
            return {
                "generated": False,
                "ai_narrative_explanation": (
                    "AI-assisted personalized summaries are disabled in your Privacy Preferences. "
                    "All deterministic charts and metrics remain available."
                ),
                "privacy_blocked": True,
            }

        twin_data = self.recompute_twin(db, user_id, trigger_event="ai_narrative_request")
        if not twin_data.has_sufficient_history:
            return {
                "generated": False,
                "ai_narrative_explanation": (
                    "Complete study sessions, quizzes, or flashcard reviews first so your Learning Twin can summarize real academic progress."
                ),
            }

        # Build strictly anonymized numeric summary context (no PII, no documents)
        subject_lines = [
            f"- {sp.subject_code}: {sp.completed_topics}/{sp.total_topics} topics done, state={sp.estimated_learning_state}, obj_acc={sp.objective_accuracy_percent}%"
            for sp in twin_data.subject_profiles[:6]
        ]
        weak_topics = [
            t.topic_title for t in twin_data.topic_states if t.strength_gap_label == "Needs additional practice"
        ][:5]
        prompt = (
            "You are StudyOrbit AI Academic Coach. Summarize the student's actual observed learning status in 3-4 concise, encouraging sentences. "
            "Do NOT invent any numbers, do NOT predict marks or diagnose cognitive/mental conditions, and explicitly note estimates are preparation indicators.\n\n"
            f"Recorded study minutes: {twin_data.total_recorded_study_minutes}\n"
            f"Completed assessments: {twin_data.total_assessment_attempts}, Flashcard reviews: {twin_data.total_flashcard_reviews}\n"
            f"Current streak: {twin_data.consistency.get('current_streak_days', 0)} days\n"
            f"Preparation readiness status: {twin_data.readiness.get('label', 'Not enough data')}\n"
            f"Topics needing practice: {', '.join(weak_topics) if weak_topics else 'None flagged yet'}\n"
            f"Subjects:\n" + "\n".join(subject_lines)
        )
        try:
            from app.agents.llm_factory import get_chat_llm
            llm = get_chat_llm(
                provider=profile.ai_provider if profile else "gemini",
                model_name=profile.gemini_model if profile else None,
                temperature=0.3,
                max_retries=1,
            )
            resp = llm.invoke(prompt)
            text = (resp.content if hasattr(resp, "content") else str(resp)).strip()
        except Exception as exc:
            logger.warning(f"Gemini Learning Twin narrative unavailable: {exc}")
            text = (
                f"You have recorded {twin_data.total_recorded_study_minutes} study minutes across "
                f"{twin_data.total_assessment_attempts} assessment attempt(s) and {twin_data.total_flashcard_reviews} flashcard reviews. "
                + (f"Prioritize practicing {', '.join(weak_topics[:3])} next." if weak_topics else "Continue regular spaced reviews and quizzes to build deeper mastery evidence.")
            )

        twin_row = db.execute(
            select(StudentLearningTwin).where(StudentLearningTwin.user_id == user_id)
        ).scalar_one_or_none()
        if twin_row:
            twin_row.ai_narrative_explanation = text
            db.commit()

        return {"generated": True, "ai_narrative_explanation": text}

    # ------------------------------------------------------------------
    # Academic PDF Export (Module 26 - Reuses StudyOrbitPDF)
    # ------------------------------------------------------------------

    def export_learning_twin_pdf(
        self,
        db: Session,
        user_id: int,
        report_type: str = "comprehensive",
        range_key: str = "30d",
    ) -> AcademicExportRecord:
        twin = self.recompute_twin(db, user_id, trigger_event="pdf_export")
        analytics = self.get_analytics(db, user_id, range_key=range_key)

        lines: List[str] = [
            "# StudyOrbit AI — Learning Twin & Progress Report",
            f"**Reporting Period:** {analytics.start_date.isoformat()} to {analytics.end_date.isoformat()} ({analytics.timezone})",
            f"**Algorithm Version:** {twin.algorithm_version}",
            "",
            "## 1. Observed Academic Activity",
            f"- Recorded Study Time (Range): {analytics.total_study_minutes} minutes ({round(analytics.total_study_minutes / 60.0, 1)}h)",
            f"- Cumulative Recorded Study Time: {twin.total_recorded_study_minutes} minutes",
            f"- Completed Study Sessions: {analytics.completed_sessions_count} | Missed: {analytics.missed_sessions_count}",
            f"- Confirmed Syllabus Progress: {analytics.completed_topics_count} of {analytics.total_topics_count} topics",
            f"- Current Study Streak: {twin.consistency.get('current_streak_days', 0)} days (Longest: {twin.consistency.get('longest_streak_days', 0)} days)",
            "",
            "## 2. Assessment & Revision Evidence (Separated Measures)",
            f"- Objective Quiz Average: {f'{analytics.objective_average_percent}%' if analytics.objective_average_percent is not None else 'Not enough data'} ({analytics.quiz_attempts_count} attempt(s))",
            f"- Timed Mock Exam Average: {f'{analytics.mock_exam_average_percent}%' if analytics.mock_exam_average_percent is not None else 'Not enough data'} ({analytics.mock_exam_attempts_count} attempt(s))",
            f"- AI Viva Practice Average (AI-Estimated): {f'{analytics.ai_estimated_viva_average_percent}%' if analytics.ai_estimated_viva_average_percent is not None else 'Not enough data'} ({analytics.viva_sessions_count} session(s))",
            f"- Flashcard Recall Rate: {f'{analytics.flashcard_positive_recall_percent}%' if analytics.flashcard_positive_recall_percent is not None else 'No reviews in period'} ({analytics.flashcard_reviews_count} review(s))",
            f"- Revisions Completed: {analytics.completed_revisions_count} | Pending/Due: {analytics.pending_revisions_count}",
            "",
        ]
        ind_val = twin.readiness.get("readiness_indicator")
        ind_str = f"{ind_val}%" if ind_val is not None else "Not enough data"
        lines.extend(
            [
                "## 3. Examination Preparation Readiness (Preparation Indicator Only)",
                f"- Status: {twin.readiness.get('label', 'Not enough data')}",
                f"- Indicator Score: {ind_str}",
                f"- Note: {twin.readiness.get('disclaimer', '')}",
                "",
            ]
        )

        if report_type in ("comprehensive", "subject") and twin.subject_profiles:
            lines.append("## 4. Subject Performance Summary")
            for sp in twin.subject_profiles:
                acc_str = f"{sp.objective_accuracy_percent}%" if sp.objective_accuracy_percent is not None else "No graded attempts"
                lines.append(
                    f"- **{sp.subject_code} — {sp.subject_name}**: {sp.completed_topics}/{sp.total_topics} topics | "
                    f"State: {sp.estimated_learning_state} | Objective Accuracy: {acc_str} | Confidence: {sp.evidence_confidence_level}"
                )
            lines.append("")

        if twin.recommendations:
            lines.append("## 5. Actionable Recommendations")
            for r in twin.recommendations[:8]:
                lines.append(f"- **[{r.priority.upper()}] {r.title}**: {r.recommended_action} (Evidence: {r.supporting_evidence})")
            lines.append("")

        lines.extend(
            [
                "## Transparency & Metric Limitations",
                "- Study hours and timer logs measure effort, never conceptual mastery.",
                "- Memory retention uses an initial forgetting-curve heuristic R(t) = exp(-t / S) adjusted only by observed reviews.",
                "- Examination readiness is a preparation indicator and does not predict official grades or guarantee exam success.",
            ]
        )

        md_body = "\n".join(lines)
        pdf = StudyOrbitPDF(f"Learning Progress Report ({report_type})", _find_unicode_font_path())
        pdf.add_page()
        pdf.render_markdown(md_body)

        user_dir = (EXPORT_BASE_DIR / f"user_{user_id}").resolve()
        user_dir.mkdir(parents=True, exist_ok=True)
        fname = f"studyorbit_learning_report_{report_type}_{uuid.uuid4().hex[:8]}.pdf"
        out_path = (user_dir / fname).resolve()
        pdf.output(str(out_path))

        rec = AcademicExportRecord(
            user_id=user_id,
            source_type="learning_twin_report",
            source_id=user_id,
            export_format="pdf",
            filename=fname,
            stored_path=str(out_path),
            file_size_bytes=out_path.stat().st_size if out_path.exists() else 0,
            language="en",
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    # ------------------------------------------------------------------
    # Admin Aggregate Operational Monitoring (Module 29 - Zero PII)
    # ------------------------------------------------------------------

    def get_admin_learning_twin_telemetry(self, db: Session) -> AdminLearningTwinMonitoring:
        total_events = db.query(func.count(AcademicLearningEvent.id)).scalar() or 0
        total_twins = db.query(func.count(StudentLearningTwin.id)).scalar() or 0
        total_topics = db.query(func.count(TopicLearningState.id)).scalar() or 0
        total_snaps = db.query(func.count(LearningSnapshot.id)).scalar() or 0
        active_recs = (
            db.query(func.count(LearningRecommendation.id))
            .filter(LearningRecommendation.status == "active")
            .scalar()
            or 0
        )
        jobs_ok = (
            db.query(func.count(LearningTwinJobRun.id))
            .filter(LearningTwinJobRun.status == "completed")
            .scalar()
            or 0
        )
        jobs_fail = (
            db.query(func.count(LearningTwinJobRun.id))
            .filter(LearningTwinJobRun.status == "failed")
            .scalar()
            or 0
        )
        avg_dur = (
            db.query(func.avg(LearningTwinJobRun.duration_ms))
            .filter(LearningTwinJobRun.operation_type == "recompute_twin")
            .scalar()
            or 0.0
        )
        rec_fail = (
            db.query(func.count(LearningTwinJobRun.id))
            .filter(
                LearningTwinJobRun.operation_type == "recommendations",
                LearningTwinJobRun.status == "failed",
            )
            .scalar()
            or 0
        )
        rel_wf = (
            db.query(func.count(AIWorkflow.id))
            .filter(AIWorkflow.workflow_type == "learning_twin")
            .scalar()
            or 0
        )

        return AdminLearningTwinMonitoring(
            total_learning_events=total_events,
            total_student_twins=total_twins,
            total_topic_states=total_topics,
            total_snapshots=total_snaps,
            active_recommendations=active_recs,
            job_runs_completed=jobs_ok,
            job_runs_failed=jobs_fail,
            avg_calculation_duration_ms=round(float(avg_dur), 1),
            recommendation_failures=rec_fail,
            related_workflow_executions=rel_wf,
        )


learning_twin_service = LearningTwinService()
