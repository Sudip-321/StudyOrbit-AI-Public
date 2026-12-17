"""
Pydantic Schemas for Institutional Administration & System Governance.
Defines schemas for real PostgreSQL telemetry, paginated user management, and account status updates.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class AdminUserItem(BaseModel):
    """Detailed view of a registered student or administrator."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    course: Optional[str] = None
    university: Optional[str] = None
    semester: Optional[str] = None
    target_gpa: Optional[float] = None
    onboarding_completed: bool = False
    enrolled_subjects_count: int = 0


class AdminSystemStats(BaseModel):
    """Real system telemetry and cohort metrics retrieved from PostgreSQL."""
    model_config = ConfigDict(from_attributes=True)

    total_users: int = Field(..., description="Total registered accounts in PostgreSQL")
    total_students: int = Field(..., description="Total student accounts")
    total_admins: int = Field(..., description="Total administrator accounts")
    active_users: int = Field(..., description="Number of active accounts")
    inactive_users: int = Field(..., description="Number of deactivated accounts")
    completed_onboarding_count: int = Field(..., description="Students who finished onboarding")
    database_connected: bool = Field(True, description="PostgreSQL connectivity status")
    database_latency_ms: float = Field(..., description="PostgreSQL query latency in ms")
    backend_version: str = Field("0.1.0", description="FastAPI application version")
    backend_system_health: str = Field("healthy", description="Overall backend system health status")
    database_name: str = Field("studyorbit_db", description="Active PostgreSQL database name")
    server_time: str = Field(..., description="Current ISO UTC server time")
    recent_students: List[AdminUserItem] = Field(default_factory=list, description="Recently registered students")


class AdminUserListResponse(BaseModel):
    """Paginated list of users for administration console."""
    users: List[AdminUserItem]
    total: int
    page: int
    limit: int
    pages: int


class AdminUserStatusUpdateRequest(BaseModel):
    """Payload to activate or deactivate an account."""
    is_active: bool


class AdminDocumentTelemetry(BaseModel):
    """Aggregated Phase 4 document processing and curriculum telemetry for administrators."""
    model_config = ConfigDict(from_attributes=True)

    total_documents_uploaded: int = 0
    total_subjects_managed: int = 0
    total_units_extracted: int = 0
    total_topics_extracted: int = 0
    total_storage_bytes: int = 0
    documents_by_type: dict = Field(default_factory=dict)
    documents_by_status: dict = Field(default_factory=dict)
    scanned_documents_count: int = 0
    total_extraction_jobs: int = 0
    successful_extraction_jobs: int = 0


class AdminAssessmentTelemetry(BaseModel):
    """Aggregated Phase 8 Assessment, Mock Exam & AI Viva telemetry (zero private student data)."""
    model_config = ConfigDict(from_attributes=True)

    total_generated_assessments: int = 0
    total_completed_quiz_attempts: int = 0
    total_completed_mock_exams: int = 0
    total_viva_sessions: int = 0
    completed_viva_sessions: int = 0
    total_question_bank_items: int = 0
    assessment_generation_failures: int = 0
    evaluation_failures: int = 0
    average_generation_duration_ms: float = 0.0
    total_assessment_tokens_used: int = 0
    provider_quota_errors: int = 0
    active_speech_technology: str = "Browser Web Speech API + Text Fallback (Client-side)"


class AdminUserSubjectSummary(BaseModel):
    """Authorized summary of a student's enrolled subject (no private notes/chat)."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_code: str
    subject_name: str
    credits: float
    difficulty_level: str
    exam_date: Optional[str] = None
    target_completion_percentage: int = 100


class AdminUserDetailResponse(BaseModel):
    """Authorized student/admin profile details for administrator inspection."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    course: Optional[str] = None
    university: Optional[str] = None
    semester: Optional[str] = None
    target_gpa: Optional[float] = None
    academic_standing: str = "Active"
    onboarding_completed: bool = False
    daily_study_hours_target: Optional[float] = None
    time_zone: Optional[str] = None
    enrolled_subjects_count: int = 0
    subjects: List[AdminUserSubjectSummary] = Field(default_factory=list)
    documents_count: int = 0
    study_plans_count: int = 0
    assessments_completed_count: int = 0
    tutor_sessions_count: int = 0


class AdminChartPoint(BaseModel):
    """Single bucket in admin activity/usage time-series charts."""
    date: str
    label: str
    ai_workflows: int = 0
    documents_uploaded: int = 0
    study_sessions_completed: int = 0
    assessments_completed: int = 0
    tutor_messages: int = 0
    failures: int = 0


class AdminRecentActivityItem(BaseModel):
    """Real platform activity event derived from database records."""
    id: str
    category: str
    title: str
    detail: str
    status: str = "completed"
    timestamp: datetime


