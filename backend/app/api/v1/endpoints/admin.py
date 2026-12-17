"""
Administrative and Institutional Governance Endpoints for StudyOrbit AI.
Provides real PostgreSQL telemetry, paginated student management, and account status controls.
Protected strictly by Role-Based Access Control (require_role(['admin'])).
"""

from datetime import datetime, timedelta, timezone
import math
import re
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.db.session import check_db_connection, get_db
from app.models.refresh_token import RefreshToken
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.academic import (
    SubjectUnit,
    SubjectTopic,
    UploadedDocument,
    SyllabusExtractionJob,
)
from app.models.assessment import Assessment, AssessmentAttempt, VivaSession
from app.models.governance import AdminAnnouncement
from app.models.learning import TutorConversation, TutorMessage
from app.models.scheduling import Notification, StudySession
from app.models.study_plan import StudyPlan
from app.models.user import User
from app.models.workflow import AIUsageEvent, AIWorkflow, AgentExecutionRecord
from app.schemas.admin import (
    AdminAgentUsageItem,
    AdminAIProviderErrorItem,
    AdminAIUsageDetailResponse,
    AdminAnnouncementCreate,
    AdminAnnouncementListResponse,
    AdminAnnouncementRead,
    AdminAnnouncementUpdate,
    AdminAssessmentTelemetry,
    AdminAuditLogListResponse,
    AdminAuditLogRead,
    AdminChartPoint,
    AdminDashboardAnalyticsResponse,
    AdminDocumentTelemetry,
    AdminRecentActivityItem,
    AdminSystemStats,
    AdminUserDetailResponse,
    AdminUserItem,
    AdminUserListResponse,
    AdminUserStatusUpdateRequest,
    AdminUserSubjectSummary,
)
from app.services.announcement_service import announcement_service
from app.services.audit_service import audit_service
from app.schemas.workflow import (
    AdminAIMonitoringTelemetry,
    AgentCardStatus,
    InteractiveGraphResponse,
    WorkflowStartRequest,
    WorkflowStatusResponse,
)
from app.schemas.scheduling import AdminSchedulingTelemetry
from app.schemas.learning import AdminTutorMonitoringTelemetry
from app.schemas.learning_twin import AdminLearningTwinMonitoring
from app.schemas.phase10 import AdminPhase10Monitoring
from app.services.workflow_service import workflow_service
from app.services.planner_service import planner_service
from app.services.learning_studio_service import learning_studio_service
from app.services.assessment_service import assessment_service
from app.services.learning_twin_service import learning_twin_service
from app.schemas.admin_settings import (
    AdminAiConfigRead,
    AdminAiConfigUpdate,
    AdminAvatarPayload,
    AdminChangePasswordRequest,
    AdminNotificationPreferences,
    AdminProfileRead,
    AdminProfileUpdate,
    AdminSessionsResponse,
    AdminSystemInfoRead,
    PlatformSettingsRead,
    PlatformSettingsUpdate,
)
from app.schemas.auth import MessageResponse
from app.services.admin_settings_service import admin_settings_service

router = APIRouter(
    prefix="/admin",
    tags=["Administration & Governance"],
    dependencies=[Depends(require_role(["admin"]))],
)


@router.get(
    "/stats",
    response_model=AdminSystemStats,
    status_code=status.HTTP_200_OK,
    summary="Get real-time platform telemetry and database statistics",
)
def get_admin_system_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminSystemStats:
    """
    Returns authentic system metrics calculated directly from PostgreSQL.
    Strictly forbidden for non-admin accounts.
    """
    total_users = db.scalar(select(func.count(User.id))) or 0
    total_students = db.scalar(select(func.count(User.id)).where(User.role == "student")) or 0
    total_admins = db.scalar(select(func.count(User.id)).where(User.role == "admin")) or 0
    active_users = db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
    inactive_users = total_users - active_users

    completed_onboarding = db.scalar(
        select(func.count(StudentProfile.id)).where(
            StudentProfile.onboarding_completed.is_(True)
        )
    ) or 0

    db_healthy, latency, _ = check_db_connection()

    # Query recent genuine student registrations from PostgreSQL
    recent_student_records = db.execute(
        select(User).where(User.role == "student").order_by(User.id.desc()).limit(5)
    ).scalars().all()

    recent_students = []
    for s in recent_student_records:
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == s.id)
        ).scalar_one_or_none()

        subjects_count = 0
        if profile:
            subjects_count = db.scalar(
                select(func.count(StudentSubject.id)).where(
                    StudentSubject.profile_id == profile.id
                )
            ) or 0

        recent_students.append(
            AdminUserItem(
                id=s.id,
                email=s.email,
                full_name=s.full_name,
                role=s.role,
                is_active=s.is_active,
                created_at=s.created_at,
                course=profile.course if profile else None,
                university=profile.university if profile else None,
                semester=profile.semester if profile else None,
                target_gpa=profile.target_gpa if profile else None,
                onboarding_completed=profile.onboarding_completed if profile else False,
                enrolled_subjects_count=subjects_count,
            )
        )

    settings = get_settings()
    now_utc = datetime.now(timezone.utc).isoformat()
    health_status = "healthy" if db_healthy else "degraded"

    return AdminSystemStats(
        total_users=total_users,
        total_students=total_students,
        total_admins=total_admins,
        active_users=active_users,
        inactive_users=inactive_users,
        completed_onboarding_count=completed_onboarding,
        database_connected=db_healthy,
        database_latency_ms=round(latency * 1000, 2),
        backend_version="0.1.0",
        backend_system_health=health_status,
        database_name=settings.POSTGRES_DB,
        server_time=now_utc,
        recent_students=recent_students,
    )


