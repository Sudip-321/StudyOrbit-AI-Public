"""
Advanced Focus Mode & Personal Academic Productivity Service (Phase 10 Modules 18, 19, 20).

Extends timestamp-grounded FocusTimerLog with:
- Distraction-reduced workspace metadata (objective, quick notes, reflection, linked resources)
- Strict pause-time exclusion & duplicate-prevention (client_session_uuid)
- Explicit completion confirmation (never auto-declares concept mastery when a timer ends)
- Zero surveillance (no camera/microphone/off-app tracking or fake concentration scores)
- Unified academic productivity view aggregating Phase 6 StudySession, Examination & RevisionSchedule
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models.academic import SubjectTopic, UploadedDocument
from app.models.exam_survival import AdvancedFocusSession
from app.models.learning import AcademicNote
from app.models.scheduling import Examination, FocusTimerLog, RevisionSchedule, StudySession
from app.models.student_profile import StudentSubject
from app.schemas.phase10 import (
    AdvancedFocusSessionResponse,
    AdvancedFocusStartRequest,
    AdvancedFocusUpdateRequest,
)
from app.schemas.scheduling import FocusTimerStartRequest, FocusTimerUpdateRequest
from app.services.availability_service import availability_service
from app.services.learning_evidence_service import learning_evidence_service
from app.services.planner_service import planner_service


class FocusModeService:
    """Manages Phase 10 Advanced Focus Mode sessions and Academic Productivity workspace."""

    @staticmethod
    def _to_response(log: FocusTimerLog, adv: AdvancedFocusSession) -> AdvancedFocusSessionResponse:
        return AdvancedFocusSessionResponse(
            timer_log_id=log.id,
            advanced_session_id=adv.id,
            client_session_uuid=log.client_session_uuid,
            mode=log.mode,
            status=log.status,
            planned_minutes=log.planned_minutes,
            actual_seconds=log.actual_seconds,
            paused_total_seconds=adv.paused_total_seconds,
            started_at=log.started_at,
            ended_at=log.ended_at,
            study_session_id=adv.study_session_id,
            subject_id=adv.subject_id,
            topic_id=adv.topic_id,
            session_objective=adv.session_objective,
            quick_notes=adv.quick_notes,
            reflection_text=adv.reflection_text,
            linked_document_ids=adv.linked_document_ids_json or [],
            fullscreen_used=adv.fullscreen_used,
            saved_note_id=adv.saved_note_id,
        )

    def start_session(
        self, db: Session, user_id: int, req: AdvancedFocusStartRequest
    ) -> AdvancedFocusSessionResponse:
        # Verify linked document ownership cleanly
        verified_doc_ids: List[int] = []
        if req.linked_document_ids:
            owned_docs = db.execute(
                select(UploadedDocument.id).where(
                    UploadedDocument.user_id == user_id,
                    UploadedDocument.id.in_(req.linked_document_ids),
                )
            ).scalars().all()
            verified_doc_ids = list(owned_docs)

        # Idempotently start underlying Phase 6 timestamp-grounded FocusTimerLog
        timer_log = planner_service.start_focus_timer(
            db,
            user_id,
            FocusTimerStartRequest(
                client_session_uuid=req.client_session_uuid,
                session_id=req.session_id,
                subject_id=req.subject_id,
                topic_id=req.topic_id,
                mode=req.mode,
                planned_minutes=req.planned_minutes,
            ),
        )

        adv = db.execute(
            select(AdvancedFocusSession).where(
                AdvancedFocusSession.focus_timer_log_id == timer_log.id,
                AdvancedFocusSession.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not adv:
            adv = AdvancedFocusSession(
                user_id=user_id,
                focus_timer_log_id=timer_log.id,
                study_session_id=timer_log.session_id,
                subject_id=req.subject_id or timer_log.subject_id,
                topic_id=req.topic_id or timer_log.topic_id,
                session_objective=(req.session_objective or "")[:255],
                linked_document_ids_json=verified_doc_ids,
            )
            db.add(adv)
            db.commit()
            db.refresh(adv)

        return self._to_response(timer_log, adv)

    def update_session(
        self, db: Session, user_id: int, timer_log_id: int, req: AdvancedFocusUpdateRequest
    ) -> AdvancedFocusSessionResponse:
        log = db.execute(
            select(FocusTimerLog).where(
                FocusTimerLog.id == timer_log_id,
                FocusTimerLog.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not log:
            raise AppException("Focus session not found.", status_code=404, code="FOCUS_SESSION_NOT_FOUND")

        adv = db.execute(
            select(AdvancedFocusSession).where(
                AdvancedFocusSession.focus_timer_log_id == log.id,
                AdvancedFocusSession.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not adv:
            adv = AdvancedFocusSession(
                user_id=user_id,
                focus_timer_log_id=log.id,
                study_session_id=log.session_id,
                subject_id=log.subject_id,
                topic_id=log.topic_id,
            )
            db.add(adv)
            db.flush()

        now_utc = datetime.now(timezone.utc)
        if req.quick_notes is not None:
            adv.quick_notes = req.quick_notes
        if req.reflection_text is not None:
            adv.reflection_text = req.reflection_text
        if req.fullscreen_used is not None:
            adv.fullscreen_used = bool(req.fullscreen_used)

        # Pause duration tracking (paused time is never added to active duration)
        if req.action == "pause" and log.status != "paused":
            adv.last_paused_at = now_utc
        elif req.action in ("resume", "complete", "stop") and adv.last_paused_at is not None and log.status == "paused":
            delta_pause = max(0, int((now_utc - adv.last_paused_at).total_seconds()))
            adv.paused_total_seconds += delta_pause
            adv.last_paused_at = None

        db.commit()

        if req.action != "update_notes":
            log = planner_service.update_focus_timer(
                db,
                user_id,
                timer_log_id,
                FocusTimerUpdateRequest(
                    action=req.action,
                    elapsed_seconds=req.elapsed_seconds,
                    mark_linked_session_completed=req.mark_linked_session_completed,
                    mark_topic_completed=req.mark_topic_completed,
                    confidence_rating=req.confidence_rating,
                ),
            )
        db.refresh(adv)

        # Optional saving quick notes to Academic Notebook (Phase 7 AcademicNote)
        if req.save_quick_notes_to_notebook and (adv.quick_notes or "").strip() and adv.saved_note_id is None:
            title = adv.session_objective.strip() or f"Focus Session Notes ({log.started_at.date().isoformat()})"
            body = adv.quick_notes.strip()
            if (adv.reflection_text or "").strip():
                body += f"\n\n## Learning Reflection\n{adv.reflection_text.strip()}"
            note = AcademicNote(
                user_id=user_id,
                subject_id=adv.subject_id,
                topic_id=adv.topic_id,
                title=title[:255],
                note_type="detailed_notes",
                content_markdown=body,
                language="english",
            )
            db.add(note)
            db.flush()
            adv.saved_note_id = note.id
            db.commit()
            db.refresh(adv)

        if req.action in ("complete", "stop") and adv.topic_id and req.confidence_rating is not None:
            learning_evidence_service.safe_emit(
                db,
                user_id=user_id,
                event_type="focus_reflection_recorded",
                source_table="advanced_focus_sessions",
                source_record_id=adv.id,
                subject_id=adv.subject_id,
                topic_id=adv.topic_id,
                metadata={"confidence_rating": req.confidence_rating},
            )

        return self._to_response(log, adv)

    def get_history_and_productivity(self, db: Session, user_id: int) -> Dict[str, Any]:
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)

        logs = list(
            db.execute(
                select(FocusTimerLog)
                .where(FocusTimerLog.user_id == user_id)
                .order_by(desc(FocusTimerLog.started_at))
                .limit(20)
            )
            .scalars()
            .all()
        )
        adv_map = {
            a.focus_timer_log_id: a
            for a in db.execute(
                select(AdvancedFocusSession).where(AdvancedFocusSession.user_id == user_id)
            )
            .scalars()
            .all()
        }

        history = []
        for lg in logs:
            adv = adv_map.get(lg.id)
            if adv:
                history.append(self._to_response(lg, adv).model_dump())
            else:
                history.append(
                    {
                        "timer_log_id": lg.id,
                        "advanced_session_id": 0,
                        "client_session_uuid": lg.client_session_uuid,
                        "mode": lg.mode,
                        "status": lg.status,
                        "planned_minutes": lg.planned_minutes,
                        "actual_seconds": lg.actual_seconds,
                        "paused_total_seconds": 0,
                        "started_at": lg.started_at,
                        "ended_at": lg.ended_at,
                        "study_session_id": lg.session_id,
                        "subject_id": lg.subject_id,
                        "topic_id": lg.topic_id,
                        "session_objective": "",
                        "quick_notes": "",
                        "reflection_text": "",
                        "linked_document_ids": [],
                        "fullscreen_used": False,
                        "saved_note_id": None,
                    }
                )

        # Unified daily productivity items (never duplicating disconnected task tables)
        today_tasks = list(
            db.execute(
                select(StudySession)
                .where(
                    StudySession.user_id == user_id,
                    StudySession.scheduled_date == today,
                    StudySession.status != "cancelled",
                )
                .order_by(StudySession.start_time)
            )
            .scalars()
            .all()
        )
        due_revs = list(
            db.execute(
                select(RevisionSchedule)
                .where(
                    RevisionSchedule.user_id == user_id,
                    RevisionSchedule.status.in_(["scheduled", "due"]),
                    RevisionSchedule.due_date <= today,
                )
                .order_by(RevisionSchedule.due_date)
                .limit(8)
            )
            .scalars()
            .all()
        )
        exams = list(
            db.execute(
                select(Examination)
                .where(Examination.user_id == user_id, Examination.is_completed.is_(False))
                .order_by(Examination.exam_date)
                .limit(6)
            )
            .scalars()
            .all()
        )
        recent_notes = list(
            db.execute(
                select(AcademicNote)
                .where(AcademicNote.user_id == user_id)
                .order_by(desc(AcademicNote.created_at))
                .limit(6)
            )
            .scalars()
            .all()
        )

        planned_mins_today = sum(s.planned_duration_minutes for s in today_tasks)
        actual_mins_today = sum(s.actual_duration_minutes for s in today_tasks) + sum(
            round(lg.actual_seconds / 60)
            for lg in logs
            if lg.session_id is None and lg.started_at.date() == today and lg.mode in ("pomodoro", "custom")
        )

        return {
            "today": today.isoformat(),
            "planned_minutes_today": planned_mins_today,
            "recorded_active_minutes_today": actual_mins_today,
            "focus_history": history,
            "daily_tasks": [
                {
                    "id": s.id,
                    "title": s.title,
                    "start_time": s.start_time,
                    "end_time": s.end_time,
                    "planned_duration_minutes": s.planned_duration_minutes,
                    "actual_duration_minutes": s.actual_duration_minutes,
                    "status": s.status,
                    "priority_label": s.priority_label,
                    "subject_id": s.subject_id,
                    "topic_id": s.topic_id,
                }
                for s in today_tasks
            ],
            "revision_reminders": [
                {
                    "id": r.id,
                    "topic_id": r.topic_id,
                    "subject_id": r.subject_id,
                    "due_date": r.due_date.isoformat(),
                    "interval_days": r.interval_days,
                    "status": r.status,
                }
                for r in due_revs
            ],
            "upcoming_deadlines": [
                {
                    "id": e.id,
                    "subject_id": e.subject_id,
                    "title": e.title,
                    "exam_date": e.exam_date.isoformat() if e.exam_date else None,
                    "exam_time": e.exam_time,
                }
                for e in exams
            ],
            "recent_notes": [
                {
                    "id": n.id,
                    "title": n.title,
                    "subject_id": n.subject_id,
                    "created_at": n.created_at.isoformat(),
                }
                for n in recent_notes
            ],
        }


focus_mode_service = FocusModeService()
