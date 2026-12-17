"""
Pydantic schemas initialization.
Exports request, response, and domain validation models for StudyOrbit AI.
"""

from app.schemas.health import HealthCheckResponse, DatabaseHealthResponse, SystemStatusResponse
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.schemas.auth import (
    UserRegisterRequest,
    LoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirm,
    PasswordChangeRequest,
    UserSummary,
    MessageResponse,
)
from app.schemas.student_profile import (
    StudentProfileRead,
    StudentProfileUpdate,
    OnboardingSubmitRequest,
    SubjectEnrollmentSchema,
)
from app.schemas.admin import (
    AdminSystemStats,
    AdminUserItem,
    AdminUserListResponse,
    AdminUserStatusUpdateRequest,
)

__all__ = [
    "HealthCheckResponse",
    "DatabaseHealthResponse",
    "SystemStatusResponse",
    "UserCreate",
    "UserRead",
    "UserUpdate",
    "UserRegisterRequest",
    "LoginRequest",
    "TokenResponse",
    "RefreshTokenRequest",
    "PasswordResetRequest",
    "PasswordResetConfirm",
    "PasswordChangeRequest",
    "UserSummary",
    "MessageResponse",
    "StudentProfileRead",
    "StudentProfileUpdate",
    "OnboardingSubmitRequest",
    "SubjectEnrollmentSchema",
    "AdminSystemStats",
    "AdminUserItem",
    "AdminUserListResponse",
    "AdminUserStatusUpdateRequest",
]
