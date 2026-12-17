"""
Smart Multi-Category Notification Service for StudyOrbit AI.
Synthesizes genuine, non-fabricated notifications from real PostgreSQL academic
records across 9 categories, respecting student timezones, notification
preferences, duplicate prevention (dedup_key), and administrator announcements.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.assessment import AssessmentAttempt, VivaSession
from app.models.platform_settings import PlatformSettings
from app.models.scheduling import (
    Examination,
    Notification,
    ReschedulingProposal,
    RevisionSchedule,
    StudySession,
)
from app.models.student_profile import StudentProfile
from app.models.study_plan import StudyPlan
from app.models.user import User
from app.models.workflow import AIWorkflow
from app.schemas.scheduling import parse_hhmm_to_minutes
from app.services.announcement_service import announcement_service
from app.services.availability_service import availability_service

logger = get_logger("studyorbit.notification_service")


DEFAULT_STUDENT_NOTIFICATION_PREFS: Dict[str, bool] = {
    "study_session_reminders": True,
    "missed_session_alerts": True,
    "rescheduling_proposals": True,
    "exam_countdown_alerts": True,
    "revision_reminders": True,
    "assessment_notifications": True,
    "achievement_notifications": True,
    "admin_announcements": True,
    "system_alerts": True,
    "in_app_notifications": True,
    "email_notifications": False,
}


class NotificationService:
    """Generates and manages authentic PostgreSQL notifications for students."""

    def get_preferences(self, db: Session, user_id: int) -> Dict[str, bool]:
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()
        merged = dict(DEFAULT_STUDENT_NOTIFICATION_PREFS)
        if profile and isinstance(profile.notification_preferences, dict):
            for k in merged:
                if k in profile.notification_preferences:
                    merged[k] = bool(profile.notification_preferences[k])
        return merged

    def update_preferences(
        self, db: Session, user_id: int, updates: Dict[str, Any]
    ) -> Dict[str, bool]:
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()
        if not profile:
            raise AppException(
                message="Student profile not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="PROFILE_NOT_FOUND",
            )
        merged = self.get_preferences(db, user_id)
        for k in DEFAULT_STUDENT_NOTIFICATION_PREFS:
            if k in updates and updates[k] is not None:
                merged[k] = bool(updates[k])
        profile.notification_preferences = merged
        db.commit()
        db.refresh(profile)
        return merged

    def _create_if_absent(
        self,
        db: Session,
        user_id: int,
        notification_type: str,
        title: str,
        message: str,
        dedup_key: str,
        related_entity_type: Optional[str],
        related_entity_id: Optional[int],
        priority: str = "normal",
        action_url: Optional[str] = None,
        metadata_json: Optional[Dict[str, Any]] = None,
    ) -> Optional[Notification]:
        exists = db.execute(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.dedup_key == dedup_key,
            )
        ).scalar_one_or_none()
        if exists:
            return None
        record = Notification(
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            priority=priority,
            action_url=action_url,
            metadata_json=metadata_json or {},
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            dedup_key=dedup_key,
            is_read=False,
        )
        db.add(record)
        return record

    def create_event_notification(
        self,
        db: Session,
        *,
        user_id: int,
        notification_type: str,
        title: str,
        message: str,
        dedup_key: str,
        related_entity_type: Optional[str] = None,
        related_entity_id: Optional[int] = None,
        priority: str = "normal",
        action_url: Optional[str] = None,
        metadata_json: Optional[Dict[str, Any]] = None,
        commit: bool = True,
    ) -> Optional[Notification]:
        """Creates an event-driven notification immediately if user preferences permit."""
        prefs = self.get_preferences(db, user_id)
        if not prefs.get("in_app_notifications", True):
            return None
        created = self._create_if_absent(
            db=db,
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            dedup_key=dedup_key,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            priority=priority,
            action_url=action_url,
            metadata_json=metadata_json,
        )
        if commit and created is not None:
            db.commit()
        return created

    def sync_real_notifications(self, db: Session, user_id: int) -> None:
        """
        Inspects PostgreSQL state for genuine actionable academic events across all 9
        categories and records deduplicated notifications respecting timezone & preferences.
        """
        prefs = self.get_preferences(db, user_id)
        if not prefs.get("in_app_notifications", True):
            return

        setting = availability_service.get_or_create_settings(db, user_id)
        now_local = availability_service.get_student_now(setting)
        today = now_local.date()
        now_mins = now_local.hour * 60 + now_local.minute

        # 1. Upcoming sessions starting within the next 2 hours today (student timezone)
        if prefs.get("study_session_reminders", True):
            today_sessions = db.execute(
                select(StudySession).where(
                    StudySession.user_id == user_id,
                    StudySession.scheduled_date == today,
                    StudySession.status == "scheduled",
                )
            ).scalars().all()
            for s in today_sessions:
                s_min = parse_hhmm_to_minutes(s.start_time)
                diff = s_min - now_mins
                if 0 <= diff <= 120:
                    self._create_if_absent(
                        db,
                        user_id,
                        "upcoming_session",
                        "Upcoming Study Session",
                        f"'{s.title}' is scheduled today at {s.start_time}–{s.end_time} ({setting.timezone}).",
                        f"upcoming_sess_{s.id}_{today.isoformat()}",
                        "study_session",
                        s.id,
                        priority="high" if diff <= 30 else "normal",
                        action_url="#/planner",
                        metadata_json={"timezone": setting.timezone, "minutes_until": diff},
                    )

        # 2. Missed sessions not yet notified
        if prefs.get("missed_session_alerts", True):
            missed_sessions = db.execute(
                select(StudySession).where(
                    StudySession.user_id == user_id,
                    StudySession.status == "missed",
                )
            ).scalars().all()
            for m in missed_sessions:
                self._create_if_absent(
                    db,
                    user_id,
                    "missed_session",
                    "Missed Study Session Detected",
                    f"Session '{m.title}' scheduled for {m.scheduled_date} ({m.start_time}–{m.end_time}) was missed. Run Self-Healing Reschedule to recover cleanly.",
                    f"missed_sess_{m.id}",
                    "study_session",
                    m.id,
                    priority="high",
                    action_url="#/planner",
                )

        # 3. Upcoming examinations within 5 days
        if prefs.get("exam_countdown_alerts", True):
            upcoming_exams = db.execute(
                select(Examination).where(
                    Examination.user_id == user_id,
                    Examination.is_completed.is_(False),
                    Examination.exam_date.is_not(None),
                    Examination.exam_date >= today,
                    Examination.exam_date <= today + timedelta(days=5),
                )
            ).scalars().all()
            for ex in upcoming_exams:
                days_left = (ex.exam_date - today).days
                self._create_if_absent(
                    db,
                    user_id,
                    "upcoming_exam",
                    "Upcoming Examination Alert",
                    f"'{ex.title}' ({ex.exam_type}) is in {days_left} day(s) on {ex.exam_date.isoformat()}.",
                    f"exam_{ex.id}_{ex.exam_date.isoformat()}",
                    "examination",
                    ex.id,
                    priority="urgent" if days_left <= 1 else "high",
                    action_url="#/exam-survival",
                    metadata_json={"days_remaining": days_left},
                )

        # 4. Due spaced repetition items
        if prefs.get("revision_reminders", True):
            due_revs = db.execute(
                select(RevisionSchedule).where(
                    RevisionSchedule.user_id == user_id,
                    RevisionSchedule.status.in_(["scheduled", "due"]),
                    RevisionSchedule.due_date <= today,
                )
            ).scalars().all()
            for rv in due_revs:
                self._create_if_absent(
                    db,
                    user_id,
                    "revision_due",
                    "Spaced Repetition Review Due",
                    f"Day-{rv.interval_days} active recall review is due on {rv.due_date.isoformat()}.",
                    f"rev_due_{rv.id}_{rv.due_date.isoformat()}",
                    "revision_schedule",
                    rv.id,
                    priority="normal",
                    action_url="#/planner",
                )

        # 5. Pending tasks (pending rescheduling proposals + unapproved draft/pending study plans)
        if prefs.get("rescheduling_proposals", True):
            pending_props = db.execute(
                select(ReschedulingProposal).where(
                    ReschedulingProposal.user_id == user_id,
                    ReschedulingProposal.status == "pending",
                )
            ).scalars().all()
            for p in pending_props:
                self._create_if_absent(
                    db,
                    user_id,
                    "pending_task",
                    "Self-Healing Schedule Proposal Ready",
                    f"Review revised timetable proposal ({len(p.proposed_changes)} session adjustments).",
                    f"proposal_{p.id}",
                    "rescheduling_proposal",
                    p.id,
                    priority="high",
                    action_url="#/planner",
                )

            pending_plans = db.execute(
                select(StudyPlan).where(
                    StudyPlan.user_id == user_id,
                    StudyPlan.status.in_(["draft", "pending_approval"]),
                )
            ).scalars().all()
            for sp in pending_plans:
                self._create_if_absent(
                    db,
                    user_id,
                    "pending_task",
                    "Study Plan Awaiting Approval",
                    f"Your generated study plan '{sp.title}' is ready for review and approval.",
                    f"pending_plan_{sp.id}",
                    "study_plan",
                    sp.id,
                    priority="normal",
                    action_url="#/planner",
                )

        # 6. Study Plan Updates (approved plans)
        approved_plans = db.execute(
            select(StudyPlan).where(
                StudyPlan.user_id == user_id,
                StudyPlan.status == "approved",
            )
            .order_by(StudyPlan.updated_at.desc())
            .limit(5)
        ).scalars().all()
        for sp in approved_plans:
            self._create_if_absent(
                db,
                user_id,
                "study_plan_update",
                "Study Plan Approved & Active",
                f"Study plan '{sp.title}' ({sp.plan_scope}) is active in your calendar.",
                f"plan_approved_{sp.id}",
                "study_plan",
                sp.id,
                priority="normal",
                action_url="#/planner",
            )

        # 7. Assessment & Viva Completions (real PostgreSQL completions)
        if prefs.get("assessment_notifications", True):
            recent_attempts = db.execute(
                select(AssessmentAttempt)
                .where(
                    AssessmentAttempt.user_id == user_id,
                    AssessmentAttempt.status.in_(["submitted", "evaluated"]),
                )
                .order_by(AssessmentAttempt.submitted_at.desc().nullslast())
                .limit(5)
            ).scalars().all()
            for att in recent_attempts:
                score_pct = (
                    round((att.obtained_marks / att.total_max_marks) * 100, 1)
                    if att.total_max_marks > 0
                    else 0.0
                )
                self._create_if_absent(
                    db,
                    user_id,
                    "assessment_completed",
                    "Assessment Evaluation Recorded",
                    f"Attempt #{att.attempt_number} scored {att.obtained_marks}/{att.total_max_marks} ({score_pct}%).",
                    f"assessment_attempt_{att.id}_{att.status}",
                    "assessment_attempt",
                    att.id,
                    priority="normal",
                    action_url="#/assessments",
                )

            completed_vivas = db.execute(
                select(VivaSession)
                .where(
                    VivaSession.user_id == user_id,
                    VivaSession.status == "completed",
                )
                .order_by(VivaSession.completed_at.desc().nullslast())
                .limit(5)
            ).scalars().all()
            for vs in completed_vivas:
                self._create_if_absent(
                    db,
                    user_id,
                    "assessment_completed",
                    "AI Oral Viva Completed",
                    f"Viva session '{vs.title}' evaluated ({vs.overall_ai_estimated_score}/{vs.max_score}).",
                    f"viva_completed_{vs.id}",
                    "viva_session",
                    vs.id,
                    priority="normal",
                    action_url="#/assessments",
                )

        # 8. Learning Achievements (strictly verified PostgreSQL milestones)
        if prefs.get("achievement_notifications", True):
            completed_sessions_count = int(
                db.execute(
                    select(func.count(StudySession.id)).where(
                        StudySession.user_id == user_id,
                        StudySession.status == "completed",
                    )
                ).scalar_one()
                or 0
            )
            for milestone in (1, 5, 10, 25):
                if completed_sessions_count >= milestone:
                    label = "First Study Session Completed!" if milestone == 1 else f"{milestone} Study Sessions Completed!"
                    self._create_if_absent(
                        db,
                        user_id,
                        "learning_achievement",
                        f"Learning Milestone: {label}",
                        f"You have verified {completed_sessions_count} completed study session(s) on record.",
                        f"achievement_sessions_{milestone}",
                        "study_session",
                        None,
                        priority="low",
                        action_url="#/learning-twin",
                        metadata_json={"milestone_sessions": milestone},
                    )

        # 9. Admin Announcements (synced per audience & time window)
        if prefs.get("admin_announcements", True):
            announcement_service.sync_published_announcements_for_student(db, user_id)

        # 10. System Alerts (real maintenance mode or recent workflow failures for this student)
        if prefs.get("system_alerts", True):
            platform_cfg = db.execute(
                select(PlatformSettings).where(PlatformSettings.id == 1)
            ).scalar_one_or_none()
            if platform_cfg and platform_cfg.maintenance_mode:
                self._create_if_absent(
                    db,
                    user_id,
                    "system_alert",
                    "Scheduled Platform Maintenance Active",
                    "Administrators have enabled maintenance mode. Some background features may be temporarily paused.",
                    f"sys_maint_{platform_cfg.updated_at.strftime('%Y%m%d%H')}",
                    "platform_settings",
                    1,
                    priority="urgent",
                    action_url="#/notifications",
                )

            recent_cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
            failed_workflows = db.execute(
                select(AIWorkflow)
                .where(
                    AIWorkflow.user_id == user_id,
                    AIWorkflow.status == "failed",
                    AIWorkflow.created_at >= recent_cutoff,
                )
                .order_by(AIWorkflow.created_at.desc())
                .limit(3)
            ).scalars().all()
            for wf in failed_workflows:
                self._create_if_absent(
                    db,
                    user_id,
                    "system_alert",
                    "AI Workflow Execution Warning",
                    f"A recent {wf.workflow_type} task did not complete: {(wf.error_message or 'Provider error')[:160]}",
                    f"sys_wf_fail_{wf.id}",
                    "ai_workflow",
                    wf.id,
                    priority="high",
                    action_url="#/agents",
                )

        db.commit()

    def sync_all_active_students_notifications(self, db: Session) -> int:
        """Runs notification synchronization across active students (used by periodic scheduler)."""
        student_ids = list(
            db.execute(
                select(User.id).where(User.role == "student", User.is_active.is_(True))
            ).scalars().all()
        )
        synced = 0
        for uid in student_ids:
            try:
                self.sync_real_notifications(db, uid)
                synced += 1
            except Exception as exc:
                logger.warning(f"Background notification sync failed for user_id={uid}: {exc}")
                db.rollback()
        return synced

    def list_notifications(
        self,
        db: Session,
        user_id: int,
        sync: bool = True,
        category: Optional[str] = None,
        unread_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Notification]:
        items, _, _ = self.list_notifications_paginated(
            db,
            user_id,
            sync=sync,
            category=category,
            unread_only=unread_only,
            limit=limit,
            offset=offset,
        )
        return items

    def list_notifications_paginated(
        self,
        db: Session,
        user_id: int,
        sync: bool = True,
        category: Optional[str] = None,
        unread_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Notification], int, int]:
        if sync:
            self.sync_real_notifications(db, user_id)

        base_filter = [Notification.user_id == user_id]
        if category and category != "all":
            base_filter.append(Notification.notification_type == category.strip())
        if unread_only:
            base_filter.append(Notification.is_read.is_(False))

        total = int(
            db.execute(select(func.count(Notification.id)).where(*base_filter)).scalar_one() or 0
        )
        unread_count = int(
            db.execute(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user_id,
                    Notification.is_read.is_(False),
                )
            ).scalar_one()
            or 0
        )
        items = list(
            db.execute(
                select(Notification)
                .where(*base_filter)
                .order_by(Notification.is_read.asc(), Notification.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            .scalars()
            .all()
        )
        return items, total, unread_count

    def get_unread_count(self, db: Session, user_id: int, sync: bool = False) -> int:
        if sync:
            self.sync_real_notifications(db, user_id)
        return int(
            db.execute(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user_id,
                    Notification.is_read.is_(False),
                )
            ).scalar_one()
            or 0
        )

    def mark_read(self, db: Session, user_id: int, notification_id: int) -> Notification:
        n = db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not n:
            raise AppException(
                message="Notification not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="NOTIFICATION_NOT_FOUND",
            )
        n.is_read = True
        n.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(n)
        return n

    def mark_all_read(
        self, db: Session, user_id: int, category: Optional[str] = None
    ) -> int:
        query = select(Notification).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        if category and category != "all":
            query = query.where(Notification.notification_type == category.strip())
        unread = db.execute(query).scalars().all()
        now = datetime.now(timezone.utc)
        for n in unread:
            n.is_read = True
            n.read_at = now
        db.commit()
        return len(unread)


notification_service = NotificationService()
