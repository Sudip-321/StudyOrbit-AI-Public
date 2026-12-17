"""
Pydantic Schemas for Phase 6: Intelligent Study Planner, Availability, Examinations,
Deterministic Scheduling, Self-Healing, Revisions, Focus Timer, Notifications, and Admin Telemetry.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
import re

HHMM_REGEX = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def parse_hhmm_to_minutes(t: str) -> int:
    if not HHMM_REGEX.match(t):
        raise ValueError(f"Time '{t}' must be in HH:MM 24-hour format (e.g. 07:00 or 18:30).")
    hh, mm = t.split(":")
    return int(hh) * 60 + int(mm)


def minutes_to_hhmm(minutes: int) -> str:
    minutes = max(0, min(23 * 60 + 59, minutes))
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


# ==============================================================================
# Availability Management Schemas
# ==============================================================================

class AvailabilitySettingUpdate(BaseModel):
    timezone: Optional[str] = Field(None, max_length=100)
    daily_hours_limit: Optional[float] = Field(None, ge=0.5, le=16.0)
    preferred_session_minutes: Optional[int] = Field(None, ge=15, le=180)
    short_break_minutes: Optional[int] = Field(None, ge=5, le=45)
    long_break_minutes: Optional[int] = Field(None, ge=10, le=90)
    max_continuous_study_minutes: Optional[int] = Field(None, ge=30, le=240)
    rest_days: Optional[List[str]] = None
    preferred_periods: Optional[List[str]] = None
    auto_apply_low_impact_reschedules: Optional[bool] = None


class AvailabilitySettingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    timezone: str
    daily_hours_limit: float
    preferred_session_minutes: int
    short_break_minutes: int
    long_break_minutes: int
    max_continuous_study_minutes: int
    rest_days: List[str]
    preferred_periods: List[str]
    auto_apply_low_impact_reschedules: bool
    updated_at: datetime


class AvailabilityWindowCreate(BaseModel):
    day_of_week: int = Field(..., ge=0, le=6, description="0=Monday .. 6=Sunday")
    start_time: str = Field(..., description="HH:MM 24h")
    end_time: str = Field(..., description="HH:MM 24h")
    window_type: str = Field(
        "available",
        pattern="^(available|preferred_study|college|work|personal_commitment)$",
    )
    label: Optional[str] = Field("", max_length=150)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_times(self) -> "AvailabilityWindowCreate":
        s = parse_hhmm_to_minutes(self.start_time)
        e = parse_hhmm_to_minutes(self.end_time)
        if e <= s:
            raise ValueError("End time must be strictly after start time.")
        if (e - s) < 15:
            raise ValueError("Availability window must be at least 15 minutes.")
        return self


class AvailabilityWindowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    day_of_week: int
    start_time: str
    end_time: str
    window_type: str
    label: Optional[str] = ""
    is_active: bool


class AvailabilityExceptionCreate(BaseModel):
    exception_date: date
    is_full_day_unavailable: bool = True
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    exception_type: str = Field("holiday", pattern="^(holiday|unavailable|custom_hours)$")
    reason: Optional[str] = Field("", max_length=255)

    @model_validator(mode="after")
    def validate_exception_times(self) -> "AvailabilityExceptionCreate":
        if not self.is_full_day_unavailable:
            if not self.start_time or not self.end_time:
                raise ValueError("start_time and end_time are required for partial-day exceptions.")
            s = parse_hhmm_to_minutes(self.start_time)
            e = parse_hhmm_to_minutes(self.end_time)
            if e <= s:
                raise ValueError("Exception end time must be after start time.")
        return self


class AvailabilityExceptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    exception_date: date
    is_full_day_unavailable: bool
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    exception_type: str
    reason: Optional[str] = ""


class AvailabilityOverviewResponse(BaseModel):
    settings: AvailabilitySettingRead
    windows: List[AvailabilityWindowRead]
    exceptions: List[AvailabilityExceptionRead]


# ==============================================================================
# Examination Management Schemas
# ==============================================================================

class ExaminationCreate(BaseModel):
    subject_id: int
    title: str = Field(..., min_length=2, max_length=255)
    exam_type: str = Field(
        "semester",
        pattern="^(annual|semester|internal|midterm|practical|final|viva)$",
    )
    exam_date: Optional[date] = None
    exam_time: Optional[str] = None
    priority: str = Field("high", pattern="^(low|medium|high|critical)$")
    weightage_percent: Optional[float] = Field(None, ge=0.0, le=100.0)
    notes: Optional[str] = ""

    @field_validator("exam_time")
    @classmethod
    def check_exam_time(cls, v: Optional[str]) -> Optional[str]:
        if v:
            parse_hhmm_to_minutes(v)
        return v


class ExaminationUpdate(BaseModel):
    subject_id: Optional[int] = None
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    exam_type: Optional[str] = Field(
        None, pattern="^(annual|semester|internal|midterm|practical|final|viva)$"
    )
    exam_date: Optional[date] = None
    exam_time: Optional[str] = None
    priority: Optional[str] = Field(None, pattern="^(low|medium|high|critical)$")
    weightage_percent: Optional[float] = Field(None, ge=0.0, le=100.0)
    notes: Optional[str] = None
    is_completed: Optional[bool] = None

    @field_validator("exam_time")
    @classmethod
    def check_exam_time(cls, v: Optional[str]) -> Optional[str]:
        if v:
            parse_hhmm_to_minutes(v)
        return v


class ExaminationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject_id: int
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    subject_color: Optional[str] = "#6366F1"
    title: str
    exam_type: str
    exam_date: Optional[date] = None
    exam_time: Optional[str] = None
    priority: str
    weightage_percent: Optional[float] = None
    notes: Optional[str] = ""
    is_completed: bool
    completed_at: Optional[datetime] = None
    days_remaining: Optional[int] = None
    hours_remaining: Optional[int] = None
    countdown_label: str = "Flexible (No date set)"
    timezone: str = "Asia/Kolkata"
    created_at: datetime
    updated_at: datetime


# ==============================================================================
# Study Session & Validation Schemas
# ==============================================================================

VALID_SESSION_TYPES = (
    "new_topic",
    "concept_revision",
    "practice_questions",
    "numerical_solving",
    "mock_assessment",
    "previous_questions",
    "active_recall",
    "practical_prep",
)


class StudySessionCreate(BaseModel):
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=255)
    learning_objective: Optional[str] = ""
    scheduled_date: date
    start_time: str
    end_time: str
    session_type: str = Field(
        "new_topic",
        pattern="^(new_topic|concept_revision|practice_questions|numerical_solving|mock_assessment|previous_questions|active_recall|practical_prep)$",
    )
    priority_label: str = Field("medium", pattern="^(critical|high|medium|low)$")
    is_locked: bool = False
    notes: Optional[str] = ""

    @model_validator(mode="after")
    def validate_session_window(self) -> "StudySessionCreate":
        s = parse_hhmm_to_minutes(self.start_time)
        e = parse_hhmm_to_minutes(self.end_time)
        if e <= s:
            raise ValueError("End time must be after start time.")
        if (e - s) < 15 or (e - s) > 240:
            raise ValueError("Session duration must be between 15 and 240 minutes.")
        return self


class StudySessionUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    learning_objective: Optional[str] = None
    scheduled_date: Optional[date] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    session_type: Optional[str] = Field(
        None,
        pattern="^(new_topic|concept_revision|practice_questions|numerical_solving|mock_assessment|previous_questions|active_recall|practical_prep)$",
    )
    priority_label: Optional[str] = Field(None, pattern="^(critical|high|medium|low)$")
    is_locked: Optional[bool] = None
    notes: Optional[str] = None
    confidence_rating: Optional[int] = Field(None, ge=1, le=5)


class StudySessionStatusAction(BaseModel):
    action: str = Field(
        ..., pattern="^(start|pause|resume|complete|partial|skip|reschedule|cancel)$"
    )
    actual_duration_minutes: Optional[int] = Field(None, ge=0, le=600)
    confidence_rating: Optional[int] = Field(None, ge=1, le=5)
    notes: Optional[str] = None
    mark_topic_completed: bool = False
    new_date: Optional[date] = None
    new_start_time: Optional[str] = None
    new_end_time: Optional[str] = None


class StudySessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    study_plan_id: Optional[int] = None
    version_id: Optional[int] = None
    subject_id: Optional[int] = None
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    subject_color: Optional[str] = "#6366F1"
    unit_id: Optional[int] = None
    unit_title: Optional[str] = None
    topic_id: Optional[int] = None
    topic_title: Optional[str] = None
    title: str
    learning_objective: Optional[str] = ""
    scheduled_date: date
    start_time: str
    end_time: str
    planned_duration_minutes: int
    actual_duration_minutes: int
    session_type: str
    priority_score: float
    priority_label: str
    priority_explanation: Optional[str] = ""
    priority_source_breakdown: Dict[str, Any] = Field(default_factory=dict)
    status: str
    is_locked: bool
    is_agent_generated: bool
    notes: Optional[str] = ""
    confidence_rating: Optional[int] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    rescheduled_from_session_id: Optional[int] = None


class DeterministicValidationReport(BaseModel):
    validation_status: str  # valid, warning, invalid
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    unscheduled_workload: List[Dict[str, Any]] = Field(default_factory=list)
    suggested_corrections: List[str] = Field(default_factory=list)
    checks_run: List[str] = Field(default_factory=list)


# ==============================================================================
# Study Plan Generation, Preview, Approval & Versioning Schemas
# ==============================================================================

class GenerateStudyPlanRequest(BaseModel):
    plan_scope: str = Field(
        "weekly",
        pattern="^(today|tomorrow|weekly|monthly|exam_prep|custom)$",
    )
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    target_exam_date: Optional[date] = None
    subject_ids: Optional[List[int]] = None
    focus_goal: Optional[str] = Field("", max_length=500)
    include_revisions: bool = True
    use_ai_recommendations: bool = True
    preserve_locked_sessions: bool = True


class ProposedSessionItem(BaseModel):
    temp_id: str
    subject_id: Optional[int] = None
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    subject_color: Optional[str] = "#6366F1"
    unit_id: Optional[int] = None
    unit_title: Optional[str] = None
    topic_id: Optional[int] = None
    topic_title: Optional[str] = None
    title: str
    learning_objective: str = ""
    scheduled_date: date
    start_time: str
    end_time: str
    planned_duration_minutes: int
    session_type: str
    priority_score: float
    priority_label: str
    priority_explanation: str = ""
    priority_source_breakdown: Dict[str, Any] = Field(default_factory=dict)


class StudyPlanPreviewResponse(BaseModel):
    study_plan_id: int
    version_id: int
    version_number: int
    workflow_id: Optional[str] = None
    title: str
    plan_scope: str
    start_date: date
    end_date: date
    status: str
    total_planned_minutes: int
    unscheduled_workload_minutes: int
    feasible: bool
    proposed_sessions: List[ProposedSessionItem]
    validation: DeterministicValidationReport
    prioritized_topics: List[Dict[str, Any]] = Field(default_factory=list)
    revision_recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    ai_guidance: Optional[Dict[str, Any]] = None
    execution_trace: List[Dict[str, Any]] = Field(default_factory=list)


class ApproveStudyPlanRequest(BaseModel):
    version_id: Optional[int] = None
    edited_sessions: Optional[List[ProposedSessionItem]] = None
    approval_note: Optional[str] = Field("", max_length=500)


class StudyPlanVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    study_plan_id: int
    version_number: int
    version_type: str
    revision_reason: Optional[str] = ""
    approval_status: str
    approved_at: Optional[datetime] = None
    previous_version_id: Optional[int] = None
    workflow_id: Optional[str] = None
    validation_snapshot: Dict[str, Any] = Field(default_factory=dict)
    changed_sessions_summary: List[Dict[str, Any]] = Field(default_factory=list)
    session_count: int = 0
    created_at: datetime


# ==============================================================================
# Self-Healing Rescheduling Schemas
# ==============================================================================

class RescheduleTriggerRequest(BaseModel):
    trigger_reason: str = Field(
        "manual_request",
        pattern="^(missed_session|late_completion|availability_change|exam_change|new_subject|extra_time_needed|manual_request)$",
    )
    affected_session_ids: Optional[List[int]] = None
    horizon_days: int = Field(14, ge=3, le=60)


class ReschedulingProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    study_plan_id: Optional[int] = None
    trigger_reason: str
    affected_session_ids: List[int]
    proposed_changes: List[Dict[str, Any]]
    unscheduled_workload: List[Dict[str, Any]]
    validation_summary: Dict[str, Any]
    explanation: str
    impact_level: str
    status: str
    applied_version_id: Optional[int] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


# ==============================================================================
# Revision, Focus Timer & Notification Schemas
# ==============================================================================

class RevisionScheduleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    topic_id: int
    topic_title: Optional[str] = None
    interval_days: int
    due_date: date
    status: str
    confidence_rating: Optional[int] = None
    recall_prompt: Optional[str] = ""
    source_evidence: Dict[str, Any] = Field(default_factory=dict)
    completed_at: Optional[datetime] = None


class RevisionCompleteRequest(BaseModel):
    confidence_rating: int = Field(..., ge=1, le=5)
    schedule_next: bool = True


class FocusTimerStartRequest(BaseModel):
    client_session_uuid: str = Field(..., min_length=8, max_length=64)
    session_id: Optional[int] = None
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    mode: str = Field("pomodoro", pattern="^(pomodoro|custom|short_break|long_break)$")
    planned_minutes: int = Field(25, ge=1, le=180)


class FocusTimerUpdateRequest(BaseModel):
    action: str = Field(..., pattern="^(heartbeat|pause|resume|complete|stop)$")
    elapsed_seconds: Optional[int] = Field(None, ge=0, le=36000)
    mark_linked_session_completed: bool = False
    mark_topic_completed: bool = False
    confidence_rating: Optional[int] = Field(None, ge=1, le=5)


class FocusTimerLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    session_id: Optional[int] = None
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    mode: str
    planned_minutes: int
    actual_seconds: int
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str
    client_session_uuid: str


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    notification_type: str
    title: str
    message: str
    priority: str = "normal"
    action_url: Optional[str] = None
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    related_entity_type: Optional[str] = None
    related_entity_id: Optional[int] = None
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    notifications: List[NotificationRead]
    total: int
    unread_count: int
    limit: int = 50
    offset: int = 0


class NotificationUnreadCountResponse(BaseModel):
    unread_count: int


class StudentNotificationPreferencesSchema(BaseModel):
    study_session_reminders: bool = True
    missed_session_alerts: bool = True
    rescheduling_proposals: bool = True
    exam_countdown_alerts: bool = True
    revision_reminders: bool = True
    assessment_notifications: bool = True
    achievement_notifications: bool = True
    admin_announcements: bool = True
    system_alerts: bool = True
    in_app_notifications: bool = True
    email_notifications: bool = False


class PlannerDashboardSummary(BaseModel):
    today_date: date
    timezone: str
    today_sessions: List[StudySessionRead]
    upcoming_exams: List[ExaminationRead]
    planned_today_minutes: int
    actual_today_minutes: int
    pending_tasks_count: int
    missed_sessions_count: int
    due_revisions_count: int
    pending_proposals_count: int
    feasibility_status: str  # feasible, tight, overloaded, no_schedule
    active_plan: Optional[Dict[str, Any]] = None
    prioritized_topics: List[Dict[str, Any]] = Field(default_factory=list)
    upcoming_revisions: List[RevisionScheduleRead] = Field(default_factory=list)


class AdminSchedulingTelemetry(BaseModel):
    total_generated_plans: int = 0
    approved_plans: int = 0
    failed_plan_workflows: int = 0
    total_study_sessions: int = 0
    completed_study_sessions: int = 0
    missed_study_sessions: int = 0
    total_rescheduling_proposals: int = 0
    approved_reschedules: int = 0
    average_workflow_duration_ms: float = 0.0
    scheduling_error_categories: Dict[str, int] = Field(default_factory=dict)
