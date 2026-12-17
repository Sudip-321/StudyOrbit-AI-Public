"""
Authentication and Authorization Endpoints for StudyOrbit AI.
Implements student registration, login, refresh rotation, logout, and password reset.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ActiveSessionsResponse,
    UserRegisterRequest,
    LoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    PasswordChangeRequest,
    PasswordResetRequest,
    PasswordResetConfirm,
    UserSummary,
    MessageResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
    ResendVerificationRequest,
    ResendVerificationResponse,
    AuthConfigResponse,
)
from app.core.config import get_settings
from app.services.auth_service import auth_service
from app.services.profile_service import profile_service

router = APIRouter(prefix="/auth", tags=["Authentication & Security"])


@router.get(
    "/config",
    response_model=AuthConfigResponse,
    status_code=status.HTTP_200_OK,
    summary="Get public authentication feature flags and configuration",
)
def get_auth_config(db: Session = Depends(get_db)) -> AuthConfigResponse:
    """
    Returns public authentication feature flags for dynamic UI adjustment.
    """
    from sqlalchemy import select
    from app.models.platform_settings import PlatformSettings
    settings = get_settings()
    platform_cfg = db.execute(select(PlatformSettings).where(PlatformSettings.id == 1)).scalar_one_or_none()
    registration_enabled = platform_cfg.allow_student_registration if platform_cfg else True

    return AuthConfigResponse(
        email_verification_required=settings.EMAIL_VERIFICATION_REQUIRED,
        password_reset_enabled=settings.PASSWORD_RESET_ENABLED,
        registration_enabled=registration_enabled,
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=10, window_seconds=60))],
    summary="Register a new student account",
)
def register_student(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Public student self-registration endpoint.
    - Validates email and password complexity
    - Hashes password using Argon2id
    - Automatically provisions default student profile
    - Issues short-lived access token and refresh token
    - NOTE: Registration as an administrator is strictly prohibited
    """
    _, tokens = auth_service.register_student(db, payload)
    return tokens


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60))],
    summary="Authenticate with email and password",
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Authenticates students and administrators.
    - Verifies Argon2 password hash
    - Issues short-lived JWT access token
    - Issues cryptographic refresh token persisted with SHA-256 in PostgreSQL
    """
    user_agent = request.headers.get("user-agent")
    client_ip = request.client.host if request.client else "127.0.0.1"
    return auth_service.authenticate_user(
        db, payload, user_agent=user_agent, ip_address=client_ip
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Renew short-lived access token using refresh token",
)
def refresh_token(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Exchanges an active refresh token for a newly signed access token.
    Validates token expiration and checks that it has not been revoked.
    """
    return auth_service.refresh_access_token(db, payload.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke active refresh token and terminate session",
)
def logout(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """
    Revokes the submitted refresh token in PostgreSQL.
    Terminates the client session on the server.
    """
    auth_service.revoke_refresh_token(db, payload.refresh_token)
    return MessageResponse(
        success=True,
        message="Session terminated successfully. Token revoked.",
    )


@router.post(
    "/password-reset-request",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_rate_limit(max_requests=5, window_seconds=60))],
    summary="Request a password reset link",
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """
    Generates a secure 15-minute single-use password reset token.
    Dispatches a reset link to the user via the configured email provider.
    Account existence is not leaked to prevent enumeration.
    """
    origin = request.headers.get("origin") or "http://localhost:5173"
    auth_service.request_password_reset(db, payload.email, base_url=origin)
    return MessageResponse(
        success=True,
        message="If an active account exists with that email, a password reset link has been dispatched.",
    )


