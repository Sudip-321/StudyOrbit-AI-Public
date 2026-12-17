"""
FastAPI Router for Phase 6: Intelligent Study Planner, Availability, Examinations,
Automatic Timetable Generation, Self-Healing Rescheduling, Revisions, Focus Timer,
and In-App Scheduling Notifications.

Every endpoint enforces authenticated user ownership via Depends(get_current_user)
and never trusts client-supplied student IDs.
"""

from datetime import date, timedelta
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user
from app.db.session import get_db
from app.models.scheduling import ReschedulingProposal
from app.models.user import User
from app.schemas.scheduling import (
    ApproveStudyPlanRequest,
    AvailabilityExceptionCreate,
    AvailabilityExceptionRead,
    AvailabilityOverviewResponse,
    AvailabilitySettingRead,
    AvailabilitySettingUpdate,
    AvailabilityWindowCreate,
    AvailabilityWindowRead,
    ExaminationCreate,
    ExaminationRead,
    ExaminationUpdate,
    FocusTimerLogRead,
    FocusTimerStartRequest,
    FocusTimerUpdateRequest,
    GenerateStudyPlanRequest,
    NotificationRead,
    PlannerDashboardSummary,
    RescheduleTriggerRequest,
    ReschedulingProposalRead,
    RevisionCompleteRequest,
    RevisionScheduleRead,
    StudyPlanPreviewResponse,
    StudyPlanVersionRead,
    StudySessionCreate,
    StudySessionRead,
    StudySessionStatusAction,
    StudySessionUpdate,
)
from app.services.availability_service import availability_service
from app.services.exam_service import examination_service
from app.services.notification_service import notification_service
from app.services.planner_service import planner_service
from app.services.revision_service import revision_service
from app.services.self_healing_service import self_healing_service

router = APIRouter(prefix="/planner", tags=["Phase 6 Intelligent Study Planner"])


# ==============================================================================
# Dashboard Overview
# ==============================================================================

@router.get("/dashboard", response_model=PlannerDashboardSummary, summary="Get smart study planner dashboard summary")
def get_planner_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.get_dashboard_summary(db, current_user.id)


# ==============================================================================
# Availability Management
# ==============================================================================

@router.get("/availability", response_model=AvailabilityOverviewResponse, summary="Get student availability settings, windows, and exceptions")
def get_availability_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings_obj = availability_service.get_or_create_settings(db, current_user.id)
    windows = availability_service.list_windows(db, current_user.id)
    exceptions = availability_service.list_exceptions(db, current_user.id)
    return AvailabilityOverviewResponse(
        settings=AvailabilitySettingRead.model_validate(settings_obj),
        windows=[AvailabilityWindowRead.model_validate(w) for w in windows],
        exceptions=[AvailabilityExceptionRead.model_validate(e) for e in exceptions],
    )


