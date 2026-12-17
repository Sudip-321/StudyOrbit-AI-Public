"""
Learning Evidence Service for StudyOrbit AI (Phase 9).
Collects idempotent academic learning events from real persisted application records
without duplicating activity counts or fabricating student history.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.academic import SubjectTopic
from app.models.assessment import AssessmentAttempt, VivaSession
from app.models.learning import Flashcard, FlashcardReview
from app.models.learning_twin import AcademicLearningEvent
from app.models.scheduling import (
    Examination,
    FocusTimerLog,
    RevisionSchedule,
    StudySession,
)

logger = get_logger("studyorbit.services.learning_evidence")

ALGORITHM_VERSION = "9.0.0"


class LearningEvidenceService:
    """
    Collects, validates, and deduplicates real student academic events.
    """

    def record_event(
        self,
        db: Session,
        *,
        user_id: int,
        event_type: str,
        source_table: str,
        source_record_id: str | int,
        subject_id: Optional[int] = None,
        unit_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        occurred_at: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
        dedup_suffix: str = "",
        commit: bool = False,
    ) -> Optional[AcademicLearningEvent]:
        """
        Records an idempotent learning event using PostgreSQL ON CONFLICT DO NOTHING
        on (user_id, dedup_key). Prevents double counting identically triggered actions.
        """
        if not user_id or not event_type or not source_table:
            return None

        src_id_str = str(source_record_id)
        dedup_key = f"{event_type}:{source_table}:{src_id_str}"
        if dedup_suffix:
            dedup_key = f"{dedup_key}:{dedup_suffix}"
        dedup_key = dedup_key[:180]

        ts = occurred_at or datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        payload = metadata if isinstance(metadata, dict) else {}

        stmt = (
            pg_insert(AcademicLearningEvent)
            .values(
                user_id=user_id,
                subject_id=subject_id,
                unit_id=unit_id,
                topic_id=topic_id,
                event_type=event_type,
                source_table=source_table,
                source_record_id=src_id_str,
                dedup_key=dedup_key,
                occurred_at=ts,
                metadata_json=payload,
                processing_status="processed",
                algorithm_version=ALGORITHM_VERSION,
            )
            .on_conflict_do_nothing(constraint="uq_learning_event_user_dedup")
            .returning(AcademicLearningEvent.id)
        )
        inserted_id = db.execute(stmt).scalar_one_or_none()
        if commit:
            db.commit()
        if inserted_id:
            return db.get(AcademicLearningEvent, inserted_id)
        return None

    def sync_existing_records_to_events(self, db: Session, user_id: int) -> int:
        """
        Backfills genuine historical database records into AcademicLearningEvent idempotently.
        Never fabricates data; imports only actual persisted study, timer, assessment,
        flashcard, revision, and topic records belonging to user_id.
        """
        inserted = 0

        # 1. Completed / Partial / Missed / Started Study Sessions
        sessions = db.execute(
            select(StudySession).where(StudySession.user_id == user_id)
        ).scalars().all()
        status_to_event = {
            "in_progress": "study_session_started",
            "completed": "study_session_completed",
            "partially_completed": "study_session_partial",
            "missed": "study_session_missed",
        }
        for s in sessions:
            ev_type = status_to_event.get(s.status)
            if ev_type:
                ev = self.record_event(
                    db,
                    user_id=user_id,
                    event_type=ev_type,
                    source_table="study_sessions",
                    source_record_id=s.id,
                    subject_id=s.subject_id,
                    unit_id=s.unit_id,
                    topic_id=s.topic_id,
                    occurred_at=s.completed_at or s.started_at or s.updated_at or s.created_at,
                    metadata={
                        "planned_minutes": s.planned_duration_minutes,
                        "actual_minutes": s.actual_duration_minutes,
                        "session_type": s.session_type,
                        "confidence_rating": s.confidence_rating,
                    },
                )
                if ev:
                    inserted += 1

        # 2. Focus Timer Logs (only non-zero actual duration)
        timers = db.execute(
            select(FocusTimerLog).where(
                FocusTimerLog.user_id == user_id, FocusTimerLog.actual_seconds > 0
            )
        ).scalars().all()
        for t in timers:
            ev = self.record_event(
                db,
                user_id=user_id,
                event_type="study_duration_recorded",
                source_table="focus_timer_logs",
                source_record_id=t.id,
                subject_id=t.subject_id,
                topic_id=t.topic_id,
                occurred_at=t.ended_at or t.last_heartbeat_at or t.started_at,
                metadata={
                    "actual_seconds": t.actual_seconds,
                    "duration_minutes": round(t.actual_seconds / 60.0, 2),
                    "mode": t.mode,
                    "status": t.status,
                },
            )
            if ev:
                inserted += 1

        # 3. Completed Topic Marks
        topics = db.execute(
            select(SubjectTopic).where(
                SubjectTopic.user_id == user_id, SubjectTopic.is_completed.is_(True)
            )
        ).scalars().all()
        for tp in topics:
            ev = self.record_event(
                db,
                user_id=user_id,
                event_type="topic_completed",
                source_table="subject_topics",
                source_record_id=tp.id,
                subject_id=tp.subject_id,
                unit_id=tp.unit_id,
                topic_id=tp.id,
                occurred_at=tp.completed_at or tp.updated_at or tp.created_at,
                metadata={"difficulty": tp.difficulty, "marks_weightage": tp.marks_weightage},
            )
            if ev:
                inserted += 1

        # 4. Submitted Quizzes / Mock Exams
        attempts = db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.user_id == user_id,
                AssessmentAttempt.status.in_(["submitted", "completed", "auto_expired"]),
            )
        ).scalars().all()
        for att in attempts:
            assess = att.assessment
            ev_type = (
                "mock_exam_submitted"
                if (assess and assess.mode in ("mock_exam", "paper"))
                else "quiz_submitted"
            )
            subj_ids = (assess.subject_ids_json or []) if assess else []
            top_ids = (assess.topic_ids_json or []) if assess else []
            ev = self.record_event(
                db,
                user_id=user_id,
                event_type=ev_type,
                source_table="assessment_attempts",
                source_record_id=att.id,
                subject_id=subj_ids[0] if len(subj_ids) == 1 else None,
                topic_id=top_ids[0] if len(top_ids) == 1 else None,
                occurred_at=att.submitted_at or att.updated_at or att.started_at,
                metadata={
                    "assessment_id": att.assessment_id,
                    "objective_score_percent": att.objective_score_percent,
                    "overall_score_percent": att.overall_score_percent,
                    "correct_count": att.correct_count,
                    "incorrect_count": att.incorrect_count,
                },
            )
            if ev:
                inserted += 1

        # 5. Completed AI Viva Sessions
        vivas = db.execute(
            select(VivaSession).where(
                VivaSession.user_id == user_id, VivaSession.status == "completed"
            )
        ).scalars().all()
        for vs in vivas:
            ev = self.record_event(
                db,
                user_id=user_id,
                event_type="viva_session_completed",
                source_table="viva_sessions",
                source_record_id=vs.id,
                subject_id=vs.subject_id,
                unit_id=vs.unit_id,
                topic_id=vs.topic_id,
                occurred_at=vs.completed_at or vs.updated_at or vs.created_at,
                metadata={
                    "viva_mode": vs.viva_mode,
                    "ai_estimated_score_percent": vs.ai_estimated_score_percent,
                    "score_status": vs.score_status,
                },
            )
            if ev:
                inserted += 1

        # 6. Flashcard Reviews
        reviews = db.execute(
            select(FlashcardReview, Flashcard)
            .join(Flashcard, Flashcard.id == FlashcardReview.flashcard_id)
            .where(FlashcardReview.user_id == user_id)
        ).all()
        for rev, card in reviews:
            ev = self.record_event(
                db,
                user_id=user_id,
                event_type="flashcard_reviewed",
                source_table="flashcard_reviews",
                source_record_id=rev.id,
                subject_id=card.subject_id,
                topic_id=card.topic_id,
                occurred_at=rev.reviewed_at,
                metadata={
                    "rating": rev.rating,
                    "previous_interval_days": rev.previous_interval_days,
                    "new_interval_days": rev.new_interval_days,
                },
            )
            if ev:
                inserted += 1

        # 7. Completed Revisions
        revs = db.execute(
            select(RevisionSchedule).where(
                RevisionSchedule.user_id == user_id, RevisionSchedule.status == "completed"
            )
        ).scalars().all()
        for r in revs:
            ev = self.record_event(
                db,
                user_id=user_id,
                event_type="revision_completed",
                source_table="revision_schedules",
                source_record_id=r.id,
                subject_id=r.subject_id,
                topic_id=r.topic_id,
                occurred_at=r.completed_at or r.updated_at or r.created_at,
                metadata={
                    "interval_days": r.interval_days,
                    "confidence_rating": r.confidence_rating,
                },
            )
            if ev:
                inserted += 1

        # 8. Examinations (date tracking)
        exams = db.execute(
            select(Examination).where(Examination.user_id == user_id)
        ).scalars().all()
        for ex in exams:
            if ex.exam_date:
                ev = self.record_event(
                    db,
                    user_id=user_id,
                    event_type="exam_date_changed",
                    source_table="examinations",
                    source_record_id=ex.id,
                    subject_id=ex.subject_id,
                    occurred_at=ex.updated_at or ex.created_at,
                    dedup_suffix=ex.exam_date.isoformat(),
                    metadata={
                        "exam_title": ex.title,
                        "exam_date": ex.exam_date.isoformat(),
                        "weightage_percent": ex.weightage_percent,
                    },
                )
                if ev:
                    inserted += 1

        if inserted > 0:
            db.commit()
        return inserted

    def safe_emit(
        self,
        db: Session,
        *,
        user_id: int,
        event_type: str,
        source_table: str,
        source_record_id: str | int,
        subject_id: Optional[int] = None,
        unit_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
        dedup_suffix: str = "",
    ) -> None:
        """Non-fatal hook wrapper so primary academic flows never break on analytics logging."""
        try:
            self.record_event(
                db,
                user_id=user_id,
                event_type=event_type,
                source_table=source_table,
                source_record_id=source_record_id,
                subject_id=subject_id,
                unit_id=unit_id,
                topic_id=topic_id,
                metadata=metadata,
                dedup_suffix=dedup_suffix,
                commit=True,
            )
        except Exception as exc:
            logger.warning(f"Non-fatal learning event capture failed ({event_type}): {exc}")


learning_evidence_service = LearningEvidenceService()