@router.get(
    "/users",
    response_model=AdminUserListResponse,
    status_code=status.HTTP_200_OK,
    summary="Paginated and searchable directory of registered user accounts",
)
def list_users(
    search: Optional[str] = Query(None, description="Search by email or full name"),
    role: Optional[str] = Query(None, description="Filter by role: student or admin"),
    is_active: Optional[bool] = Query(None, description="Filter by account active status"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminUserListResponse:
    """
    Lists registered users from PostgreSQL with search, role filters, and pagination.
    """
    query = select(User)

    if search:
        search_term = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.email.ilike(search_term),
                User.full_name.ilike(search_term),
            )
        )

    if role:
        query = query.where(User.role == role.strip().lower())

    if is_active is not None:
        query = query.where(User.is_active == is_active)

    # Count total matching
    count_query = select(func.count()).select_from(query.subquery())
    total = db.scalar(count_query) or 0

    # Paginate and order by newest first
    offset = (page - 1) * limit
    users = db.execute(
        query.order_by(User.id.desc()).offset(offset).limit(limit)
    ).scalars().all()

    user_ids = [u.id for u in users]
    profiles_by_uid: Dict[int, StudentProfile] = {}
    subjects_count_by_pid: Dict[int, int] = {}

    if user_ids:
        profile_rows = (
            db.execute(select(StudentProfile).where(StudentProfile.user_id.in_(user_ids)))
            .scalars()
            .all()
        )
        profiles_by_uid = {p.user_id: p for p in profile_rows}
        profile_ids = [p.id for p in profile_rows]
        if profile_ids:
            subj_counts = db.execute(
                select(StudentSubject.profile_id, func.count(StudentSubject.id))
                .where(StudentSubject.profile_id.in_(profile_ids))
                .group_by(StudentSubject.profile_id)
            ).all()
            subjects_count_by_pid = {int(pid): int(cnt) for pid, cnt in subj_counts if pid is not None}

    items = []
    for u in users:
        profile = profiles_by_uid.get(u.id)
        subjects_count = subjects_count_by_pid.get(profile.id, 0) if profile else 0

        items.append(
            AdminUserItem(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                role=u.role,
                is_active=u.is_active,
                created_at=u.created_at,
                course=profile.course if profile else None,
                university=profile.university if profile else None,
                semester=profile.semester if profile else None,
                target_gpa=profile.target_gpa if profile else None,
                onboarding_completed=profile.onboarding_completed if profile else False,
                enrolled_subjects_count=subjects_count,
            )
        )

    total_pages = math.ceil(total / limit) if total > 0 else 1

    return AdminUserListResponse(
        users=items,
        total=total,
        page=page,
        limit=limit,
        pages=total_pages,
    )


@router.get(
    "/users/{user_id}",
    response_model=AdminUserDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authorized student/admin profile details (zero secrets or private chats)",
)
def get_user_detail(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminUserDetailResponse:
    """
    Returns authorized institutional overview of a student's academic standing,
    enrolled subject summaries, and aggregate learning counts.
    Strictly omits passwords, password hashes, tokens, private chats, and raw file contents.
    """
    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not user:
        raise AppException(
            message=f"User with ID {user_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="USER_NOT_FOUND",
        )

    profile = db.execute(
        select(StudentProfile).where(StudentProfile.user_id == user.id)
    ).scalar_one_or_none()

    subjects: List[AdminUserSubjectSummary] = []
    if profile:
        subj_rows = db.execute(
            select(StudentSubject)
            .where(StudentSubject.profile_id == profile.id)
            .order_by(StudentSubject.id.asc())
        ).scalars().all()
        for s in subj_rows:
            ex_date = s.exam_date.isoformat() if getattr(s.exam_date, "isoformat", None) else (str(s.exam_date) if s.exam_date else None)
            subjects.append(
                AdminUserSubjectSummary(
                    id=s.id,
                    subject_code=s.code,
                    subject_name=s.name,
                    credits=float(s.credits or 0.0),
                    difficulty_level=s.difficulty,
                    exam_date=ex_date,
                    target_completion_percentage=100,
                )
            )

    docs_count = int(
        db.scalar(select(func.count(UploadedDocument.id)).where(UploadedDocument.user_id == user.id)) or 0
    )
    plans_count = int(
        db.scalar(select(func.count(StudyPlan.id)).where(StudyPlan.user_id == user.id)) or 0
    )
    assessments_count = int(
        db.scalar(
            select(func.count(AssessmentAttempt.id)).where(
                AssessmentAttempt.user_id == user.id,
                AssessmentAttempt.status.in_(["submitted", "evaluated"]),
            )
        ) or 0
    )
    tutor_sessions_count = int(
        db.scalar(select(func.count(TutorConversation.id)).where(TutorConversation.user_id == user.id)) or 0
    )

    from app.models.scheduling import StudentAvailabilitySetting
    avail = db.execute(
        select(StudentAvailabilitySetting).where(StudentAvailabilitySetting.user_id == user.id)
    ).scalar_one_or_none()

    standing = "Inactive" if not user.is_active else (
        "Enrolled & Active" if (profile and profile.onboarding_completed) else "Onboarding Pending"
    )

    return AdminUserDetailResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        course=profile.course if profile else None,
        university=profile.university if profile else None,
        semester=profile.semester if profile else None,
        target_gpa=profile.target_gpa if profile else None,
        academic_standing=standing,
        onboarding_completed=profile.onboarding_completed if profile else False,
        daily_study_hours_target=float(profile.daily_available_hours) if profile else None,
        time_zone=avail.timezone if avail else None,
        enrolled_subjects_count=len(subjects),
        subjects=subjects,
        documents_count=docs_count,
        study_plans_count=plans_count,
        assessments_completed_count=assessments_count,
        tutor_sessions_count=tutor_sessions_count,
    )


