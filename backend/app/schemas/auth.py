"""
Authentication and Authorization Pydantic Schemas for StudyOrbit AI.
Enforces strict input validation, strong password standards, and safe token schemas.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserRegisterRequest(BaseModel):
    """
    Public student self-registration schema.
    Public registration as an administrator is explicitly prohibited.
    """
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255, description="Student's legal or preferred name")
    password: str = Field(..., min_length=8, max_length=128, description="Password (minimum 8 characters)")
    course: Optional[str] = Field("B.Tech Computer Science & Engineering", max_length=255)
    university: Optional[str] = Field("", max_length=255)
    semester: Optional[str] = Field("7th Semester", max_length=50)
    academic_year: Optional[str] = Field("Final Year", max_length=50)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v.strip()) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        return v


class LoginRequest(BaseModel):
    """
    Standard email and password login request.
    """
    email: EmailStr
    password: str = Field(..., min_length=1)


class UserSummary(BaseModel):
    """
    Safe public user representation.
    """
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    is_email_verified: bool = False
    onboarding_completed: bool = False
    avatar_url: Optional[str] = ""
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """
    OAuth2-compatible Bearer token response with short-lived access token and refresh token.
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserSummary
    message: Optional[str] = None


class VerifyEmailRequest(BaseModel):
    """
    Email verification token submission schema.
    """
    token: str = Field(..., min_length=10, description="Email verification token from verification link")


class VerifyEmailResponse(BaseModel):
    """
    Response schema after successful email verification.
    """
    success: bool = True
    message: str
    user: UserSummary


class ResendVerificationRequest(BaseModel):
    """
    Request to resend an email verification link.
    """
    email: EmailStr


class ResendVerificationResponse(BaseModel):
    """
    Response schema for verification email resend request.
    """
    success: bool = True
    message: str
    cooldown_seconds: Optional[int] = 60


class RefreshTokenRequest(BaseModel):
    """
    Refresh token submission to exchange for a new short-lived access token.
    """
    refresh_token: str = Field(..., min_length=10)


class PasswordResetRequest(BaseModel):
    """
    Initiates a password reset workflow by sending an expiring single-use token.
    """
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """
    Submits an expiring single-use reset token and new replacement password.
    """
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v.strip()) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        return v


class PasswordChangeRequest(BaseModel):
    """
    Authenticated user password change with current password confirmation.
    """
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(None, min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password_strength(cls, v: str) -> str:
        if len(v.strip()) < 8:
            raise ValueError("New password must be at least 8 characters long.")
        return v


class ActiveSessionItem(BaseModel):
    """Genuine database-tracked refresh token session."""
    id: int
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    is_current: bool = False


class ActiveSessionsResponse(BaseModel):
    """List of genuine active refresh sessions for the authenticated user."""
    total_active_sessions: int
    sessions: List[ActiveSessionItem]


class MessageResponse(BaseModel):
    """
    Standard operational message response.
    """
    success: bool = True
    message: str
    details: Optional[dict] = None


class AuthConfigResponse(BaseModel):
    """
    Public authentication feature configuration for frontend state.
    """
    email_verification_required: bool
    password_reset_enabled: bool
    registration_enabled: bool
