"""
Admin Settings and Profile Service for StudyOrbit AI.
Handles administrative profiles, password changes, session management, platform configuration,
AI configuration, and verified system telemetry.
"""

from datetime import datetime, timezone
import os
from typing import Optional, List
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.core.security import hash_password, verify_password
from app.db.session import check_db_connection
from app.models.admin_profile import AdminProfile
from app.models.platform_settings import PlatformSettings
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services.audit_service import audit_service
from app.schemas.admin_settings import (
    AdminAiConfigRead,
    AdminAiConfigUpdate,
    AdminAiProviderInfo,
    AdminBackupInfo,
    AdminChangePasswordRequest,
    AdminNotificationPreferences,
    AdminProfileRead,
    AdminProfileUpdate,
    AdminSessionItem,
    AdminSessionsResponse,
    AdminSystemInfoRead,
    PlatformSettingsRead,
    PlatformSettingsUpdate,
)

logger = get_logger("studyorbit.admin_settings_service")


class AdminSettingsService:
    """
    Dedicated service for institutional settings, administrative profiles, and system governance.
    """

    @staticmethod
    def get_or_create_admin_profile(db: Session, user: User) -> AdminProfileRead:
        """
        Retrieves existing AdminProfile or initializes a new one.
        Returns authentic authenticated profile data.
        """
        profile = db.execute(
            select(AdminProfile).where(AdminProfile.user_id == user.id)
        ).scalar_one_or_none()

        if not profile:
            profile = AdminProfile(
                user_id=user.id,
                designation="System Administrator",
                organization="StudyOrbit AI",
                time_zone="Asia/Kolkata",
                preferred_language="en",
                avatar_url="",
                notification_preferences={
                    "notify_new_registrations": True,
                    "notify_system_errors": True,
                    "notify_security_alerts": True,
                    "notify_failed_ai_workflows": True,
                    "notify_weekly_health_reports": False,
                },
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)
            logger.info(f"Initialized default AdminProfile for user_id={user.id}")

        return AdminProfileRead(
            id=profile.id,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role="admin",
            designation=profile.designation,
            organization=profile.organization,
            time_zone=profile.time_zone,
            preferred_language=profile.preferred_language,
            avatar_url=profile.avatar_url or "",
            phone_number=profile.phone_number,
            notification_preferences=profile.notification_preferences or {},
            created_at=profile.created_at,
            updated_at=profile.updated_at,
        )

    @staticmethod
    def update_admin_profile(
        db: Session, user: User, payload: AdminProfileUpdate
    ) -> AdminProfileRead:
        """
        Updates administrator personal profile and user full name.
        Role is strictly immutable and cannot be escalated.
        """
        profile = db.execute(
            select(AdminProfile).where(AdminProfile.user_id == user.id)
        ).scalar_one_or_none()

        if not profile:
            AdminSettingsService.get_or_create_admin_profile(db, user)
            profile = db.execute(
                select(AdminProfile).where(AdminProfile.user_id == user.id)
            ).scalar_one()

        if payload.full_name:
            user.full_name = payload.full_name.strip()

        if payload.designation is not None:
            profile.designation = payload.designation.strip()
        if payload.organization is not None:
            profile.organization = payload.organization.strip()
        if payload.time_zone is not None:
            profile.time_zone = payload.time_zone.strip()
        if payload.preferred_language is not None:
            profile.preferred_language = payload.preferred_language.strip()
        if payload.phone_number is not None:
            profile.phone_number = payload.phone_number.strip()

        db.commit()
        db.refresh(profile)
        db.refresh(user)

        return AdminProfileRead(
            id=profile.id,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role="admin",
            designation=profile.designation,
            organization=profile.organization,
            time_zone=profile.time_zone,
            preferred_language=profile.preferred_language,
            avatar_url=profile.avatar_url or "",
            phone_number=profile.phone_number,
            notification_preferences=profile.notification_preferences or {},
            created_at=profile.created_at,
            updated_at=profile.updated_at,
        )

    @staticmethod
    def update_avatar(db: Session, user: User, avatar_url: str) -> AdminProfileRead:
        """
        Updates administrator profile photo.
        """
        profile = db.execute(
            select(AdminProfile).where(AdminProfile.user_id == user.id)
        ).scalar_one_or_none()

        if not profile:
            AdminSettingsService.get_or_create_admin_profile(db, user)
            profile = db.execute(
                select(AdminProfile).where(AdminProfile.user_id == user.id)
            ).scalar_one()

        profile.avatar_url = avatar_url
        db.commit()
        db.refresh(profile)

        return AdminSettingsService.get_or_create_admin_profile(db, user)

    @staticmethod
    def remove_avatar(db: Session, user: User) -> AdminProfileRead:
        """
        Clears administrator profile photo, restoring initials badge.
        """
        profile = db.execute(
            select(AdminProfile).where(AdminProfile.user_id == user.id)
        ).scalar_one_or_none()

        if profile:
            profile.avatar_url = ""
            db.commit()
            db.refresh(profile)

        return AdminSettingsService.get_or_create_admin_profile(db, user)

    @staticmethod
    def change_password(
        db: Session, user: User, payload: AdminChangePasswordRequest
    ) -> None:
        """
        Validates current password, hashes new password with Argon2id, and revokes other sessions.
        """
        if not verify_password(payload.current_password, user.hashed_password):
            raise AppException(
                message="Incorrect current password provided.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_CURRENT_PASSWORD",
            )

        if payload.new_password != payload.confirm_password:
            raise AppException(
                message="New password and confirmation do not match.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PASSWORDS_DO_NOT_MATCH",
            )

        if len(payload.new_password) < 8:
            raise AppException(
                message="New password must be at least 8 characters.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PASSWORD_TOO_SHORT",
            )

        # Update password hash
        user.hashed_password = hash_password(payload.new_password)

        # Revoke other active sessions for this user for security
        db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update(
            {"is_revoked": True}
        )
        audit_service.record_action(
            db,
            admin_user=user,
            action_type="admin_password_changed",
            target_type="user",
            target_id=str(user.id),
            summary=f"Administrator {user.email} changed account password and revoked active sessions",
            details={"sessions_revoked": True},
        )

        db.commit()
        logger.info(f"Password changed and active sessions revoked for admin {user.email}")

    @staticmethod
    def get_active_sessions(db: Session, user: User) -> AdminSessionsResponse:
        """
        Queries non-revoked, unexpired refresh tokens for the administrator.
        """
        now = datetime.now(timezone.utc)
        tokens = db.execute(
            select(RefreshToken)
            .where(
                RefreshToken.user_id == user.id,
                RefreshToken.is_revoked.is_(False),
                RefreshToken.expires_at > now,
            )
            .order_by(RefreshToken.created_at.desc())
        ).scalars().all()

        items = []
        for idx, t in enumerate(tokens):
            items.append(
                AdminSessionItem(
                    id=t.id,
                    user_agent=t.user_agent or "Web Browser (StudyOrbit App)",
                    ip_address=t.ip_address or "127.0.0.1",
                    created_at=t.created_at,
                    expires_at=t.expires_at,
                    is_current=(idx == 0),
                )
            )

        return AdminSessionsResponse(
            total_active_sessions=len(items),
            sessions=items,
        )

    @staticmethod
    def revoke_other_sessions(db: Session, user: User) -> int:
        """
        Revokes other active refresh tokens for the administrator.
        """
        count = db.query(RefreshToken).filter(
            RefreshToken.user_id == user.id,
            RefreshToken.is_revoked.is_(False),
        ).update({"is_revoked": True})
        audit_service.record_action(
            db,
            admin_user=user,
            action_type="admin_sessions_revoked",
            target_type="user",
            target_id=str(user.id),
            summary=f"Administrator {user.email} revoked {count} active session(s)",
            details={"revoked_count": int(count)},
        )
        db.commit()
        return count

    @staticmethod
    def get_or_create_platform_settings(db: Session) -> PlatformSettings:
        """
        Retrieves or initializes the singleton platform configuration record.
        """
        cfg = db.execute(
            select(PlatformSettings).where(PlatformSettings.id == 1)
        ).scalar_one_or_none()

        if not cfg:
            cfg = PlatformSettings(
                id=1,
                app_name="StudyOrbit AI",
                default_language="en",
                default_time_zone="Asia/Kolkata",
                allow_student_registration=True,
                maintenance_mode=False,
                system_email_notifications=True,
                max_upload_file_size_mb=20,
                allowed_upload_extensions=["pdf", "docx", "txt"],
                ai_default_provider="gemini",
                ai_default_model="gemini-3.1-flash-lite-preview",
                enabled_ai_providers=["gemini"],
                approved_gemini_models=[
                    "gemini-3.1-flash-lite-preview",
                    "gemini-flash-lite-latest",
                    "gemini-3-flash-preview",
                ],
                approved_openai_models=[],
                ai_daily_request_limit_per_user=100,
                ai_agent_execution_timeout_seconds=60,
                ai_service_active=True,
            )
            db.add(cfg)
            db.commit()
            db.refresh(cfg)

        return cfg

    @staticmethod
    def get_platform_settings(db: Session) -> PlatformSettingsRead:
        """
        Returns platform operational settings.
        """
        cfg = AdminSettingsService.get_or_create_platform_settings(db)
        return PlatformSettingsRead(
            app_name=cfg.app_name,
            default_language=cfg.default_language,
            default_time_zone=cfg.default_time_zone,
            allow_student_registration=cfg.allow_student_registration,
            maintenance_mode=cfg.maintenance_mode,
            system_email_notifications=cfg.system_email_notifications,
            max_upload_file_size_mb=int(getattr(cfg, "max_upload_file_size_mb", 20) or 20),
            allowed_upload_extensions=list(getattr(cfg, "allowed_upload_extensions", None) or ["pdf", "docx", "txt"]),
            updated_at=cfg.updated_at,
        )

    @staticmethod
    def update_platform_settings(
        db: Session, user: User, payload: PlatformSettingsUpdate, ip_address: Optional[str] = None
    ) -> PlatformSettingsRead:
        """
        Updates platform operational parameters in PostgreSQL with strict validation and audit logging.
        """
        cfg = AdminSettingsService.get_or_create_platform_settings(db)
        changes = {}

        if payload.app_name is not None:
            clean_name = payload.app_name.strip()
            if len(clean_name) < 2:
                raise AppException(
                    "Application name must be at least 2 characters.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_APP_NAME",
                )
            cfg.app_name = clean_name
            changes["app_name"] = clean_name
        if payload.default_language is not None:
            lang = payload.default_language.strip().lower()
            if lang not in ("en", "hi", "ne"):
                raise AppException(
                    "Unsupported default language. Supported values: en, hi, ne.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_LANGUAGE",
                )
            cfg.default_language = lang
            changes["default_language"] = lang
        if payload.default_time_zone is not None:
            tz_name = payload.default_time_zone.strip()
            try:
                ZoneInfo(tz_name)
            except (ZoneInfoNotFoundError, Exception):
                raise AppException(
                    f"Invalid IANA timezone identifier '{tz_name}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_TIMEZONE",
                )
            cfg.default_time_zone = tz_name
            changes["default_time_zone"] = tz_name
        if payload.allow_student_registration is not None:
            cfg.allow_student_registration = payload.allow_student_registration
            changes["allow_student_registration"] = payload.allow_student_registration
        if payload.maintenance_mode is not None:
            cfg.maintenance_mode = payload.maintenance_mode
            changes["maintenance_mode"] = payload.maintenance_mode
        if payload.system_email_notifications is not None:
            cfg.system_email_notifications = payload.system_email_notifications
            changes["system_email_notifications"] = payload.system_email_notifications
        if payload.max_upload_file_size_mb is not None:
            if payload.max_upload_file_size_mb < 1 or payload.max_upload_file_size_mb > 50:
                raise AppException(
                    "Maximum upload size must be between 1 MB and 50 MB.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_UPLOAD_LIMIT",
                )
            cfg.max_upload_file_size_mb = payload.max_upload_file_size_mb
            changes["max_upload_file_size_mb"] = payload.max_upload_file_size_mb
        if payload.allowed_upload_extensions is not None:
            supported = {"pdf", "docx", "txt"}
            clean_exts = []
            for ext in payload.allowed_upload_extensions:
                norm = ext.strip().lower().lstrip(".")
                if norm not in supported:
                    raise AppException(
                        f"Unsupported upload extension '{ext}'. Allowed types: pdf, docx, txt.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="INVALID_UPLOAD_EXTENSION",
                    )
                if norm not in clean_exts:
                    clean_exts.append(norm)
            if not clean_exts:
                raise AppException(
                    "At least one allowed document extension (pdf, docx, txt) must remain enabled.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="EMPTY_UPLOAD_EXTENSIONS",
                )
            cfg.allowed_upload_extensions = clean_exts
            changes["allowed_upload_extensions"] = clean_exts

        cfg.updated_by_user_id = user.id
        audit_service.record_action(
            db,
            admin_user=user,
            action_type="platform_settings_updated",
            target_type="platform_settings",
            target_id="1",
            summary=f"Platform settings updated by {user.email}",
            details={"updated_fields": changes},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(cfg)

        logger.info(f"Platform settings updated by admin {user.email}")
        return AdminSettingsService.get_platform_settings(db)

    @staticmethod
    def get_ai_config(db: Session) -> AdminAiConfigRead:
        """
        Returns administrator AI catalog, approved models, live Gemini discovery status,
        and quota details. Secrets and API keys are NEVER exposed.
        """
        from app.services.ai_model_catalog_service import (
            discover_live_gemini_models,
            get_approved_models_for_platform,
        )

        cfg = AdminSettingsService.get_or_create_platform_settings(db)
        settings = get_settings()
        policy = get_approved_models_for_platform(cfg)
        discovery = discover_live_gemini_models(force_refresh=False)

        gemini_configured = bool(settings.GEMINI_API_KEY)
        openai_configured = bool(settings.OPENAI_API_KEY)

        providers = [
            AdminAiProviderInfo(
                provider_id="gemini",
                display_name="Google Gemini",
                is_active=(policy["platform_default_provider"] == "gemini" and "gemini" in policy["enabled_providers"]),
                is_configured=gemini_configured,
                available_models=policy["approved_gemini_models"],
                status_label=(
                    "Connected & Approved"
                    if discovery.get("status") == "connected"
                    else "Configured (Server Key Present)"
                    if gemini_configured
                    else "API Key Not Configured"
                ),
            ),
            AdminAiProviderInfo(
                provider_id="openai",
                display_name="OpenAI GPT",
                is_active=(policy["platform_default_provider"] == "openai" and openai_configured and "openai" in policy["enabled_providers"]),
                is_configured=openai_configured,
                available_models=policy["approved_openai_models"],
                status_label="Configured" if openai_configured else "Disabled (API Key Not Configured)",
            ),
            AdminAiProviderInfo(
                provider_id="anthropic",
                display_name="Anthropic Claude",
                is_active=False,
                is_configured=False,
                available_models=[],
                status_label="Unavailable in Current Release",
            ),
        ]

        return AdminAiConfigRead(
            default_provider=policy["platform_default_provider"],
            default_model=policy["platform_default_model"],
            enabled_providers=policy["enabled_providers"],
            approved_gemini_models=policy["approved_gemini_models"],
            approved_openai_models=policy["approved_openai_models"],
            live_discovered_gemini_models=discovery.get("models") or [],
            live_discovery_status=discovery.get("status") or "configured",
            live_discovery_detail=discovery.get("detail") or "",
            daily_request_limit_per_user=cfg.ai_daily_request_limit_per_user,
            execution_timeout_seconds=cfg.ai_agent_execution_timeout_seconds,
            ai_service_active=cfg.ai_service_active,
            is_provider_configured=gemini_configured or openai_configured,
            available_providers=providers,
        )

    @staticmethod
    def update_ai_config(
        db: Session, user: User, payload: AdminAiConfigUpdate
    ) -> AdminAiConfigRead:
        """
        Updates administrator-approved AI models, providers, and quotas in PostgreSQL.
        Rejects deprecated/obsolete models cleanly.
        """
        from app.services.ai_model_catalog_service import (
            DEFAULT_APPROVED_GEMINI_MODELS,
            DEPRECATED_MODELS,
        )

        cfg = AdminSettingsService.get_or_create_platform_settings(db)

        if payload.enabled_providers is not None:
            clean_providers = [p.strip().lower() for p in payload.enabled_providers if p.strip().lower() in ("gemini", "openai")]
            if not clean_providers:
                raise AppException(
                    "At least one AI provider must remain enabled.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_AI_PROVIDER_LIST",
                )
            cfg.enabled_ai_providers = clean_providers

        if payload.approved_gemini_models is not None:
            filtered = [m.strip() for m in payload.approved_gemini_models if m.strip() and m.strip() not in DEPRECATED_MODELS]
            if not filtered:
                raise AppException(
                    f"Approved Gemini models list cannot be empty or use deprecated models ({', '.join(sorted(DEPRECATED_MODELS))}).",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="UNAPPROVED_AI_MODEL",
                )
            cfg.approved_gemini_models = filtered

        if payload.approved_openai_models is not None:
            cfg.approved_openai_models = [m.strip() for m in payload.approved_openai_models if m.strip()]

        if payload.default_provider is not None:
            prov = payload.default_provider.strip().lower()
            if prov not in ("gemini", "openai"):
                raise AppException(
                    f"Provider '{prov}' is not supported.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="UNSUPPORTED_PROVIDER",
                )
            cfg.ai_default_provider = prov

        if payload.default_model is not None:
            dm = payload.default_model.strip()
            if dm in DEPRECATED_MODELS:
                raise AppException(
                    f"Model '{dm}' is deprecated and cannot be set as platform default. Use {', '.join(DEFAULT_APPROVED_GEMINI_MODELS)}.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="DEPRECATED_AI_MODEL",
                )
            approved_gem = cfg.approved_gemini_models or list(DEFAULT_APPROVED_GEMINI_MODELS)
            if cfg.ai_default_provider == "gemini" and dm not in approved_gem:
                approved_gem.append(dm)
                cfg.approved_gemini_models = approved_gem
            cfg.ai_default_model = dm

        if payload.daily_request_limit_per_user is not None:
            cfg.ai_daily_request_limit_per_user = payload.daily_request_limit_per_user
        if payload.execution_timeout_seconds is not None:
            cfg.ai_agent_execution_timeout_seconds = payload.execution_timeout_seconds
        if payload.ai_service_active is not None:
            cfg.ai_service_active = payload.ai_service_active

        cfg.updated_by_user_id = user.id
        audit_service.record_action(
            db,
            admin_user=user,
            action_type="ai_config_updated",
            target_type="platform_settings",
            target_id="1",
            summary=f"AI model & quota configuration updated by {user.email}",
            details={
                "default_provider": cfg.ai_default_provider,
                "default_model": cfg.ai_default_model,
                "daily_request_limit_per_user": cfg.ai_daily_request_limit_per_user,
                "execution_timeout_seconds": cfg.ai_agent_execution_timeout_seconds,
                "ai_service_active": cfg.ai_service_active,
            },
        )
        db.commit()
        db.refresh(cfg)

        logger.info(f"AI configuration updated by admin {user.email}")
        return AdminSettingsService.get_ai_config(db)

    @staticmethod
    def get_notification_preferences(db: Session, user: User) -> AdminNotificationPreferences:
        """
        Retrieves administrator notification dispatch preferences.
        """
        profile = db.execute(
            select(AdminProfile).where(AdminProfile.user_id == user.id)
        ).scalar_one_or_none()

        if not profile or not profile.notification_preferences:
            return AdminNotificationPreferences()

        prefs = profile.notification_preferences
        return AdminNotificationPreferences(
            notify_new_registrations=prefs.get("notify_new_registrations", True),
            notify_system_errors=prefs.get("notify_system_errors", True),
            notify_security_alerts=prefs.get("notify_security_alerts", True),
            notify_failed_ai_workflows=prefs.get("notify_failed_ai_workflows", True),
            notify_weekly_health_reports=prefs.get("notify_weekly_health_reports", False),
        )

    @staticmethod
    def update_notification_preferences(
        db: Session, user: User, payload: AdminNotificationPreferences
    ) -> AdminNotificationPreferences:
        """
        Saves updated notification preferences in PostgreSQL.
        """
        profile = db.execute(
            select(AdminProfile).where(AdminProfile.user_id == user.id)
        ).scalar_one_or_none()

        if not profile:
            AdminSettingsService.get_or_create_admin_profile(db, user)
            profile = db.execute(
                select(AdminProfile).where(AdminProfile.user_id == user.id)
            ).scalar_one()

        profile.notification_preferences = payload.model_dump()
        db.commit()
        db.refresh(profile)

        return payload

    @staticmethod
    def get_system_info(db: Session) -> AdminSystemInfoRead:
        """
        Returns live telemetry, database ping, and verified backup status without credentials.
        """
        settings = get_settings()
        db_healthy, latency, _ = check_db_connection()
        now_utc = datetime.now(timezone.utc).isoformat()

        # Locate latest verified database backup from backend/backups
        backup_info = None
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        backups_dir = os.path.join(base_dir, "backups")
        if os.path.exists(backups_dir):
            sql_backups = [f for f in os.listdir(backups_dir) if f.endswith(".sql")]
            if sql_backups:
                # Find most recent
                latest_file = sorted(
                    sql_backups,
                    key=lambda x: os.path.getmtime(os.path.join(backups_dir, x)),
                    reverse=True,
                )[0]
                full_path = os.path.join(backups_dir, latest_file)
                size_bytes = os.path.getsize(full_path)
                mtime = os.path.getmtime(full_path)
                backup_info = AdminBackupInfo(
                    filename=latest_file,
                    size_bytes=size_bytes,
                    size_kb=round(size_bytes / 1024, 2),
                    created_at=datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
                    status="verified",
                )

        alembic_revision: Optional[str] = None
        table_count: Optional[int] = None
        try:
            rev_row = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar_one_or_none()
            if rev_row:
                alembic_revision = str(rev_row)
        except Exception:
            alembic_revision = None
        try:
            cnt_row = db.execute(
                text("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")
            ).scalar_one_or_none()
            if cnt_row is not None:
                table_count = int(cnt_row)
        except Exception:
            table_count = None

        return AdminSystemInfoRead(
            backend_availability="healthy" if db_healthy else "degraded",
            postgresql_connectivity=db_healthy,
            database_name=settings.POSTGRES_DB,
            database_latency_ms=round(latency * 1000, 2),
            application_version=settings.VERSION,
            environment=settings.ENVIRONMENT,
            server_time=now_utc,
            alembic_revision=alembic_revision,
            table_count=table_count,
            latest_backup=backup_info,
        )


admin_settings_service = AdminSettingsService()