@router.patch(
    "/users/{user_id}/status",
    response_model=AdminUserItem,
    status_code=status.HTTP_200_OK,
    summary="Activate or deactivate a user account",
)
def update_user_status(
    user_id: int,
    payload: AdminUserStatusUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminUserItem:
    """
    Toggles user active state.
    Prevents administrators from deactivating themselves or the last remaining admin.
    Revokes refresh sessions when an account is deactivated and records an audit entry.
    """
    if user_id == current_user.id and not payload.is_active:
        raise AppException(
            message="Administrators cannot deactivate their own account.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="SELF_DEACTIVATION_PROHIBITED",
        )

    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not user:
        raise AppException(
            message=f"User with ID {user_id} not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="USER_NOT_FOUND",
        )

    if user.role == "admin" and not payload.is_active:
        other_active_admins = db.scalar(
            select(func.count(User.id)).where(
                User.role == "admin",
                User.is_active.is_(True),
                User.id != user.id,
            )
        ) or 0
        if other_active_admins == 0:
            raise AppException(
                message="Cannot deactivate the last remaining active administrator account.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="LAST_ADMIN_LOCKOUT",
            )

    prev_state = bool(user.is_active)
    user.is_active = payload.is_active

    if not payload.is_active:
        # Revoke all active refresh sessions to immediately terminate login sessions
        db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update(
            {"is_revoked": True}
        )

    ip_addr = request.client.host if request.client else None
    audit_service.record_action(
        db,
        admin_user=current_user,
        action_type="user_activated" if payload.is_active else "user_deactivated",
        target_type="user",
        target_id=str(user.id),
        summary=f"{'Activated' if payload.is_active else 'Deactivated'} {user.role} account {user.email}",
        details={"previous_is_active": prev_state, "new_is_active": payload.is_active, "target_role": user.role},
        ip_address=ip_addr,
    )

    db.commit()
    db.refresh(user)

    profile = db.execute(
        select(StudentProfile).where(StudentProfile.user_id == user.id)
    ).scalar_one_or_none()

    subjects_count = 0
    if profile:
        subjects_count = db.scalar(
            select(func.count(StudentSubject.id)).where(
                StudentSubject.profile_id == profile.id
            )
        ) or 0

    return AdminUserItem(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        course=profile.course if profile else None,
        university=profile.university if profile else None,
        semester=profile.semester if profile else None,
        target_gpa=profile.target_gpa if profile else None,
        onboarding_completed=profile.onboarding_completed if profile else False,
        enrolled_subjects_count=subjects_count,
    )


# -----------------------------------------------------------------------------
# Module 2: Dedicated Administrator Profile Endpoints
# -----------------------------------------------------------------------------

@router.get(
    "/profile",
    response_model=AdminProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Get current administrator profile information",
)
def get_admin_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminProfileRead:
    """
    Returns authentic administrator profile information.
    Zero fictional details; role is strictly read-only.
    """
    return admin_settings_service.get_or_create_admin_profile(db, current_user)


@router.put(
    "/profile",
    response_model=AdminProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Update current administrator profile details",
)
def update_admin_profile(
    payload: AdminProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminProfileRead:
    """
    Updates administrative details. Role is strictly immutable.
    """
    return admin_settings_service.update_admin_profile(db, current_user, payload)


@router.post(
    "/profile/avatar",
    response_model=AdminProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Upload or update administrator profile picture",
)
def update_admin_avatar(
    payload: AdminAvatarPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminProfileRead:
    """
    Sets avatar URL / base64 string on administrator profile.
    """
    return admin_settings_service.update_avatar(db, current_user, payload.avatar_url)


@router.delete(
    "/profile/avatar",
    response_model=AdminProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Remove administrator profile picture",
)
def remove_admin_avatar(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminProfileRead:
    """
    Removes profile picture, reverting to dynamic initials avatar.
    """
    return admin_settings_service.remove_avatar(db, current_user)


# -----------------------------------------------------------------------------
# Module 3: Account Security & Active Session Management
# -----------------------------------------------------------------------------

@router.post(
    "/security/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change administrator password with current password verification",
)
def change_admin_password(
    payload: AdminChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    """
    Verifies current password, updates Argon2id hash, and revokes other sessions.
    """
    admin_settings_service.change_password(db, current_user, payload)
    return MessageResponse(message="Password updated successfully. Other active sessions revoked.")


@router.get(
    "/security/sessions",
    response_model=AdminSessionsResponse,
    status_code=status.HTTP_200_OK,
    summary="List active administrator sessions",
)
def list_admin_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminSessionsResponse:
    """
    Lists real active cryptographic refresh sessions for this administrator.
    """
    return admin_settings_service.get_active_sessions(db, current_user)


@router.post(
    "/security/revoke-other-sessions",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Terminate other active login sessions",
)
def revoke_other_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    """
    Revokes other active refresh tokens for the authenticated administrator.
    """
    count = admin_settings_service.revoke_other_sessions(db, current_user)
    return MessageResponse(message=f"Successfully revoked {count} other active session(s).")


# -----------------------------------------------------------------------------
# Module 4: Platform Operational Configuration
# -----------------------------------------------------------------------------

@router.get(
    "/platform/settings",
    response_model=PlatformSettingsRead,
    status_code=status.HTTP_200_OK,
    summary="Get platform operational configuration",
)
def get_platform_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PlatformSettingsRead:
    """
    Returns platform settings (app name, language, maintenance mode, registration toggle).
    """
    return admin_settings_service.get_platform_settings(db)


@router.put(
    "/platform/settings",
    response_model=PlatformSettingsRead,
    status_code=status.HTTP_200_OK,
    summary="Update platform operational configuration",
)
def update_platform_settings(
    payload: PlatformSettingsUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PlatformSettingsRead:
    """
    Updates platform operational parameters in PostgreSQL.
    """
    ip_addr = request.client.host if request.client else None
    return admin_settings_service.update_platform_settings(db, current_user, payload, ip_address=ip_addr)


# -----------------------------------------------------------------------------
# Module 5: AI Provider & Engine Configuration
# -----------------------------------------------------------------------------

@router.get(
    "/ai/config",
    response_model=AdminAiConfigRead,
    status_code=status.HTTP_200_OK,
    summary="Get AI provider and model configuration",
)
def get_ai_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAiConfigRead:
    """
    Returns AI provider models and execution limits. Never exposes API keys.
    """
    return admin_settings_service.get_ai_config(db)


@router.put(
    "/ai/config",
    response_model=AdminAiConfigRead,
    status_code=status.HTTP_200_OK,
    summary="Update AI provider, model, and quota settings",
)
def update_ai_config(
    payload: AdminAiConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAiConfigRead:
    """
    Updates AI provider and model quotas in PostgreSQL.
    """
    return admin_settings_service.update_ai_config(db, current_user, payload)


# -----------------------------------------------------------------------------
# Module 7: Notification Preferences
# -----------------------------------------------------------------------------

@router.get(
    "/notifications/preferences",
    response_model=AdminNotificationPreferences,
    status_code=status.HTTP_200_OK,
    summary="Get administrator notification preferences",
)
def get_notification_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminNotificationPreferences:
    """
    Retrieves administrator notification dispatch preferences.
    """
    return admin_settings_service.get_notification_preferences(db, current_user)


@router.put(
    "/notifications/preferences",
    response_model=AdminNotificationPreferences,
    status_code=status.HTTP_200_OK,
    summary="Update administrator notification preferences",
)
def update_notification_preferences(
    payload: AdminNotificationPreferences,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminNotificationPreferences:
    """
    Updates administrator notification dispatch preferences in PostgreSQL.
    """
    return admin_settings_service.update_notification_preferences(db, current_user, payload)


# -----------------------------------------------------------------------------
# Module 6: System Information & Verified Backup Telemetry
# -----------------------------------------------------------------------------

@router.get(
    "/system/info",
    response_model=AdminSystemInfoRead,
    status_code=status.HTTP_200_OK,
    summary="Get detailed live system telemetry and verified backup status",
)
def get_system_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminSystemInfoRead:
    """
    Returns live PostgreSQL health, ping latency, version, and verified database backups.
    Sensitive credentials and connection strings are completely excluded.
    """
    return admin_settings_service.get_system_info(db)


@router.get(
    "/document-telemetry",
    response_model=AdminDocumentTelemetry,
    status_code=status.HTTP_200_OK,
    summary="Get aggregated Phase 4 document processing telemetry for administrators",
)
def get_document_telemetry(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminDocumentTelemetry:
    """
    Aggregates document counts, types, processing status, and storage size across the platform.
    Private student document text and confidential syllabus contents are strictly excluded.
    """
    if current_user.role != "admin":
        raise AppException("Access forbidden: Administrator privileges required.", status_code=403)

    total_docs = db.scalar(select(func.count(UploadedDocument.id))) or 0
    total_subjects = db.scalar(select(func.count(StudentSubject.id))) or 0
    total_units = db.scalar(select(func.count(SubjectUnit.id))) or 0
    total_topics = db.scalar(select(func.count(SubjectTopic.id))) or 0
    total_storage = db.scalar(select(func.sum(UploadedDocument.file_size_bytes))) or 0
    scanned_count = db.scalar(select(func.count(UploadedDocument.id)).where(UploadedDocument.is_scanned.is_(True))) or 0

    # Group by file_type
    type_rows = db.execute(
        select(UploadedDocument.file_type, func.count(UploadedDocument.id)).group_by(UploadedDocument.file_type)
    ).all()
    by_type = {r[0]: r[1] for r in type_rows}

    # Group by status
    status_rows = db.execute(
        select(UploadedDocument.status, func.count(UploadedDocument.id)).group_by(UploadedDocument.status)
    ).all()
    by_status = {r[0]: r[1] for r in status_rows}

    total_jobs = db.scalar(select(func.count(SyllabusExtractionJob.id))) or 0
    success_jobs = db.scalar(
        select(func.count(SyllabusExtractionJob.id)).where(
            SyllabusExtractionJob.status.in_(["review_ready", "completed"])
        )
    ) or 0

    return AdminDocumentTelemetry(
        total_documents_uploaded=total_docs,
        total_subjects_managed=total_subjects,
        total_units_extracted=total_units,
        total_topics_extracted=total_topics,
        total_storage_bytes=total_storage,
        documents_by_type=by_type,
        documents_by_status=by_status,
        scanned_documents_count=scanned_count,
        total_extraction_jobs=total_jobs,
        successful_extraction_jobs=success_jobs,
    )


@router.get(
    "/ai-monitoring",
    response_model=AdminAIMonitoringTelemetry,
    summary="Retrieve system-wide Multi-Agent AI telemetry and provider stats",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_ai_monitoring_telemetry(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns aggregated AI system metrics (token usage, costs, agent execution counts)
    strictly protected by Administrator RBAC.
    """
    return workflow_service.get_admin_telemetry(db)


@router.get(
    "/scheduling-monitoring",
    response_model=AdminSchedulingTelemetry,
    summary="Retrieve aggregated Phase 6 study planner & self-healing telemetry",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_scheduling_monitoring_telemetry(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns genuine aggregated scheduling metrics (generated plans, approved plans,
    completed/missed sessions, rescheduling proposals) without exposing private student data.
    """
    return planner_service.get_admin_scheduling_telemetry(db)


@router.get(
    "/tutor-monitoring",
    response_model=AdminTutorMonitoringTelemetry,
    summary="Retrieve aggregated Phase 7 AI Tutor, Hybrid RAG & Learning Studio telemetry",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_tutor_monitoring_telemetry(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns genuine aggregated AI Tutor, document chunk/embedding, notes, flashcards,
    and error telemetry without exposing private student conversations or documents.
    """
    return learning_studio_service.get_admin_tutor_monitoring(db)


@router.get(
    "/assessment-monitoring",
    response_model=AdminAssessmentTelemetry,
    summary="Retrieve aggregated Phase 8 assessment, mock exam, and AI viva telemetry",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_assessment_monitoring_telemetry(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns genuine aggregated assessment, question bank, viva, and AI error metrics
    strictly protecting private student answers and documents.
    """
    return assessment_service.get_admin_assessment_telemetry(db)


@router.get(
    "/workflows/agents/status",
    response_model=List[AgentCardStatus],
    summary="Retrieve live platform-wide AI agent card statuses (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_admin_agent_statuses(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns live operational status, last execution status, and telemetry for all 10 specialized agents
    across the platform with student queries redacted.
    """
    return workflow_service.get_agent_card_statuses(db=db, user_id=None, redact_private=True)


@router.get(
    "/workflows",
    response_model=List[WorkflowStatusResponse],
    summary="List recent system-wide multi-agent workflow executions (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def list_admin_workflows(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns recent AI workflow execution logs for Administrative monitoring.
    Private student requests, documents, and outputs are strictly redacted; only
    curated admin demonstration runs show non-sensitive prompt details.
    """
    return workflow_service.list_admin_workflows(db=db, skip=skip, limit=limit)


@router.get(
    "/workflows/provider/health",
    summary="Verify AI provider connectivity and active model configuration (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_admin_provider_health(
    current_admin: User = Depends(get_current_user),
):
    """Checks active AI provider connectivity for Administrator diagnostics."""
    from app.agents.llm_factory import check_ai_provider_connectivity
    return check_ai_provider_connectivity()


@router.get(
    "/workflows/{workflow_id}/graph",
    response_model=InteractiveGraphResponse,
    summary="Retrieve interactive LangGraph topology and execution trace (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_admin_workflow_graph(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """Returns graph topology and trace steps for Admin visualization (student PII redacted)."""
    wf_param = None if workflow_id == "live" else workflow_id
    return workflow_service.get_admin_interactive_graph(db=db, workflow_id=wf_param)


@router.post(
    "/workflows/demonstrate",
    response_model=WorkflowStatusResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute a curated non-sensitive multi-agent workflow demonstration (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def start_admin_demo_workflow(
    req: WorkflowStartRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Runs a genuine live LangGraph multi-agent orchestration using non-sensitive
    demonstration topics for system testing and academic project evaluation.
    """
    return workflow_service.start_admin_demo_workflow(
        db=db, admin_user_id=current_admin.id, request=req
    )


@router.post(
    "/workflows/{workflow_id}/retry",
    response_model=WorkflowStatusResponse,
    summary="Retry a multi-agent workflow safely from Admin Command Center (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def retry_admin_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """Retries an admin workflow safely without exposing private student input."""
    res = workflow_service.retry_admin_workflow(
        db=db, admin_user_id=current_admin.id, workflow_id=workflow_id
    )
    if not res:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="WORKFLOW_NOT_FOUND",
            message=f"Workflow '{workflow_id}' not found.",
        )
    return res


@router.get(
    "/learning-twin-monitoring",
    response_model=AdminLearningTwinMonitoring,
    summary="Retrieve anonymized Phase 9 Learning Twin & Analytics operational metrics (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_admin_learning_twin_monitoring(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns strictly aggregated Digital Learning Twin job counts, durations, and event totals
    without exposing individual student learning profiles or academic records.
    """
    return learning_twin_service.get_admin_learning_twin_telemetry(db)


@router.get(
    "/phase10-monitoring",
    response_model=AdminPhase10Monitoring,
    summary="Retrieve anonymized Phase 10 Knowledge Graph, Exam Survival & Past Paper operational metrics (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def get_admin_phase10_monitoring(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user),
):
    """
    Returns strictly anonymized aggregate Phase 10 operational metrics without exposing
    any student syllabus files, knowledge graph contents, past papers, or study notes.
    """
    from app.models.knowledge_graph import (
        KnowledgeGraphGenerationRun,
        KnowledgeGraphNode,
        KnowledgeGraphRelationship,
        LearningPathProposal,
    )
    from app.models.exam_survival import (
        AdvancedFocusSession,
        ExamSurvivalPlan,
        ExtractedPastQuestion,
        PastPaperAnalysisRecord,
        RevisionKit,
    )
    from app.models.workflow import AIWorkflow

    total_runs = db.scalar(select(func.count(KnowledgeGraphGenerationRun.id))) or 0
    failed_runs = db.scalar(
        select(func.count(KnowledgeGraphGenerationRun.id)).where(
            KnowledgeGraphGenerationRun.status == "failed"
        )
    ) or 0
    rel_val_failures = db.scalar(
        select(func.coalesce(func.sum(KnowledgeGraphGenerationRun.validation_failures_count), 0))
    ) or 0
    total_nodes = db.scalar(select(func.count(KnowledgeGraphNode.id))) or 0
    total_rels = db.scalar(select(func.count(KnowledgeGraphRelationship.id))) or 0
    paths_gen = db.scalar(select(func.count(LearningPathProposal.id))) or 0
    surv_gen = db.scalar(select(func.count(ExamSurvivalPlan.id))) or 0
    kits_gen = db.scalar(select(func.count(RevisionKit.id))) or 0
    papers_cnt = db.scalar(select(func.count(PastPaperAnalysisRecord.id))) or 0
    ext_qs = db.scalar(select(func.count(ExtractedPastQuestion.id))) or 0
    focus_cnt = db.scalar(select(func.count(AdvancedFocusSession.id))) or 0
    wf_cnt = db.scalar(
        select(func.count(AIWorkflow.id)).where(
            AIWorkflow.workflow_type.in_(["knowledge_graph", "exam_survival"])
        )
    ) or 0

    return AdminPhase10Monitoring(
        knowledge_graphs_generated=int(total_runs),
        graph_generation_failures=int(failed_runs),
        relationship_validation_failures=int(rel_val_failures),
        total_graph_nodes=int(total_nodes),
        total_graph_relationships=int(total_rels),
        learning_paths_generated=int(paths_gen),
        exam_survival_plans_generated=int(surv_gen),
        revision_kits_generated=int(kits_gen),
        past_paper_analyses=int(papers_cnt),
        extracted_past_questions=int(ext_qs),
        advanced_focus_sessions=int(focus_cnt),
        related_workflow_executions=int(wf_cnt),
    )


# -----------------------------------------------------------------------------
# Phase 11: Advanced Admin Dashboard Analytics, Honest AI Usage, Announcements & Audit Logs
# -----------------------------------------------------------------------------

def _scrub_secret_error_text(msg: Optional[str]) -> str:
    if not msg:
        return "Provider execution error"
    cleaned = re.sub(r"AIza[0-9A-Za-z\-_]{12,}", "[REDACTED_API_KEY]", msg)
    cleaned = re.sub(r"sk-[0-9A-Za-z\-_]{12,}", "[REDACTED_API_KEY]", cleaned)
    cleaned = re.sub(r"Bearer\s+[0-9A-Za-z\.\-_]{10,}", "Bearer [REDACTED]", cleaned, flags=re.IGNORECASE)
    return cleaned[:280]


@router.get(
    "/dashboard-analytics",
    response_model=AdminDashboardAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Comprehensive database-backed analytics & activity charts for Admin Dashboard",
)
def get_admin_dashboard_analytics(
    days: Optional[int] = Query(30, ge=1, le=365, description="Lookback window in days; omit for all time"),
    all_time: bool = Query(False, description="Set true to query across full platform history"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminDashboardAnalyticsResponse:
    now_utc = datetime.now(timezone.utc)
    effective_days = None if all_time else days
    cutoff = (now_utc - timedelta(days=effective_days)) if effective_days is not None else None

    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    total_students = int(db.scalar(select(func.count(User.id)).where(User.role == "student")) or 0)
    active_users = int(db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0)
    inactive_users = total_users - active_users

    doc_q = select(func.count(UploadedDocument.id))
    plan_q = select(func.count(StudyPlan.id))
    assess_q = select(func.count(Assessment.id))
    quiz_q = select(func.count(AssessmentAttempt.id)).where(AssessmentAttempt.status.in_(["submitted", "evaluated"]))
    mock_q = (
        select(func.count(AssessmentAttempt.id))
        .join(Assessment, AssessmentAttempt.assessment_id == Assessment.id)
        .where(
            AssessmentAttempt.status.in_(["submitted", "evaluated"]),
            Assessment.mode == "mock_exam",
        )
    )
    viva_q = select(func.count(VivaSession.id)).where(VivaSession.status == "completed")
    tutor_sess_q = select(func.count(TutorConversation.id))
    tutor_msg_q = select(func.count(TutorMessage.id))
    wf_total_q = select(func.count(AIWorkflow.id))
    wf_ok_q = select(func.count(AIWorkflow.id)).where(AIWorkflow.status == "completed")
    wf_fail_q = select(func.count(AIWorkflow.id)).where(AIWorkflow.status == "failed")

    if cutoff is not None:
        doc_q = doc_q.where(UploadedDocument.created_at >= cutoff)
        plan_q = plan_q.where(StudyPlan.created_at >= cutoff)
        assess_q = assess_q.where(Assessment.created_at >= cutoff)
        quiz_q = quiz_q.where(AssessmentAttempt.created_at >= cutoff)
        mock_q = mock_q.where(AssessmentAttempt.created_at >= cutoff)
        viva_q = viva_q.where(VivaSession.created_at >= cutoff)
        tutor_sess_q = tutor_sess_q.where(TutorConversation.created_at >= cutoff)
        tutor_msg_q = tutor_msg_q.where(TutorMessage.created_at >= cutoff)
        wf_total_q = wf_total_q.where(AIWorkflow.created_at >= cutoff)
        wf_ok_q = wf_ok_q.where(AIWorkflow.created_at >= cutoff)
        wf_fail_q = wf_fail_q.where(AIWorkflow.created_at >= cutoff)

    total_wf = int(db.scalar(wf_total_q) or 0)
    ok_wf = int(db.scalar(wf_ok_q) or 0)
    fail_wf = int(db.scalar(wf_fail_q) or 0)
    success_rate = round((ok_wf / total_wf) * 100, 1) if total_wf > 0 else 0.0

    # Time-series buckets across the selected window (capped cleanly at 14 chart points for readability)
    bucket_days = effective_days if effective_days is not None else 30
    step_days = 1 if bucket_days <= 14 else (3 if bucket_days <= 45 else 7)
    num_buckets = max(1, min(14, math.ceil(bucket_days / step_days)))
    start_date = (now_utc - timedelta(days=num_buckets * step_days - 1)).date()

    buckets: Dict[str, AdminChartPoint] = {}
    ordered_keys: List[str] = []
    for i in range(num_buckets):
        b_start = start_date + timedelta(days=i * step_days)
        key = b_start.isoformat()
        ordered_keys.append(key)
        buckets[key] = AdminChartPoint(
            date=key,
            label=b_start.strftime("%b %d"),
        )

    def _assign_bucket(ts: Optional[datetime]) -> Optional[AdminChartPoint]:
        if ts is None:
            return None
        d = ts.date() if isinstance(ts, datetime) else ts
        delta = (d - start_date).days
        if delta < 0:
            return None
        idx = min(num_buckets - 1, delta // step_days)
        return buckets.get(ordered_keys[idx])

    range_start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    for wf_ts, wf_status in db.execute(
        select(AIWorkflow.created_at, AIWorkflow.status).where(AIWorkflow.created_at >= range_start_dt)
    ).all():
        pt = _assign_bucket(wf_ts)
        if pt:
            pt.ai_workflows += 1
            if wf_status == "failed":
                pt.failures += 1

    for (doc_ts,) in db.execute(
        select(UploadedDocument.created_at).where(UploadedDocument.created_at >= range_start_dt)
    ).all():
        pt = _assign_bucket(doc_ts)
        if pt:
            pt.documents_uploaded += 1

    for (sess_date,) in db.execute(
        select(StudySession.scheduled_date).where(
            StudySession.scheduled_date >= start_date,
            StudySession.status == "completed",
        )
    ).all():
        pt = _assign_bucket(datetime.combine(sess_date, datetime.min.time(), tzinfo=timezone.utc))
        if pt:
            pt.study_sessions_completed += 1

    for (att_ts,) in db.execute(
        select(AssessmentAttempt.created_at).where(
            AssessmentAttempt.created_at >= range_start_dt,
            AssessmentAttempt.status.in_(["submitted", "evaluated"]),
        )
    ).all():
        pt = _assign_bucket(att_ts)
        if pt:
            pt.assessments_completed += 1

    for (tm_ts,) in db.execute(
        select(TutorMessage.created_at).where(TutorMessage.created_at >= range_start_dt)
    ).all():
        pt = _assign_bucket(tm_ts)
        if pt:
            pt.tutor_messages += 1

    # Agent execution breakdown (single aggregated SQL query, no N+1)
    agent_rows = db.execute(
        select(
            AgentExecutionRecord.agent_name,
            func.count(AgentExecutionRecord.id),
            func.avg(AgentExecutionRecord.duration_ms),
            func.count(case((AgentExecutionRecord.status == "failed", 1))),
        )
        .group_by(AgentExecutionRecord.agent_name)
    ).all()
    agent_breakdown = [
        {
            "agent_name": ag_name,
            "executions": int(cnt or 0),
            "failed": int(failed_cnt or 0),
            "avg_duration_ms": round(float(avg_ms or 0.0), 1),
        }
        for ag_name, cnt, avg_ms, failed_cnt in agent_rows
    ]

    # Recent activity feed from genuine platform events
    recent_activity: List[AdminRecentActivityItem] = []
    recent_wfs = db.execute(
        select(AIWorkflow).order_by(AIWorkflow.created_at.desc()).limit(5)
    ).scalars().all()
    for wf in recent_wfs:
        recent_activity.append(
            AdminRecentActivityItem(
                id=f"wf-{wf.id}",
                category="workflow",
                title=f"AI Workflow: {wf.workflow_type.replace('_', ' ').title()}",
                detail=f"Workflow #{wf.id[:8]} finished with status '{wf.status}'.",
                status=wf.status,
                timestamp=wf.created_at,
            )
        )
    recent_docs = db.execute(
        select(UploadedDocument).order_by(UploadedDocument.created_at.desc()).limit(4)
    ).scalars().all()
    for d in recent_docs:
        recent_activity.append(
            AdminRecentActivityItem(
                id=f"doc-{d.id}",
                category="document",
                title=f"Document Uploaded ({d.file_type.upper()})",
                detail=f"{d.filename} processed ({d.status}).",
                status=d.status,
                timestamp=d.created_at,
            )
        )
    recent_activity.sort(key=lambda item: item.timestamp, reverse=True)

    db_healthy, latency, _ = check_db_connection()
    unread_notifs = int(
        db.scalar(select(func.count(Notification.id)).where(Notification.is_read.is_(False))) or 0
    )
    active_announcements = int(
        db.scalar(select(func.count(AdminAnnouncement.id)).where(AdminAnnouncement.status == "published")) or 0
    )

    return AdminDashboardAnalyticsResponse(
        days=effective_days,
        total_users=total_users,
        total_students=total_students,
        active_users=active_users,
        inactive_users=inactive_users,
        total_documents=int(db.scalar(doc_q) or 0),
        total_study_plans=int(db.scalar(plan_q) or 0),
        total_assessments=int(db.scalar(assess_q) or 0),
        total_quizzes_completed=int(db.scalar(quiz_q) or 0),
        total_mock_exams_completed=int(db.scalar(mock_q) or 0),
        total_viva_completed=int(db.scalar(viva_q) or 0),
        total_tutor_sessions=int(db.scalar(tutor_sess_q) or 0),
        total_tutor_messages=int(db.scalar(tutor_msg_q) or 0),
        total_workflows=total_wf,
        successful_workflows=ok_wf,
        failed_workflows=fail_wf,
        workflow_success_rate=success_rate,
        unread_notifications_count=unread_notifs,
        active_announcements_count=active_announcements,
        chart_series=[buckets[k] for k in ordered_keys],
        agent_breakdown=agent_breakdown,
        recent_activity=recent_activity[:8],
        database_connected=db_healthy,
        database_latency_ms=round(latency * 1000, 2),
        backend_health="healthy" if db_healthy else "degraded",
    )


@router.get(
    "/ai-usage",
    response_model=AdminAIUsageDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Honest AI agent execution, error, and provider-reported token telemetry",
)
def get_admin_ai_usage(
    days: Optional[int] = Query(30, ge=1, le=365),
    all_time: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAIUsageDetailResponse:
    now_utc = datetime.now(timezone.utc)
    effective_days = None if all_time else days
    cutoff = (now_utc - timedelta(days=effective_days)) if effective_days is not None else None

    exec_q = select(AgentExecutionRecord)
    wf_q = select(AIWorkflow)
    usage_q = select(AIUsageEvent)
    if cutoff is not None:
        exec_q = exec_q.where(AgentExecutionRecord.started_at >= cutoff)
        wf_q = wf_q.where(AIWorkflow.created_at >= cutoff)
        usage_q = usage_q.where(AIUsageEvent.created_at >= cutoff)

    execs = list(db.execute(exec_q).scalars().all())
    wfs = list(db.execute(wf_q).scalars().all())
    usage_events = list(db.execute(usage_q).scalars().all())

    total_reqs = len(execs) if execs else len(wfs)
    succeeded_reqs = (
        sum(1 for e in execs if e.status == "completed")
        if execs
        else sum(1 for w in wfs if w.status == "completed")
    )
    failed_reqs = (
        sum(1 for e in execs if e.status == "failed")
        if execs
        else sum(1 for w in wfs if w.status == "failed")
    )
    success_rate = round((succeeded_reqs / total_reqs) * 100, 1) if total_reqs > 0 else 0.0
    durations = [e.duration_ms for e in execs if (e.duration_ms or 0) > 0]
    avg_latency_ms = round(sum(durations) / len(durations), 1) if durations else 0.0

    # Strictly check whether real provider token counts exist
    has_real_usage_rows = any((ev.total_tokens or 0) > 0 for ev in usage_events)
    if has_real_usage_rows:
        in_tok = sum(int(ev.prompt_tokens or 0) for ev in usage_events)
        out_tok = sum(int(ev.completion_tokens or 0) for ev in usage_events)
        tot_tok = sum(int(ev.total_tokens or 0) for ev in usage_events)
        cost_vals = [float(ev.estimated_cost_usd) for ev in usage_events if (ev.estimated_cost_usd or 0.0) > 0]
        pricing_avail = len(cost_vals) > 0
        est_cost = round(sum(cost_vals), 4) if pricing_avail else None
    else:
        in_tok = None
        out_tok = None
        tot_tok = None
        pricing_avail = False
        est_cost = None

    # Model breakdown from genuine AIUsageEvent rows
    model_map: Dict[str, Dict[str, Any]] = {}
    for ev in usage_events:
        entry = model_map.setdefault(
            ev.model_name,
            {"model_name": ev.model_name, "requests": 0, "total_tokens": 0},
        )
        entry["requests"] += 1
        entry["total_tokens"] += int(ev.total_tokens or 0)

    # Per-agent breakdown
    ag_map: Dict[str, Dict[str, Any]] = {}
    for e in execs:
        st = ag_map.setdefault(
            e.agent_name,
            {"executions": 0, "succeeded": 0, "failed": 0, "durations": []},
        )
        st["executions"] += 1
        if e.status == "completed":
            st["succeeded"] += 1
        elif e.status == "failed":
            st["failed"] += 1
        if (e.duration_ms or 0) > 0:
            st["durations"].append(e.duration_ms)

    agent_breakdown: List[AdminAgentUsageItem] = []
    for ag_name, st in sorted(ag_map.items()):
        ex_cnt = st["executions"]
        ag_tokens = [ev for ev in usage_events if ev.agent_name == ag_name and (ev.total_tokens or 0) > 0]
        agent_breakdown.append(
            AdminAgentUsageItem(
                agent_name=ag_name,
                executions=ex_cnt,
                succeeded=st["succeeded"],
                failed=st["failed"],
                success_rate=round((st["succeeded"] / ex_cnt) * 100, 1) if ex_cnt > 0 else 0.0,
                avg_duration_ms=round(sum(st["durations"]) / len(st["durations"]), 1) if st["durations"] else 0.0,
                provider_reported_input_tokens=sum(ev.prompt_tokens for ev in ag_tokens) if ag_tokens else None,
                provider_reported_output_tokens=sum(ev.completion_tokens for ev in ag_tokens) if ag_tokens else None,
            )
        )

    # Error & rate-limit tracking (secret-redacted)
    recent_errors: List[AdminAIProviderErrorItem] = []
    rate_limit_cnt = 0
    provider_err_cnt = 0
    for e in sorted(execs, key=lambda x: x.started_at, reverse=True):
        if e.status == "failed" or e.error_message:
            provider_err_cnt += 1
            err_txt = _scrub_secret_error_text(e.error_message)
            is_rl = any(tok in err_txt.lower() for tok in ("429", "quota", "rate limit", "resource_exhausted"))
            if is_rl:
                rate_limit_cnt += 1
            if len(recent_errors) < 12:
                recent_errors.append(
                    AdminAIProviderErrorItem(
                        id=e.id,
                        agent_name=e.agent_name,
                        model_used="gemini",
                        status=e.status,
                        error_message=err_txt,
                        is_rate_limit=is_rl,
                        created_at=e.started_at,
                    )
                )

    note = (
        "Token counts reflect provider-reported usage events recorded in PostgreSQL."
        if has_real_usage_rows
        else "Provider token counts or billing pricing metadata are not available for recorded runs; showing Not available rather than fabricated estimates."
    )

    return AdminAIUsageDetailResponse(
        days=effective_days,
        total_requests=total_reqs,
        succeeded_requests=succeeded_reqs,
        failed_requests=failed_reqs,
        success_rate=success_rate,
        avg_latency_ms=avg_latency_ms,
        provider_errors_count=provider_err_cnt,
        rate_limit_errors_count=rate_limit_cnt,
        token_metadata_available=has_real_usage_rows,
        pricing_available=pricing_avail,
        input_tokens=in_tok,
        output_tokens=out_tok,
        total_tokens=tot_tok,
        estimated_cost_usd=est_cost,
        metadata_note=note,
        model_breakdown=list(model_map.values()),
        agent_breakdown=agent_breakdown,
        recent_errors=recent_errors,
    )


@router.get(
    "/announcements",
    response_model=AdminAnnouncementListResponse,
    status_code=status.HTTP_200_OK,
    summary="List administrator announcements",
)
def list_announcements(
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAnnouncementListResponse:
    res = announcement_service.list_announcements(
        db, status_filter=status_filter, page=page, limit=limit
    )
    return AdminAnnouncementListResponse(
        announcements=[AdminAnnouncementRead.model_validate(a) for a in res["announcements"]],
        total=res["total"],
        page=res["page"],
        limit=res["limit"],
        pages=res["pages"],
    )


@router.post(
    "/announcements",
    response_model=AdminAnnouncementRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft or published announcement",
)
def create_announcement(
    payload: AdminAnnouncementCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAnnouncementRead:
    ip_addr = request.client.host if request.client else None
    ann = announcement_service.create_announcement(
        db,
        current_user,
        title=payload.title,
        content=payload.content,
        priority=payload.priority,
        target_audience=payload.target_audience,
        publish_at=payload.publish_at,
        expires_at=payload.expires_at,
        publish_now=payload.publish_now,
        ip_address=ip_addr,
    )
    return AdminAnnouncementRead.model_validate(ann)


@router.patch(
    "/announcements/{announcement_id}",
    response_model=AdminAnnouncementRead,
    status_code=status.HTTP_200_OK,
    summary="Update an announcement",
)
def update_announcement(
    announcement_id: int,
    payload: AdminAnnouncementUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAnnouncementRead:
    ip_addr = request.client.host if request.client else None
    ann = announcement_service.update_announcement(
        db,
        current_user,
        announcement_id,
        payload.model_dump(exclude_unset=True),
        ip_address=ip_addr,
    )
    return AdminAnnouncementRead.model_validate(ann)


@router.post(
    "/announcements/{announcement_id}/publish",
    response_model=AdminAnnouncementRead,
    status_code=status.HTTP_200_OK,
    summary="Publish an announcement and dispatch student notifications",
)
def publish_announcement(
    announcement_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAnnouncementRead:
    ip_addr = request.client.host if request.client else None
    res = announcement_service.publish_announcement(
        db, current_user, announcement_id, ip_address=ip_addr
    )
    ann = res["announcement"]
    out = AdminAnnouncementRead.model_validate(ann)
    out.dispatched_count = int(res.get("dispatched_notifications") or 0)
    return out


@router.post(
    "/announcements/{announcement_id}/archive",
    response_model=AdminAnnouncementRead,
    status_code=status.HTTP_200_OK,
    summary="Archive an announcement",
)
def archive_announcement(
    announcement_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAnnouncementRead:
    ip_addr = request.client.host if request.client else None
    ann = announcement_service.archive_announcement(
        db, current_user, announcement_id, ip_address=ip_addr
    )
    return AdminAnnouncementRead.model_validate(ann)


@router.get(
    "/audit-logs",
    response_model=AdminAuditLogListResponse,
    status_code=status.HTTP_200_OK,
    summary="List immutable administrator governance audit logs",
)
def list_admin_audit_logs(
    action_type: Optional[str] = Query(None),
    admin_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    days: Optional[int] = Query(None, ge=1, le=365),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AdminAuditLogListResponse:
    res = audit_service.list_audit_logs(
        db,
        action_type=action_type,
        admin_id=admin_id,
        search=search,
        days=days,
        page=page,
        limit=limit,
    )
    return AdminAuditLogListResponse(
        logs=[AdminAuditLogRead.model_validate(l) for l in res["logs"]],
        total=res["total"],
        page=res["page"],
        limit=res["limit"],
        pages=res["pages"],
    )