@router.put("/availability/settings", response_model=AvailabilitySettingRead, summary="Update global study availability settings")
def update_availability_settings(
    payload: AvailabilitySettingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return availability_service.update_settings(db, current_user.id, payload)


@router.post("/availability/windows", response_model=AvailabilityWindowRead, status_code=status.HTTP_201_CREATED, summary="Add weekday availability or commitment window")
def create_availability_window(
    payload: AvailabilityWindowCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return availability_service.create_window(db, current_user.id, payload)


@router.delete("/availability/windows/{window_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete weekday availability window")
def delete_availability_window(
    window_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    availability_service.delete_window(db, current_user.id, window_id)


@router.post("/availability/exceptions", response_model=AvailabilityExceptionRead, status_code=status.HTTP_201_CREATED, summary="Add holiday or date-specific availability exception")
def create_availability_exception(
    payload: AvailabilityExceptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return availability_service.create_exception(db, current_user.id, payload)


@router.delete("/availability/exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete availability exception")
def delete_availability_exception(
    exception_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    availability_service.delete_exception(db, current_user.id, exception_id)


# ==============================================================================
# Examination Management
# ==============================================================================

@router.get("/examinations", response_model=List[ExaminationRead], summary="List student examinations with timezone-aware countdowns")
def list_examinations(
    include_completed: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return examination_service.list_examinations(db, current_user.id, include_completed=include_completed)


@router.post("/examinations", response_model=ExaminationRead, status_code=status.HTTP_201_CREATED, summary="Add a new examination")
def create_examination(
    payload: ExaminationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return examination_service.create_examination(db, current_user.id, payload)


@router.put("/examinations/{exam_id}", response_model=ExaminationRead, summary="Update examination details or completion status")
def update_examination(
    exam_id: int,
    payload: ExaminationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return examination_service.update_examination(db, current_user.id, exam_id, payload)


@router.delete("/examinations/{exam_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an examination")
def delete_examination(
    exam_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    examination_service.delete_examination(db, current_user.id, exam_id)


# ==============================================================================
# Automatic Timetable Generation, Approval & Versioning
# ==============================================================================

@router.post(
    "/generate",
    response_model=StudyPlanPreviewResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=20, window_seconds=60))],
    summary="Generate intelligent timetable proposal via LangGraph + Deterministic Scheduling Engine",
)
def generate_study_plan_preview(
    payload: GenerateStudyPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.generate_plan_preview(db, current_user.id, payload)


@router.post("/plans/{plan_id}/approve", summary="Approve and save reviewed study plan timetable")
def approve_study_plan(
    plan_id: int,
    payload: ApproveStudyPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    return planner_service.approve_study_plan(db, current_user.id, plan_id, payload)


@router.get("/versions", response_model=List[StudyPlanVersionRead], summary="List timetable version history")
def list_plan_versions(
    plan_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.list_versions(db, current_user.id, plan_id=plan_id)


@router.post("/versions/{version_id}/restore", summary="Restore a previous valid timetable version safely")
def restore_plan_version(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    return planner_service.restore_version(db, current_user.id, version_id)


# ==============================================================================
# Study Sessions & Schedules (Daily / Weekly / Monthly / Calendar CRUD)
# ==============================================================================

@router.get("/sessions", response_model=List[StudySessionRead], summary="Retrieve study sessions filtered by date range, subject, or status")
def list_study_sessions(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    subject_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.list_sessions(
        db,
        current_user.id,
        start_date=start_date,
        end_date=end_date,
        subject_id=subject_id,
        status_filter=status_filter,
    )


@router.get("/schedule/daily", response_model=List[StudySessionRead], summary="Get daily study schedule")
def get_daily_schedule(
    target_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    setting = availability_service.get_or_create_settings(db, current_user.id)
    d = target_date or availability_service.get_student_today(setting)
    return planner_service.list_sessions(db, current_user.id, start_date=d, end_date=d)


@router.get("/schedule/weekly", response_model=List[StudySessionRead], summary="Get 7-day weekly study schedule")
def get_weekly_schedule(
    start_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    setting = availability_service.get_or_create_settings(db, current_user.id)
    s = start_date or availability_service.get_student_today(setting)
    return planner_service.list_sessions(db, current_user.id, start_date=s, end_date=s + timedelta(days=6))


@router.get("/schedule/monthly", response_model=List[StudySessionRead], summary="Get 30-day monthly study schedule")
def get_monthly_schedule(
    start_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    setting = availability_service.get_or_create_settings(db, current_user.id)
    s = start_date or availability_service.get_student_today(setting)
    return planner_service.list_sessions(db, current_user.id, start_date=s, end_date=s + timedelta(days=29))


@router.post("/sessions", response_model=StudySessionRead, status_code=status.HTTP_201_CREATED, summary="Create a manual study session")
def create_manual_session(
    payload: StudySessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.create_manual_session(db, current_user.id, payload)


@router.put("/sessions/{session_id}", response_model=StudySessionRead, summary="Update or move a study session")
def update_study_session(
    session_id: int,
    payload: StudySessionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.update_session(db, current_user.id, session_id, payload)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an uncompleted study session")
def delete_study_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    planner_service.delete_session(db, current_user.id, session_id)


@router.post("/sessions/{session_id}/action", response_model=StudySessionRead, summary="Perform adaptive session lifecycle action")
def perform_session_action(
    session_id: int,
    payload: StudySessionStatusAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.perform_session_action(db, current_user.id, session_id, payload)


# ==============================================================================
# Self-Healing Rescheduling
# ==============================================================================

@router.post("/reschedule/detect-missed", response_model=List[StudySessionRead], summary="Detect overdue unfinished study sessions")
def detect_missed_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    self_healing_service.detect_missed_sessions(db, current_user.id)
    return planner_service.list_sessions(db, current_user.id, status_filter="missed", detect_overdue=False)


@router.get("/reschedule/proposals", response_model=List[ReschedulingProposalRead], summary="List self-healing rescheduling proposals")
def list_rescheduling_proposals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list(
        db.execute(
            select(ReschedulingProposal)
            .where(ReschedulingProposal.user_id == current_user.id)
            .order_by(ReschedulingProposal.created_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )


@router.post("/reschedule/propose", response_model=ReschedulingProposalRead, status_code=status.HTTP_201_CREATED, summary="Generate self-healing rescheduling proposal")
def generate_reschedule_proposal(
    payload: RescheduleTriggerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return self_healing_service.generate_rescheduling_proposal(
        db=db,
        user_id=current_user.id,
        trigger_reason=payload.trigger_reason,
        affected_session_ids=payload.affected_session_ids,
        horizon_days=payload.horizon_days,
    )


@router.post("/reschedule/{proposal_id}/approve", response_model=ReschedulingProposalRead, summary="Approve and apply self-healing rescheduling proposal")
def approve_reschedule_proposal(
    proposal_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return self_healing_service.approve_proposal(db, current_user.id, proposal_id)


@router.post("/reschedule/{proposal_id}/reject", response_model=ReschedulingProposalRead, summary="Reject self-healing rescheduling proposal")
def reject_reschedule_proposal(
    proposal_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return self_healing_service.reject_proposal(db, current_user.id, proposal_id)


# ==============================================================================
# Spaced Repetition Revisions
# ==============================================================================

@router.get("/revisions", response_model=List[RevisionScheduleRead], summary="List spaced repetition revision schedules")
def list_revision_schedules(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return revision_service.list_revisions(db, current_user.id, status_filter=status_filter)


@router.post("/revisions/{revision_id}/complete", summary="Mark spaced repetition review completed and schedule confidence-adjusted next interval")
def complete_revision_schedule(
    revision_id: int,
    payload: RevisionCompleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    return revision_service.complete_revision(
        db=db,
        user_id=current_user.id,
        revision_id=revision_id,
        confidence_rating=payload.confidence_rating,
        schedule_next=payload.schedule_next,
    )


# ==============================================================================
# Focus Timer Integration
# ==============================================================================

@router.post("/focus-timer/start", response_model=FocusTimerLogRead, status_code=status.HTTP_201_CREATED, summary="Start focus timer log linked to subject/topic/session")
def start_focus_timer(
    payload: FocusTimerStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.start_focus_timer(db, current_user.id, payload)


@router.post("/focus-timer/{timer_id}/update", response_model=FocusTimerLogRead, summary="Update, pause, resume, complete, or stop focus timer")
def update_focus_timer(
    timer_id: int,
    payload: FocusTimerUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.update_focus_timer(db, current_user.id, timer_id, payload)


@router.get("/focus-timer/logs", response_model=List[FocusTimerLogRead], summary="List recent focus timer logs")
def list_focus_logs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return planner_service.list_focus_logs(db, current_user.id, limit=limit)


# ==============================================================================
# In-App Scheduling Notifications
# ==============================================================================

@router.get("/notifications", response_model=List[NotificationRead], summary="Get genuine in-app scheduling notifications")
def list_notifications(
    sync: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return notification_service.list_notifications(db, current_user.id, sync=sync)


@router.post("/notifications/{notification_id}/read", response_model=NotificationRead, summary="Mark notification as read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return notification_service.mark_read(db, current_user.id, notification_id)


@router.post("/notifications/read-all", summary="Mark all unread scheduling notifications as read")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    count = notification_service.mark_all_read(db, current_user.id)
    return {"marked_read": count}