class AdminDashboardAnalyticsResponse(BaseModel):
    """Comprehensive database-backed analytics for Admin Dashboard & Analytics views."""
    days: Optional[int] = 30
    total_users: int = 0
    total_students: int = 0
    active_users: int = 0
    inactive_users: int = 0
    total_documents: int = 0
    total_study_plans: int = 0
    total_assessments: int = 0
    total_quizzes_completed: int = 0
    total_mock_exams_completed: int = 0
    total_viva_completed: int = 0
    total_tutor_sessions: int = 0
    total_tutor_messages: int = 0
    total_workflows: int = 0
    successful_workflows: int = 0
    failed_workflows: int = 0
    workflow_success_rate: float = 0.0
    unread_notifications_count: int = 0
    active_announcements_count: int = 0
    chart_series: List[AdminChartPoint] = Field(default_factory=list)
    agent_breakdown: List[Dict[str, Any]] = Field(default_factory=list)
    recent_activity: List[AdminRecentActivityItem] = Field(default_factory=list)
    database_connected: bool = True
    database_latency_ms: float = 0.0
    backend_health: str = "healthy"


class AdminAgentUsageItem(BaseModel):
    """Real execution telemetry for one AI agent."""
    agent_name: str
    executions: int = 0
    succeeded: int = 0
    failed: int = 0
    success_rate: float = 0.0
    avg_duration_ms: float = 0.0
    provider_reported_input_tokens: Optional[int] = None
    provider_reported_output_tokens: Optional[int] = None


class AdminAIProviderErrorItem(BaseModel):
    """Recorded AI execution or provider rate-limit error (never contains API keys)."""
    id: int
    agent_name: str
    model_used: str
    status: str
    error_message: str
    is_rate_limit: bool = False
    created_at: datetime


class AdminAIUsageDetailResponse(BaseModel):
    """Honest AI Usage telemetry — nullable tokens/costs when provider metadata is unavailable."""
    days: Optional[int] = 30
    total_requests: int = 0
    succeeded_requests: int = 0
    failed_requests: int = 0
    success_rate: float = 0.0
    avg_latency_ms: float = 0.0
    provider_errors_count: int = 0
    rate_limit_errors_count: int = 0
    token_metadata_available: bool = False
    pricing_available: bool = False
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    metadata_note: str = "Provider token usage is reported only when returned by the LLM API."
    model_breakdown: List[Dict[str, Any]] = Field(default_factory=list)
    agent_breakdown: List[AdminAgentUsageItem] = Field(default_factory=list)
    recent_errors: List[AdminAIProviderErrorItem] = Field(default_factory=list)


class AdminAnnouncementCreate(BaseModel):
    """Payload to create a draft or immediately published announcement."""
    title: str = Field(..., min_length=3, max_length=255)
    content: str = Field(..., min_length=5, max_length=4000)
    priority: str = Field("normal", pattern="^(low|normal|high|urgent)$")
    target_audience: str = Field(
        "all_students",
        pattern="^(all_students|active_students|onboarding_pending|onboarding_completed)$",
    )
    publish_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    publish_now: bool = False


class AdminAnnouncementUpdate(BaseModel):
    """Payload to edit an existing draft or published announcement."""
    title: Optional[str] = Field(None, min_length=3, max_length=255)
    content: Optional[str] = Field(None, min_length=5, max_length=4000)
    priority: Optional[str] = Field(None, pattern="^(low|normal|high|urgent)$")
    target_audience: Optional[str] = Field(
        None,
        pattern="^(all_students|active_students|onboarding_pending|onboarding_completed)$",
    )
    publish_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class AdminAnnouncementRead(BaseModel):
    """Persisted announcement view."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    priority: str
    status: str
    target_audience: str
    publish_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    archived_at: Optional[datetime] = None
    dispatched_count: int = 0
    created_by_user_id: Optional[int] = None
    published_by_user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class AdminAnnouncementListResponse(BaseModel):
    """Paginated announcement listing."""
    announcements: List[AdminAnnouncementRead]
    total: int
    page: int
    limit: int
    pages: int


class AdminAuditLogRead(BaseModel):
    """Immutable administrator audit trail entry."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    admin_user_id: Optional[int] = None
    admin_email: str
    action_type: str
    target_type: str
    target_id: Optional[str] = None
    summary: str
    details_json: Dict[str, Any] = Field(default_factory=dict)
    ip_address: Optional[str] = None
    created_at: datetime


class AdminAuditLogListResponse(BaseModel):
    """Paginated audit log response."""
    logs: List[AdminAuditLogRead]
    total: int
    page: int
    limit: int
    pages: int

