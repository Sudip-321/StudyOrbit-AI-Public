"""
Examination Management Service for StudyOrbit AI Phase 6.
Handles examination CRUD, subject ownership validation, and timezone-aware countdown calculations.
Strictly refuses to invent examination dates or weightages.
"""

from datetime import datetime, time, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException
from app.models.scheduling import Examination
from app.models.student_profile import StudentSubject
from app.schemas.scheduling import ExaminationCreate, ExaminationRead, ExaminationUpdate
from app.services.availability_service import availability_service


class ExaminationService:
    """Manages student examination schedules and timezone-accurate countdowns."""

    def _to_read(self, exam: Examination, tz_name: str) -> ExaminationRead:
        try:
            tz = ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            tz = ZoneInfo("Asia/Kolkata")

        now_local = datetime.now(tz)
        days_rem: Optional[int] = None
        hours_rem: Optional[int] = None
        label = "Flexible (No exam date set)"

        if exam.is_completed:
            label = "Completed"
            days_rem = 0
            hours_rem = 0
        elif exam.exam_date is not None:
            exam_hhmm = exam.exam_time or "09:00"
            hh, mm = map(int, exam_hhmm.split(":"))
            exam_dt = datetime.combine(exam.exam_date, time(hh, mm), tzinfo=tz)
            delta = exam_dt - now_local
            total_seconds = int(delta.total_seconds())
            if total_seconds <= 0:
                days_rem = 0
                hours_rem = 0
                label = "Exam date passed / Today"
            else:
                days_rem = (exam.exam_date - now_local.date()).days
                hours_rem = total_seconds // 3600
                if days_rem == 0:
                    label = f"Today in {hours_rem}h"
                elif days_rem == 1:
                    label = f"Tomorrow ({hours_rem}h left)"
                else:
                    label = f"{days_rem} days remaining"

        subj = exam.subject
        return ExaminationRead(
            id=exam.id,
            user_id=exam.user_id,
            subject_id=exam.subject_id,
            subject_code=subj.code if subj else None,
            subject_name=subj.name if subj else None,
            subject_color=(subj.color or "#6366F1") if subj else "#6366F1",
            title=exam.title,
            exam_type=exam.exam_type,
            exam_date=exam.exam_date,
            exam_time=exam.exam_time,
            priority=exam.priority,
            weightage_percent=exam.weightage_percent,
            notes=exam.notes or "",
            is_completed=exam.is_completed,
            completed_at=exam.completed_at,
            days_remaining=days_rem,
            hours_remaining=hours_rem,
            countdown_label=label,
            timezone=tz_name,
            created_at=exam.created_at,
            updated_at=exam.updated_at,
        )

    def list_examinations(
        self, db: Session, user_id: int, include_completed: bool = True
    ) -> List[ExaminationRead]:
        setting = availability_service.get_or_create_settings(db, user_id)
        q = (
            select(Examination)
            .where(Examination.user_id == user_id)
            .options(joinedload(Examination.subject))
            .order_by(Examination.is_completed.asc(), Examination.exam_date.asc().nullslast())
        )
        if not include_completed:
            q = q.where(Examination.is_completed.is_(False))
        exams = db.execute(q).scalars().all()
        return [self._to_read(e, setting.timezone) for e in exams]

    def create_examination(
        self, db: Session, user_id: int, payload: ExaminationCreate
    ) -> ExaminationRead:
        subj = db.execute(
            select(StudentSubject).where(
                StudentSubject.id == payload.subject_id,
                StudentSubject.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not subj:
            raise AppException(
                message="Subject not found or does not belong to your account.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="SUBJECT_NOT_FOUND",
            )

        exam = Examination(
            user_id=user_id,
            subject_id=payload.subject_id,
            title=payload.title.strip(),
            exam_type=payload.exam_type,
            exam_date=payload.exam_date,
            exam_time=payload.exam_time,
            priority=payload.priority,
            weightage_percent=payload.weightage_percent,
            notes=payload.notes or "",
        )
        db.add(exam)

        # Keep subject's quick exam_date field aligned if upcoming and unset
        if payload.exam_date and not subj.exam_date:
            subj.exam_date = payload.exam_date.isoformat()

        db.commit()
        db.refresh(exam)
        exam.subject = subj
        if exam.exam_date:
            from app.services.learning_evidence_service import learning_evidence_service
            learning_evidence_service.safe_emit(
                db,
                user_id=user_id,
                event_type="exam_date_changed",
                source_table="examinations",
                source_record_id=exam.id,
                subject_id=exam.subject_id,
                dedup_suffix=exam.exam_date.isoformat(),
                metadata={"exam_title": exam.title, "exam_date": exam.exam_date.isoformat()},
            )
        setting = availability_service.get_or_create_settings(db, user_id)
        return self._to_read(exam, setting.timezone)

    def update_examination(
        self, db: Session, user_id: int, exam_id: int, payload: ExaminationUpdate
    ) -> ExaminationRead:
        exam = db.execute(
            select(Examination)
            .where(Examination.id == exam_id, Examination.user_id == user_id)
            .options(joinedload(Examination.subject))
        ).scalar_one_or_none()
        if not exam:
            raise AppException(
                message="Examination not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="EXAM_NOT_FOUND",
            )

        updates = payload.model_dump(exclude_unset=True)
        if "subject_id" in updates and updates["subject_id"] is not None:
            subj = db.execute(
                select(StudentSubject).where(
                    StudentSubject.id == updates["subject_id"],
                    StudentSubject.user_id == user_id,
                )
            ).scalar_one_or_none()
            if not subj:
                raise AppException(
                    message="Target subject not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="SUBJECT_NOT_FOUND",
                )

        if "is_completed" in updates:
            if updates["is_completed"] and not exam.is_completed:
                exam.completed_at = datetime.now(timezone.utc)
            elif not updates["is_completed"]:
                exam.completed_at = None

        for key, value in updates.items():
            setattr(exam, key, value)

        db.commit()
        db.refresh(exam)
        if exam.exam_date:
            from app.services.learning_evidence_service import learning_evidence_service
            learning_evidence_service.safe_emit(
                db,
                user_id=user_id,
                event_type="exam_date_changed",
                source_table="examinations",
                source_record_id=exam.id,
                subject_id=exam.subject_id,
                dedup_suffix=f"{exam.exam_date.isoformat()}:{len(updates)}",
                metadata={"exam_title": exam.title, "exam_date": exam.exam_date.isoformat()},
            )
        setting = availability_service.get_or_create_settings(db, user_id)
        return self._to_read(exam, setting.timezone)

    def delete_examination(self, db: Session, user_id: int, exam_id: int) -> None:
        exam = db.execute(
            select(Examination).where(Examination.id == exam_id, Examination.user_id == user_id)
        ).scalar_one_or_none()
        if not exam:
            raise AppException(
                message="Examination not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="EXAM_NOT_FOUND",
            )
        db.delete(exam)
        db.commit()


examination_service = ExaminationService()