@router.post(
    "/password-reset-confirm",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_rate_limit(max_requests=5, window_seconds=60))],
    summary="Set new password using single-use reset token",
)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """
    Validates the single-use token, re-hashes the new password with Argon2,
    and invalidates all existing user refresh sessions for security.
    """
    auth_service.confirm_password_reset(db, payload)
    return MessageResponse(
        success=True,
        message="Password updated successfully. All previous sessions have been revoked.",
    )


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_rate_limit(max_requests=10, window_seconds=60))],
    summary="Verify account email address using single-use cryptographic token",
)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> VerifyEmailResponse:
    """
    Consumes a single-use email verification token on POST (never on GET).
    - Prevents automated email security pre-fetchers from prematurely consuming tokens
    - Marks user.is_email_verified = True and records timestamp
    - Dispatches verification confirmation email
    """
    origin = request.headers.get("origin")
    verified_user = auth_service.verify_email(db, payload.token, base_url=origin)

    if verified_user.role == "admin":
        from app.services.admin_settings_service import admin_settings_service
        admin_prof = admin_settings_service.get_or_create_admin_profile(db, verified_user)
        avatar = admin_prof.avatar_url or ""
        onboarding_done = True
    else:
        profile = profile_service.get_or_create_profile(db, verified_user.id)
        avatar = profile.avatar_url or ""
        onboarding_done = profile.onboarding_completed

    summary = UserSummary(
        id=verified_user.id,
        email=verified_user.email,
        full_name=verified_user.full_name,
        role=verified_user.role,
        is_active=verified_user.is_active,
        is_email_verified=verified_user.is_email_verified,
        onboarding_completed=onboarding_done,
        avatar_url=avatar,
        created_at=verified_user.created_at,
    )

    return VerifyEmailResponse(
        success=True,
        message="Email verified successfully! Your StudyOrbit AI account is now active.",
        user=summary,
    )


@router.post(
    "/resend-verification",
    response_model=ResendVerificationResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_rate_limit(max_requests=5, window_seconds=60))],
    summary="Resend verification email with 60-second cooldown protection",
)
def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ResendVerificationResponse:
    """
    Dispatches a new single-use verification link to the provided email.
    - Protected by sliding-window rate limit and 60-second per-user cooldown
    - Emits a generic response regardless of whether the account exists to prevent enumeration
    """
    origin = request.headers.get("origin")
    auth_service.resend_verification_email(db, payload.email, base_url=origin)
    return ResendVerificationResponse(
        success=True,
        message="If an unverified account exists with that email address, a verification link has been dispatched.",
        cooldown_seconds=60,
    )


@router.get(
    "/me",
    response_model=UserSummary,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated student or admin identity",
)
def get_current_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSummary:
    """
    Returns current authenticated identity and profile status.
    Protected route requiring valid Bearer access token.
    """
    if current_user.role == "admin":
        from app.services.admin_settings_service import admin_settings_service
        admin_prof = admin_settings_service.get_or_create_admin_profile(db, current_user)
        return UserSummary(
            id=current_user.id,
            email=current_user.email,
            full_name=current_user.full_name,
            role=current_user.role,
            is_active=current_user.is_active,
            is_email_verified=current_user.is_email_verified,
            onboarding_completed=True,
            avatar_url=admin_prof.avatar_url or "",
            created_at=current_user.created_at,
        )

    profile = profile_service.get_or_create_profile(db, current_user.id)
    return UserSummary(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        is_email_verified=current_user.is_email_verified,
        onboarding_completed=profile.onboarding_completed,
        avatar_url=profile.avatar_url or "",
        created_at=current_user.created_at,
    )


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(check_rate_limit(max_requests=10, window_seconds=300))],
    summary="Change authenticated user's password securely",
)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """
    Changes the authenticated student or admin password after verifying current password,
    blocking password reuse, and revoking other active refresh sessions.
    """
    current_refresh = request.headers.get("X-Refresh-Token")
    revoked = auth_service.change_password(
        db=db,
        user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        confirm_password=payload.confirm_password,
        current_refresh_token=current_refresh,
    )
    return MessageResponse(
        success=True,
        message="Password updated successfully.",
        details={"revoked_other_sessions": revoked},
    )


@router.get(
    "/sessions",
    response_model=ActiveSessionsResponse,
    status_code=status.HTTP_200_OK,
    summary="List genuine active refresh-token sessions for authenticated user",
)
def get_my_active_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActiveSessionsResponse:
    current_refresh = request.headers.get("X-Refresh-Token")
    sessions = auth_service.get_active_sessions(db, current_user.id, current_refresh_token=current_refresh)
    return ActiveSessionsResponse(total_active_sessions=len(sessions), sessions=sessions)


@router.post(
    "/sessions/revoke-others",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Sign out from other active sessions",
)
def revoke_other_my_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    current_refresh = request.headers.get("X-Refresh-Token")
    revoked = auth_service.revoke_other_sessions(db, current_user.id, current_refresh_token=current_refresh)
    return MessageResponse(
        success=True,
        message=f"Signed out of {revoked} other session(s).",
        details={"revoked_sessions": revoked},
    )
