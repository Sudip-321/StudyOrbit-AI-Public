"""
Pydantic Schemas for Administrator Settings, Profile, Platform Configuration, and Security.
Strict validation for administrative preferences, AI quotas, session management, and telemetry.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# -----------------------------------------------------------------------------
# Module 2: Administrator Profile Schemas
# -----------------------------------------------------------------------------

class AdminProfileRead(BaseModel):
    """Authenticated administrator profile information."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    email: EmailStr
    full_name: str
    role: str = Field("admin", description="Immutable read-only role")
    designation: str = Field("System Administrator", description="Official administrative title")
    organization: str = Field("StudyOrbit AI", description="Institutional affiliation")
    time_zone: str = Field("Asia/Kolkata", description="Configured time zone")
    preferred_language: str = Field("en", description="Preferred UI language")
    avatar_url: Optional[str] = Field("", description="Custom profile photo URL or base64")
    phone_number: Optional[str] = Field(None, description="Contact number")
    notification_preferences: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class AdminProfileUpdate(BaseModel):
    """Payload for updating administrator profile details. Role cannot be altered."""
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    designation: Optional[str] = Field(None, min_length=2, max_length=255)
    organization: Optional[str] = Field(None, min_length=2, max_length=255)
    time_zone: Optional[str] = Field(None, max_length=100)
    preferred_language: Optional[str] = Field(None, max_length=10)
    phone_number: Optional[str] = Field(None, max_length=50)


class AdminAvatarPayload(BaseModel):
    """Base64 or secure URL for profile picture."""
    avatar_url: str = Field(..., description="Data URL or HTTPS avatar string")


# -----------------------------------------------------------------------------
# Module 3: Account Security & Session Management Schemas
# -----------------------------------------------------------------------------

class AdminChangePasswordRequest(BaseModel):
    """Secure password change with current password validation."""
    current_password: str = Field(..., min_length=1, description="Current password for verification")
    new_password: str = Field(..., min_length=8, max_length=128, description="New strong password")
    confirm_password: str = Field(..., min_length=8, max_length=128, description="Matching confirmation")


class AdminSessionItem(BaseModel):
    """Active cryptographic session tracking."""
    id: int
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    is_current: bool = False


class AdminSessionsResponse(BaseModel):
    """List of active login sessions for the administrator."""
    total_active_sessions: int
    sessions: List[AdminSessionItem]


# -----------------------------------------------------------------------------
# Module 4: Platform Configuration Schemas
# -----------------------------------------------------------------------------

class PlatformSettingsRead(BaseModel):
    """Institutional system settings."""
    model_config = ConfigDict(from_attributes=True)

    app_name: str
    default_language: str
    default_time_zone: str
    allow_student_registration: bool
    maintenance_mode: bool
    system_email_notifications: bool
    max_upload_file_size_mb: int = 20
    allowed_upload_extensions: List[str] = Field(default_factory=lambda: ["pdf", "docx", "txt"])
    updated_at: datetime


class PlatformSettingsUpdate(BaseModel):
    """Payload to modify platform-level operational parameters."""
    app_name: Optional[str] = Field(None, min_length=2, max_length=255)
    default_language: Optional[str] = Field(None, max_length=10)
    default_time_zone: Optional[str] = Field(None, max_length=100)
    allow_student_registration: Optional[bool] = None
    maintenance_mode: Optional[bool] = None
    system_email_notifications: Optional[bool] = None
    max_upload_file_size_mb: Optional[int] = Field(None, ge=1, le=50)
    allowed_upload_extensions: Optional[List[str]] = None


# -----------------------------------------------------------------------------
# Module 5: AI Configuration Schemas
# -----------------------------------------------------------------------------

class AdminAiProviderInfo(BaseModel):
    """Provider status and capability summary (no keys exposed)."""
    provider_id: str
    display_name: str
    is_active: bool
    is_configured: bool
    available_models: List[str]
    status_label: str


class AdminAiConfigRead(BaseModel):
    """AI engine settings and quota configuration without secrets."""
    default_provider: str
    default_model: str
    enabled_providers: List[str] = Field(default_factory=lambda: ["gemini"])
    approved_gemini_models: List[str] = Field(
        default_factory=lambda: [
            "gemini-3.1-flash-lite-preview",
            "gemini-flash-lite-latest",
            "gemini-3-flash-preview",
        ]
    )
    approved_openai_models: List[str] = Field(default_factory=list)
    live_discovered_gemini_models: List[str] = Field(default_factory=list)
    live_discovery_status: str = "configured"
    live_discovery_detail: str = ""
    daily_request_limit_per_user: int
    execution_timeout_seconds: int
    ai_service_active: bool
    is_provider_configured: bool
    available_providers: List[AdminAiProviderInfo]


class AdminAiConfigUpdate(BaseModel):
    """Payload to tune AI models, approved catalog lists, and quotas."""
    default_provider: Optional[str] = None
    default_model: Optional[str] = None
    enabled_providers: Optional[List[str]] = None
    approved_gemini_models: Optional[List[str]] = None
    approved_openai_models: Optional[List[str]] = None
    daily_request_limit_per_user: Optional[int] = Field(None, ge=10, le=1000)
    execution_timeout_seconds: Optional[int] = Field(None, ge=10, le=300)
    ai_service_active: Optional[bool] = None


# -----------------------------------------------------------------------------
# Module 6 & 7: Notification Preferences & System Telemetry
# -----------------------------------------------------------------------------

class AdminNotificationPreferences(BaseModel):
    """Notification dispatch preferences for administrators."""
    notify_new_registrations: bool = True
    notify_system_errors: bool = True
    notify_security_alerts: bool = True
    notify_failed_ai_workflows: bool = True
    notify_weekly_health_reports: bool = False


class AdminBackupInfo(BaseModel):
    """Verified database backup metadata."""
    filename: str
    size_bytes: int
    size_kb: float
    created_at: str
    status: str = "verified"


class AdminSystemInfoRead(BaseModel):
    """Live system telemetry and verified backup status."""
    backend_availability: str
    postgresql_connectivity: bool
    database_name: str
    database_latency_ms: float
    application_version: str
    environment: str
    server_time: str
    alembic_revision: Optional[str] = None
    table_count: Optional[int] = None
    latest_backup: Optional[AdminBackupInfo] = None
