"""
Authentication & Authorization Service for StudyOrbit AI.
Implements Argon2 password hashing, short-lived JWT access tokens,
refresh token lifecycle with DB revocation, and secure password reset.
"""

import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
from sqlalchemy import select, update, desc
from sqlalchemy.orm import Session
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.core.security import (
    hash_password,
    verify_password,
    hash_token,
    create_access_token,
    generate_secure_opaque_token,
    generate_password_reset_token,
)
from app.models.user import User
from app.models.student_profile import StudentProfile
from app.models.refresh_token import RefreshToken
from app.models.password_reset import PasswordResetToken
from app.models.email_verification_token import EmailVerificationToken
from app.schemas.auth import (
    UserRegisterRequest,
    LoginRequest,
    TokenResponse,
    UserSummary,
    PasswordResetConfirm,
)
from app.services.email_service import email_service

settings = get_settings()
logger = get_logger("studyorbit.auth_service")


class AuthService:
    """
    Handles student registration, authentication, token rotation, and password resets.
    """

    @staticmethod
    def register_student(
        db: Session,
        payload: UserRegisterRequest,
    ) -> Tuple[User, TokenResponse]:
        """
        Registers a new student account.
        Enforces unique email and creates initial linked student profile.
        Public registration is strictly constrained to the 'student' role.
        """
        normalized_email = payload.email.lower().strip()

        # Check platform settings for student registration
        from app.models.platform_settings import PlatformSettings
        platform_cfg = db.execute(
            select(PlatformSettings).where(PlatformSettings.id == 1)
        ).scalar_one_or_none()
        if platform_cfg and not platform_cfg.allow_student_registration:
            raise AppException(
                message="Student registration is currently suspended by the platform administrator.",
                status_code=status.HTTP_403_FORBIDDEN,
                code="REGISTRATION_DISABLED",
            )

        # Check for duplicate email
        existing_user = db.execute(
            select(User).where(User.email == normalized_email)
        ).scalar_one_or_none()

        if existing_user:
            raise AppException(
                message="An account with this email address already exists.",
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_EMAIL",
                details={"email": normalized_email},
            )

        # Hash password with Argon2
        hashed = hash_password(payload.password)

        # Requirement 7: Truth in data - do not falsely mark unverified email addresses as verified
        is_verified = False

        # Create User entity with guaranteed 'student' role
        user = User(
            email=normalized_email,
            full_name=payload.full_name.strip(),
            hashed_password=hashed,
            role="student",  # Never allow admin role through public registration
            academic_level=payload.academic_year or "Undergraduate",
            is_active=True,
            is_superuser=False,
            is_email_verified=False,
            email_verified_at=None,
        )
        db.add(user)
        db.flush()  # Flush to acquire user.id

        # Create linked 1-to-1 StudentProfile
        profile = StudentProfile(
            user_id=user.id,
            course=payload.course or "B.Tech Computer Science & Engineering",
            university=payload.university or "",
            semester=payload.semester or "7th Semester",
            academic_year=payload.academic_year or "Final Year",
            onboarding_completed=False,
        )
        db.add(profile)
        db.flush()

        if settings.EMAIL_VERIFICATION_REQUIRED:
            # Generate verification token and dispatch verification email
            raw_verify, _ = AuthService.generate_email_verification_token(
                db=db,
                user_id=user.id,
                purpose="student_verification",
            )
            db.commit()
            db.refresh(user)

            email_service.send_verification_email(
                to_email=user.email,
                user_name=user.full_name,
                verification_token=raw_verify,
                role="student",
            )

            summary = UserSummary(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                role=user.role,
                is_active=user.is_active,
                is_email_verified=False,
                onboarding_completed=False,
                avatar_url="",
                created_at=user.created_at,
            )

            tokens = TokenResponse(
                access_token="",
                refresh_token="",
                token_type="bearer",
                expires_in_seconds=0,
                user=summary,
                message="Account created successfully. A verification link has been sent to your email address.",
            )
            logger.info(f"Student registered (verification required): {user.email} (ID: {user.id})")
            return user, tokens

        # Verification not required: issue initial access and refresh tokens directly (Requirement 2)
        raw_refresh, token_hash, expires_at = generate_secure_opaque_token()
        refresh_entity = RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            is_revoked=False,
        )
        db.add(refresh_entity)
        db.commit()
        db.refresh(user)

        access_token = create_access_token(subject=str(user.id), role=user.role)

        summary = UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_email_verified=False,  # Truth in data: not falsely marked as verified
            onboarding_completed=False,
            avatar_url="",
            created_at=user.created_at,
        )

        tokens = TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            token_type="bearer",
            expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=summary,
            message="Account created successfully. You are now logged in.",
        )

        logger.info(f"Student account registered (login granted): {user.email} (ID: {user.id})")
        return user, tokens

    @staticmethod
    def authenticate_user(
        db: Session,
        payload: LoginRequest,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> TokenResponse:
        """
        Validates credentials and issues short-lived access and refresh tokens.
        """
        normalized_email = payload.email.lower().strip()
        user = db.execute(
            select(User).where(User.email == normalized_email)
        ).scalar_one_or_none()

        if not user or not verify_password(payload.password, user.hashed_password):
            raise AppException(
                message="Invalid email address or password.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
            )

        if not user.is_active:
            raise AppException(
                message="Your student account has been deactivated. Contact administration.",
                status_code=status.HTTP_403_FORBIDDEN,
                code="ACCOUNT_INACTIVE",
            )

        # Enforce email verification requirement
        if settings.EMAIL_VERIFICATION_REQUIRED and not user.is_email_verified:
            raise AppException(
                message="Your email address has not been verified. Please verify your email before logging in.",
                status_code=status.HTTP_403_FORBIDDEN,
                code="EMAIL_NOT_VERIFIED",
                details={"email": user.email, "is_email_verified": False},
            )

        # Check maintenance mode from platform settings
        from app.models.platform_settings import PlatformSettings
        platform_cfg = db.execute(
            select(PlatformSettings).where(PlatformSettings.id == 1)
        ).scalar_one_or_none()
        if platform_cfg and platform_cfg.maintenance_mode and user.role != "admin":
            raise AppException(
                message="StudyOrbit AI is currently in maintenance mode. Only administrators may sign in.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="MAINTENANCE_MODE_ACTIVE",
            )

        # Issue short-lived access token & refresh token
        access_token = create_access_token(subject=str(user.id), role=user.role)
        raw_refresh, token_hash, expires_at = generate_secure_opaque_token()

        refresh_entity = RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            is_revoked=False,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        db.add(refresh_entity)
        db.commit()

        # Determine onboarding status and avatar by role
        if user.role == "admin":
            from app.models.admin_profile import AdminProfile
            adm_prof = db.execute(
                select(AdminProfile).where(AdminProfile.user_id == user.id)
            ).scalar_one_or_none()
            onboarding_done = True
            avatar = adm_prof.avatar_url if adm_prof and adm_prof.avatar_url else ""
        else:
            profile = db.execute(
                select(StudentProfile).where(StudentProfile.user_id == user.id)
            ).scalar_one_or_none()
            onboarding_done = profile.onboarding_completed if profile else False
            avatar = profile.avatar_url if profile and profile.avatar_url else ""

        summary = UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            onboarding_completed=onboarding_done,
            avatar_url=avatar,
            created_at=user.created_at,
        )

        logger.info(f"Successful login: {user.email} (Role: {user.role})")
        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            token_type="bearer",
            expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=summary,
        )

        logger.info(f"Successful login: {user.email} (Role: {user.role})")
        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            token_type="bearer",
            expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=summary,
        )

    @staticmethod
    def refresh_access_token(
        db: Session,
        raw_refresh_token: str,
    ) -> TokenResponse:
        """
        Validates refresh token hash, verifies revocation status, and issues a fresh access token.
        """
        token_hash = hash_token(raw_refresh_token)
        now = datetime.now(timezone.utc)

        token_record = db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.is_revoked == False,
                RefreshToken.expires_at > now,
            )
        ).scalar_one_or_none()

        if not token_record:
            raise AppException(
                message="Refresh token is expired, invalid, or has been revoked.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_REFRESH_TOKEN",
            )

        user = db.execute(select(User).where(User.id == token_record.user_id)).scalar_one_or_none()
        if not user or not user.is_active:
            raise AppException(
                message="User associated with this token is no longer active.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="USER_INACTIVE",
            )

        if settings.EMAIL_VERIFICATION_REQUIRED and not user.is_email_verified:
            raise AppException(
                message="Email address has not been verified.",
                status_code=status.HTTP_403_FORBIDDEN,
                code="EMAIL_NOT_VERIFIED",
            )

        # Issue fresh access token
        new_access_token = create_access_token(subject=str(user.id), role=user.role)

        if user.role == "admin":
            from app.models.admin_profile import AdminProfile
            adm_prof = db.execute(
                select(AdminProfile).where(AdminProfile.user_id == user.id)
            ).scalar_one_or_none()
            onboarding_done = True
            avatar = adm_prof.avatar_url if adm_prof and adm_prof.avatar_url else ""
        else:
            profile = db.execute(
                select(StudentProfile).where(StudentProfile.user_id == user.id)
            ).scalar_one_or_none()
            onboarding_done = profile.onboarding_completed if profile else False
            avatar = profile.avatar_url if profile and profile.avatar_url else ""

        summary = UserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            onboarding_completed=onboarding_done,
            avatar_url=avatar,
            created_at=user.created_at,
        )

        return TokenResponse(
            access_token=new_access_token,
            refresh_token=raw_refresh_token,
            token_type="bearer",
            expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=summary,
        )

    @staticmethod
    def revoke_refresh_token(
        db: Session,
        raw_refresh_token: str,
    ) -> bool:
        """
        Revokes a specific refresh token (used during client logout).
        """
        token_hash = hash_token(raw_refresh_token)
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .values(is_revoked=True)
        )
        db.commit()
        return True

    @staticmethod
    def revoke_all_user_sessions(db: Session, user_id: int) -> int:
        """
        Revokes all active refresh tokens for a user (used upon password change/reset).
        """
        result = db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.is_revoked == False)
            .values(is_revoked=True)
        )
        db.commit()
        return result.rowcount

    @staticmethod
    def request_password_reset(
        db: Session,
        email: str,
        base_url: Optional[str] = None,
    ) -> bool:
        """
        Generates an expiring single-use reset token and dispatches email.
        Does not leak user existence to avoid account enumeration attacks.
        """
        # Requirement 10: Clearly disable email password reset when SMTP is unavailable
        if not settings.PASSWORD_RESET_ENABLED and settings.ENVIRONMENT != "testing":
            raise AppException(
                message=(
                    "Email-based password reset is temporarily unavailable until SMTP delivery is configured. "
                    "Please contact an administrator or use the private administrator CLI tool to update credentials."
                ),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="PASSWORD_RESET_UNAVAILABLE",
            )

        normalized_email = email.lower().strip()
        user = db.execute(
            select(User).where(User.email == normalized_email, User.is_active == True)
        ).scalar_one_or_none()

        if not user:
            # Return true without revealing that user doesn't exist
            logger.info(f"Password reset requested for non-existent email: {normalized_email}")
            return True

        raw_token, token_hash, expires_at = generate_password_reset_token()
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            is_used=False,
        )
        db.add(reset_record)
        db.commit()

        email_service.send_password_reset_email(
            to_email=user.email,
            user_name=user.full_name,
            reset_token=raw_token,
            base_url=base_url,
        )
        return True

    @staticmethod
    def confirm_password_reset(
        db: Session,
        payload: PasswordResetConfirm,
    ) -> bool:
        """
        Validates single-use reset token and updates password using Argon2.
        Invalidates all existing sessions.
        """
        token_hash = hash_token(payload.token)
        now = datetime.now(timezone.utc)

        record = db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.is_used == False,
                PasswordResetToken.expires_at > now,
            )
        ).scalar_one_or_none()

        if not record:
            raise AppException(
                message="Password reset token is invalid, expired, or has already been used.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_RESET_TOKEN",
            )

        user = db.execute(select(User).where(User.id == record.user_id)).scalar_one_or_none()
        if not user or not user.is_active:
            raise AppException(
                message="Associated user account not found or inactive.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="USER_NOT_FOUND",
            )

        # Hash new password with Argon2
        user.hashed_password = hash_password(payload.new_password)
        record.is_used = True

        # Revoke all active sessions for security
        AuthService.revoke_all_user_sessions(db, user.id)

        db.commit()
        logger.info(f"Password successfully reset for user: {user.email}")
        return True

    # --------------------------------------------------------------------------
    # Email Verification Operations
    # --------------------------------------------------------------------------

    @staticmethod
    def generate_email_verification_token(
        db: Session,
        user_id: int,
        purpose: str = "email_verification",
    ) -> Tuple[str, EmailVerificationToken]:
        """
        Generates a cryptographically random single-use verification token,
        persists its SHA-256 hash in PostgreSQL, and returns (raw_token, record).
        """
        raw_token = secrets.token_urlsafe(32)
        token_hash = hash_token(raw_token)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=settings.EMAIL_VERIFICATION_EXPIRY_HOURS)

        token_record = EmailVerificationToken(
            user_id=user_id,
            token_hash=token_hash,
            purpose=purpose,
            expires_at=expires_at,
            is_consumed=False,
            created_at=now,
        )
        db.add(token_record)
        db.commit()
        db.refresh(token_record)
        return raw_token, token_record

    @staticmethod
    def verify_email(
        db: Session,
        raw_token: str,
        base_url: Optional[str] = None,
    ) -> User:
        """
        Consumes an email verification token, marks user.is_email_verified=True,
        and dispatches a confirmation email.
        """
        token_hash = hash_token(raw_token)
        now = datetime.now(timezone.utc)

        token_record = db.execute(
            select(EmailVerificationToken).where(
                EmailVerificationToken.token_hash == token_hash
            )
        ).scalar_one_or_none()

        if not token_record:
            raise AppException(
                message="The verification link is invalid or malformed.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="TOKEN_NOT_FOUND",
            )

        if token_record.is_consumed:
            raise AppException(
                message="This verification link has already been used. Please sign in.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="TOKEN_ALREADY_USED",
            )

        # Handle timezone-aware or naive comparison safely
        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < now:
            raise AppException(
                message="This verification link has expired. Verification links are valid for 24 hours. Please request a new verification email.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="TOKEN_EXPIRED",
            )

        user = db.execute(select(User).where(User.id == token_record.user_id)).scalar_one_or_none()
        if not user or not user.is_active:
            raise AppException(
                message="User associated with this verification link was not found or is inactive.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="USER_NOT_FOUND",
            )

        # Mark token as consumed and update user verification status
        token_record.is_consumed = True
        token_record.consumed_at = now

        user.is_email_verified = True
        user.email_verified_at = now

        db.commit()
        db.refresh(user)

        # Dispatch verification success email
        email_service.send_verification_success_email(
            to_email=user.email,
            user_name=user.full_name,
            role=user.role,
            base_url=base_url,
        )

        logger.info(f"Email verified successfully for user: {user.email} (ID: {user.id})")
        return user

    @staticmethod
    def resend_verification_email(
        db: Session,
        email: str,
        base_url: Optional[str] = None,
    ) -> bool:
        """
        Resends an email verification link with rate limiting and a 60-second cooldown.
        Uses generic messaging to avoid leaking user existence.
        """
        normalized_email = email.lower().strip()
        user = db.execute(
            select(User).where(User.email == normalized_email, User.is_active == True)
        ).scalar_one_or_none()

        if not settings.EMAIL_VERIFICATION_REQUIRED:
            logger.info(f"Resend verification skipped because email verification is disabled: {normalized_email}")
            return True

        if not user:
            # Silent return to prevent account enumeration
            logger.info(f"Resend verification requested for non-existent email: {normalized_email}")
            return True

        if user.is_email_verified:
            # User already verified, no need to resend
            logger.info(f"Resend verification requested for already verified email: {normalized_email}")
            return True

        now = datetime.now(timezone.utc)

        # Check rate-limiting cooldown against the most recent token
        latest_token = db.execute(
            select(EmailVerificationToken)
            .where(EmailVerificationToken.user_id == user.id)
            .order_by(desc(EmailVerificationToken.created_at))
        ).scalars().first()

        if latest_token and latest_token.created_at:
            created_at = latest_token.created_at
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            elapsed = (now - created_at).total_seconds()
            if elapsed < settings.EMAIL_RESEND_COOLDOWN_SECONDS:
                remaining = int(settings.EMAIL_RESEND_COOLDOWN_SECONDS - elapsed)
                raise AppException(
                    message=f"Please wait {max(remaining, 1)} seconds before requesting another verification email.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    code="RESEND_COOLDOWN_ACTIVE",
                    details={"retry_after_seconds": max(remaining, 1)},
                )

        raw_token, _ = AuthService.generate_email_verification_token(
            db=db,
            user_id=user.id,
            purpose=f"{user.role}_verification",
        )

        email_service.send_verification_email(
            to_email=user.email,
            user_name=user.full_name,
            verification_token=raw_token,
            role=user.role,
            base_url=base_url,
        )
        return True

    @staticmethod
    def change_password(
        db: Session,
        user: User,
        current_password: str,
        new_password: str,
        confirm_password: Optional[str] = None,
        current_refresh_token: Optional[str] = None,
    ) -> int:
        """
        Authenticated password change for students and admins:
        - Verifies current password via Argon2
        - Rejects password reuse (new != current)
        - Updates Argon2id hash and revokes other refresh sessions safely.
        Returns count of revoked refresh tokens.
        """
        if confirm_password is not None and new_password != confirm_password:
            raise AppException(
                message="New password and confirmation password do not match.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PASSWORD_MISMATCH",
            )

        if not verify_password(current_password, user.hashed_password):
            raise AppException(
                message="Current password is incorrect.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CURRENT_PASSWORD",
            )

        if verify_password(new_password, user.hashed_password) or current_password == new_password:
            raise AppException(
                message="New password must be different from your current password.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PASSWORD_REUSE_BLOCKED",
            )

        user.hashed_password = hash_password(new_password)

        now = datetime.now(timezone.utc)
        active_tokens = db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.is_revoked == False,
            )
        ).scalars().all()

        current_hash = hash_token(current_refresh_token) if current_refresh_token else None
        revoked_count = 0
        for tok in active_tokens:
            if current_hash and secrets.compare_digest(tok.token_hash, current_hash):
                continue
            tok.is_revoked = True
            revoked_count += 1

        db.commit()
        db.refresh(user)
        logger.info(f"Password changed successfully for user_id={user.id}; revoked {revoked_count} session(s).")
        return revoked_count

    @staticmethod
    def get_active_sessions(
        db: Session,
        user_id: int,
        current_refresh_token: Optional[str] = None,
    ) -> list[dict]:
        """Lists genuine active (non-revoked, non-expired) refresh token sessions."""
        now = datetime.now(timezone.utc)
        rows = db.execute(
            select(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked == False,
                RefreshToken.expires_at > now,
            )
            .order_by(desc(RefreshToken.created_at))
        ).scalars().all()

        current_hash = hash_token(current_refresh_token) if current_refresh_token else None
        result = []
        for row in rows:
            is_cur = bool(current_hash and secrets.compare_digest(row.token_hash, current_hash))
            result.append(
                {
                    "id": row.id,
                    "user_agent": row.user_agent or "Browser Session",
                    "ip_address": row.ip_address,
                    "created_at": row.created_at,
                    "expires_at": row.expires_at,
                    "is_current": is_cur,
                }
            )
        return result

    @staticmethod
    def revoke_other_sessions(
        db: Session,
        user_id: int,
        current_refresh_token: Optional[str] = None,
    ) -> int:
        """Revokes all active refresh token sessions except the optional current refresh token."""
        rows = db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked == False,
            )
        ).scalars().all()
        current_hash = hash_token(current_refresh_token) if current_refresh_token else None
        revoked = 0
        for row in rows:
            if current_hash and secrets.compare_digest(row.token_hash, current_hash):
                continue
            row.is_revoked = True
            revoked += 1
        db.commit()
        return revoked


auth_service = AuthService()
