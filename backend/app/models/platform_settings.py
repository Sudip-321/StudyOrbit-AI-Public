"""
Platform Settings Model for StudyOrbit AI.
Global institutional configuration including maintenance mode, registration toggle, and AI defaults.
"""

from typing import List, Optional
from sqlalchemy import Boolean, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.models.base import TimestampMixin


class PlatformSettings(Base, TimestampMixin):
    """
    Singleton system configuration record (id=1).
    """
    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    app_name: Mapped[str] = mapped_column(String(255), default="StudyOrbit AI", nullable=False)
    default_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    default_time_zone: Mapped[str] = mapped_column(String(100), default="Asia/Kolkata", nullable=False)
    allow_student_registration: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    maintenance_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    system_email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_upload_file_size_mb: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    allowed_upload_extensions: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["pdf", "docx", "txt"], nullable=False
    )

    # AI Configuration
    ai_default_provider: Mapped[str] = mapped_column(String(50), default="gemini", nullable=False)
    ai_default_model: Mapped[str] = mapped_column(String(100), default="gemini-3.1-flash-lite-preview", nullable=False)
    enabled_ai_providers: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["gemini"], nullable=False
    )
    approved_gemini_models: Mapped[List[str]] = mapped_column(
        JSON,
        default=lambda: [
            "gemini-3.1-flash-lite-preview",
            "gemini-flash-lite-latest",
            "gemini-3-flash-preview",
        ],
        nullable=False,
    )
    approved_openai_models: Mapped[List[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    ai_daily_request_limit_per_user: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    ai_agent_execution_timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    ai_service_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    updated_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    def __repr__(self) -> str:
        return f"<PlatformSettings id={self.id} app_name={self.app_name} maintenance={self.maintenance_mode}>"
