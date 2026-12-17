"""
Phase 6 Scheduling, Self-Healing, Examination, Availability, Revision,
Focus Timer, and Notification Models for StudyOrbit AI.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.base import TimestampMixin


class StudentAvailabilitySetting(Base, TimestampMixin):
    """
    1-to-1 student scheduling rules: timezone, daily cap, session/break sizes,
    rest days, preferred study periods, and low-impact self-healing behavior.
    """
    __tablename__ = "student_availability_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    timezone: Mapped[str] = mapped_column(String(100), default="Asia/Kolkata", nullable=False)
    daily_hours_limit: Mapped[float] = mapped_column(Float, default=4.0, nullable=False)
    preferred_session_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    short_break_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    long_break_minutes: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    max_continuous_study_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    rest_days: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)  # e.g. ["Sunday"]
    preferred_periods: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["morning", "evening"], nullable=False
    )  # morning, afternoon, evening, night
    auto_apply_low_impact_reschedules: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    def __repr__(self) -> str:
        return f"<StudentAvailabilitySetting user_id={self.user_id} tz={self.timezone} limit={self.daily_hours_limit}h>"


class AvailabilityWindow(Base, TimestampMixin):
    """
    Weekly recurring time windows per weekday (0=Monday .. 6=Sunday).
    Supports 'available', 'preferred_study', 'college', 'work', and 'personal_commitment'.
    """
    __tablename__ = "availability_windows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # 0=Mon .. 6=Sun
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)  # HH:MM 24h
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)    # HH:MM 24h
    window_type: Mapped[str] = mapped_column(
        String(40), default="available", nullable=False, index=True
    )  # available, preferred_study, college, work, personal_commitment
    label: Mapped[Optional[str]] = mapped_column(String(150), nullable=True, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_avail_windows_user_day", "user_id", "day_of_week"),
    )


class AvailabilityException(Base, TimestampMixin):
    """
    Date-specific availability overrides: holidays, unavailable dates, or custom time slots.
    """
    __tablename__ = "availability_exceptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exception_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    is_full_day_unavailable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    start_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    end_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    exception_type: Mapped[str] = mapped_column(
        String(40), default="holiday", nullable=False
    )  # holiday, unavailable, custom_hours
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default="")

    __table_args__ = (
        Index("ix_avail_exceptions_user_date", "user_id", "exception_date"),
    )


class Examination(Base, TimestampMixin):
    """
    Student examination schedule entity. Never invents exam dates or weightages.
    """
    __tablename__ = "examinations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    exam_type: Mapped[str] = mapped_column(
        String(40), default="semester", nullable=False
    )  # annual, semester, internal, midterm, practical, final, viva
    exam_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    exam_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # HH:MM
    priority: Mapped[str] = mapped_column(
        String(20), default="high", nullable=False
    )  # low, medium, high, critical
    weightage_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    subject: Mapped["StudentSubject"] = relationship("StudentSubject")


class StudyPlanVersion(Base, TimestampMixin):
    """
    Immutable timetable version snapshots enabling review, comparison, approval, and safe restore.
    """
    __tablename__ = "study_plan_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    study_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    version_type: Mapped[str] = mapped_column(
        String(40), default="generated", nullable=False
    )  # generated, approved, revised, restored
    revision_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    approval_status: Mapped[str] = mapped_column(
        String(30), default="pending_review", nullable=False, index=True
    )  # pending_review, approved, rejected, superseded
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    previous_version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True
    )
    workflow_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    plan_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    validation_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    changed_sessions_summary: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )

    study_plan: Mapped["StudyPlan"] = relationship("StudyPlan", back_populates="versions")


class StudySession(Base, TimestampMixin):
    """
    Individual scheduled or manual study session persisted in PostgreSQL.
    Tracks planned duration separately from actual focus duration.
    """
    __tablename__ = "study_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    study_plan_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=True, index=True
    )
    version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    unit_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_units.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    learning_objective: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)    # HH:MM
    planned_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_duration_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    session_type: Mapped[str] = mapped_column(
        String(40), default="new_topic", nullable=False, index=True
    )  # new_topic, concept_revision, practice_questions, numerical_solving, mock_assessment, previous_questions, active_recall, practical_prep

    priority_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    priority_label: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    priority_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    priority_source_breakdown: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    status: Mapped[str] = mapped_column(
        String(30), default="scheduled", nullable=False, index=True
    )  # scheduled, in_progress, completed, partially_completed, missed, rescheduled, skipped, cancelled

    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_agent_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    confidence_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rescheduled_from_session_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    study_plan: Mapped[Optional["StudyPlan"]] = relationship("StudyPlan", back_populates="sessions")
    subject: Mapped[Optional["StudentSubject"]] = relationship("StudentSubject")
    topic: Mapped[Optional["SubjectTopic"]] = relationship("SubjectTopic")
    activities: Mapped[List["StudySessionActivity"]] = relationship(
        "StudySessionActivity",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="StudySessionActivity.created_at.desc()",
    )

    __table_args__ = (
        Index("ix_study_sessions_user_date", "user_id", "scheduled_date"),
        Index("ix_study_sessions_user_status_date", "user_id", "status", "scheduled_date"),
    )


class StudySessionActivity(Base):
    """
    Immutable audit log of student interactions with a study session.
    """
    __tablename__ = "study_session_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("study_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # started, paused, resumed, completed, partial, skipped, missed, rescheduled, edited
    recorded_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["StudySession"] = relationship("StudySession", back_populates="activities")


class RevisionSchedule(Base, TimestampMixin):
    """
    Spaced repetition schedule items per student topic (Day 1, 3, 7, 14, 30 adjustable by confidence).
    """
    __tablename__ = "revision_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    study_session_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_sessions.id", ondelete="SET NULL"), nullable=True
    )
    interval_days: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(30), default="scheduled", nullable=False, index=True
    )  # scheduled, due, completed, skipped, rescheduled
    confidence_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    recall_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    source_evidence: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    subject: Mapped["StudentSubject"] = relationship("StudentSubject")
    topic: Mapped["SubjectTopic"] = relationship("SubjectTopic")


class ReschedulingProposal(Base, TimestampMixin):
    """
    Self-healing rescheduling proposal requiring student review (or low-impact auto-apply when opted in).
    """
    __tablename__ = "rescheduling_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    study_plan_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plans.id", ondelete="SET NULL"), nullable=True, index=True
    )
    trigger_reason: Mapped[str] = mapped_column(
        String(60), nullable=False
    )  # missed_session, late_completion, availability_change, exam_change, new_subject, extra_time_needed, manual_request
    affected_session_ids: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    proposed_changes: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    unscheduled_workload: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    validation_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    impact_level: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)  # low, medium, high
    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False, index=True
    )  # pending, approved, rejected, expired
    applied_version_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PlanValidationResult(Base):
    """
    Deterministic audit record for every generated or revised timetable validation check.
    """
    __tablename__ = "plan_validation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    study_plan_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plans.id", ondelete="SET NULL"), nullable=True, index=True
    )
    version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True
    )
    validation_status: Mapped[str] = mapped_column(
        String(20), default="valid", nullable=False
    )  # valid, warning, invalid
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    errors: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    warnings: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    unscheduled_workload: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    suggested_corrections: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    checks_run: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FocusTimerLog(Base, TimestampMixin):
    """
    Real timestamp-based focus timer tracking linked to subjects, topics, and study sessions.
    Enforces client_session_uuid uniqueness to prevent duplicate time logging.
    """
    __tablename__ = "focus_timer_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True
    )
    mode: Mapped[str] = mapped_column(
        String(30), default="pomodoro", nullable=False
    )  # pomodoro, custom, short_break, long_break
    planned_minutes: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    actual_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default="active", nullable=False, index=True
    )  # active, paused, completed, stopped
    client_session_uuid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)


class Notification(Base):
    """
    Genuine in-app scheduling notifications derived from real academic events and timestamps.
    """
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    notification_type: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # upcoming_session, missed_session, upcoming_exam, revision_due, rescheduling_proposal, timetable_conflict
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_entity_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    related_entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    dedup_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    priority: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)
    action_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
    )
