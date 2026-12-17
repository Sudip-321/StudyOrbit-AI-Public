"""
Intelligent Spaced Repetition & Revision Scheduling Service for StudyOrbit AI Phase 6.
Implements configurable initial intervals (1, 3, 7, 14, 30 days) dynamically adjusted
by student-reported confidence, avoids duplicate pending revisions, and respects exam dates.
"""

from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException
from app.models.academic import SubjectTopic
from app.models.scheduling import Examination, RevisionSchedule
from app.models.student_profile import StudentSubject
from app.schemas.scheduling import RevisionScheduleRead
from app.services.availability_service import availability_service

INITIAL_SPACED_INTERVALS = [1, 3, 7, 14, 30]


class RevisionService:
    """Manages PostgreSQL-backed spaced repetition records and confidence adaptation."""

    def _to_read(self, r: RevisionSchedule) -> RevisionScheduleRead:
        return RevisionScheduleRead(
            id=r.id,
            subject_id=r.subject_id,
            subject_code=r.subject.code if r.subject else None,
            subject_name=r.subject.name if r.subject else None,
            topic_id=r.topic_id,
            topic_title=r.topic.title if r.topic else None,
            interval_days=r.interval_days,
            due_date=r.due_date,
            status=r.status,
            confidence_rating=r.confidence_rating,
            recall_prompt=r.recall_prompt or "",
            source_evidence=r.source_evidence or {},
            completed_at=r.completed_at,
        )

    def _next_interval(self, current_interval: int, confidence_rating: Optional[int]) -> Optional[int]:
        """
        Determines next recommended spaced repetition interval.
        Note: These are initial configurable recommendations, adjusted by confidence:
        - Low confidence (1-2): resets/shortens to 1 or 3 days for active reinforcement.
        - Medium confidence (3): stays on next standard interval.
        - High confidence (4-5): advances cleanly along [1, 3, 7, 14, 30].
        """
        if confidence_rating is not None and confidence_rating <= 2:
            return 1 if current_interval > 1 else 2

        for iv in INITIAL_SPACED_INTERVALS:
            if iv > current_interval:
                return iv
        return None  # Completed full 30-day cycle

    def list_revisions(
        self, db: Session, user_id: int, status_filter: Optional[str] = None
    ) -> List[RevisionScheduleRead]:
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)

        # Auto-mark scheduled revisions whose due_date <= today as 'due'
        rows = list(
            db.execute(
                select(RevisionSchedule)
                .where(RevisionSchedule.user_id == user_id)
                .options(joinedload(RevisionSchedule.subject), joinedload(RevisionSchedule.topic))
                .order_by(RevisionSchedule.due_date.asc())
            )
            .scalars()
            .all()
        )
        dirty = False
        for r in rows:
            if r.status == "scheduled" and r.due_date <= today:
                r.status = "due"
                dirty = True
        if dirty:
            db.commit()

        if status_filter:
            rows = [r for r in rows if r.status == status_filter]
        return [self._to_read(r) for r in rows]

    def schedule_initial_revision_for_topic(
        self,
        db: Session,
        user_id: int,
        topic: SubjectTopic,
        confidence_rating: Optional[int] = None,
        study_session_id: Optional[int] = None,
    ) -> Optional[RevisionSchedule]:
        """
        Schedules Day-1 (or confidence-adjusted) revision checkpoint if no active
        pending revision already exists for the topic. Respects upcoming exam dates.
        """
        existing = db.execute(
            select(RevisionSchedule).where(
                RevisionSchedule.user_id == user_id,
                RevisionSchedule.topic_id == topic.id,
                RevisionSchedule.status.in_(["scheduled", "due"]),
            )
        ).scalar_one_or_none()
        if existing:
            return existing

        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)
        interval = 1 if (confidence_rating is None or confidence_rating <= 3) else 3
        target_date = today + timedelta(days=interval)

        # Check earliest upcoming exam for this subject so revision occurs before exam
        upcoming_exam = db.execute(
            select(Examination)
            .where(
                Examination.user_id == user_id,
                Examination.subject_id == topic.subject_id,
                Examination.is_completed.is_(False),
                Examination.exam_date.is_not(None),
                Examination.exam_date >= today,
            )
            .order_by(Examination.exam_date.asc())
        ).scalars().first()

        if upcoming_exam and upcoming_exam.exam_date and target_date >= upcoming_exam.exam_date:
            # Schedule strictly before the exam if possible
            if upcoming_exam.exam_date > today:
                target_date = max(today, upcoming_exam.exam_date - timedelta(days=1))
            else:
                target_date = today

        rev = RevisionSchedule(
            user_id=user_id,
            subject_id=topic.subject_id,
            topic_id=topic.id,
            study_session_id=study_session_id,
            interval_days=interval,
            due_date=target_date,
            status="due" if target_date <= today else "scheduled",
            confidence_rating=confidence_rating,
            recall_prompt=f"Active Recall: Summarize core concepts, key formulas, and exam applications for '{topic.title}' without checking notes.",
            source_evidence={
                "source": "student_session_completion",
                "initial_confidence": confidence_rating,
                "exam_capped": bool(upcoming_exam),
            },
        )
        db.add(rev)
        db.commit()
        db.refresh(rev)
        return rev

    def complete_revision(
        self,
        db: Session,
        user_id: int,
        revision_id: int,
        confidence_rating: int,
        schedule_next: bool = True,
    ) -> dict:
        rev = db.execute(
            select(RevisionSchedule)
            .where(RevisionSchedule.id == revision_id, RevisionSchedule.user_id == user_id)
            .options(joinedload(RevisionSchedule.subject), joinedload(RevisionSchedule.topic))
        ).scalar_one_or_none()
        if not rev:
            raise AppException(
                message="Revision schedule record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="REVISION_NOT_FOUND",
            )

        rev.status = "completed"
        rev.confidence_rating = confidence_rating
        rev.completed_at = datetime.now(timezone.utc)
        db.flush()

        next_rev_read = None
        if schedule_next:
            next_iv = self._next_interval(rev.interval_days, confidence_rating)
            if next_iv is not None:
                setting = availability_service.get_or_create_settings(db, user_id)
                today = availability_service.get_student_today(setting)
                next_due = today + timedelta(days=next_iv)

                # Cap by upcoming exam date if applicable
                upcoming_exam = db.execute(
                    select(Examination)
                    .where(
                        Examination.user_id == user_id,
                        Examination.subject_id == rev.subject_id,
                        Examination.is_completed.is_(False),
                        Examination.exam_date.is_not(None),
                        Examination.exam_date > today,
                    )
                    .order_by(Examination.exam_date.asc())
                ).scalars().first()
                if upcoming_exam and upcoming_exam.exam_date and next_due >= upcoming_exam.exam_date:
                    next_due = upcoming_exam.exam_date - timedelta(days=1)

                existing_next = db.execute(
                    select(RevisionSchedule).where(
                        RevisionSchedule.user_id == user_id,
                        RevisionSchedule.topic_id == rev.topic_id,
                        RevisionSchedule.status.in_(["scheduled", "due"]),
                    )
                ).scalar_one_or_none()

                if not existing_next:
                    nxt = RevisionSchedule(
                        user_id=user_id,
                        subject_id=rev.subject_id,
                        topic_id=rev.topic_id,
                        interval_days=next_iv,
                        due_date=next_due,
                        status="due" if next_due <= today else "scheduled",
                        confidence_rating=confidence_rating,
                        recall_prompt=rev.recall_prompt,
                        source_evidence={
                            "source": "confidence_adjusted_spaced_repetition",
                            "previous_interval_days": rev.interval_days,
                            "reported_confidence": confidence_rating,
                        },
                    )
                    db.add(nxt)
                    db.flush()
                    nxt.subject = rev.subject
                    nxt.topic = rev.topic
                    next_rev_read = self._to_read(nxt)

        db.commit()
        db.refresh(rev)

        from app.services.learning_evidence_service import learning_evidence_service
        learning_evidence_service.safe_emit(
            db,
            user_id=user_id,
            event_type="revision_completed",
            source_table="revision_schedules",
            source_record_id=rev.id,
            subject_id=rev.subject_id,
            topic_id=rev.topic_id,
            metadata={
                "interval_days": rev.interval_days,
                "confidence_rating": confidence_rating,
            },
        )

        return {
            "completed_revision": self._to_read(rev),
            "next_revision": next_rev_read,
        }


revision_service = RevisionService()
