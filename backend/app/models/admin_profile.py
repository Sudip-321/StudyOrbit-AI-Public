"""
Admin Profile Model for StudyOrbit AI.
Holds designation, organization, timezone, preferences, and avatar for system administrators.
Isolated from student academic models.
"""

from typing import Optional, Dict, Any
from sqlalchemy import ForeignKey, Integer, String, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.base import TimestampMixin


class AdminProfile(Base, TimestampMixin):
    """
    Dedicated 1-to-1 profile for system and institutional administrators.
    Completely isolated from student academic parameters.
    """
    __tablename__ = "admin_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    designation: Mapped[str] = mapped_column(String(255), default="System Administrator", nullable=False)
    organization: Mapped[str] = mapped_column(String(255), default="StudyOrbit AI", nullable=False)
    time_zone: Mapped[str] = mapped_column(String(100), default="Asia/Kolkata", nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, default="", nullable=True)
    phone_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Granular administrator notifications
    notification_preferences: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "notify_new_registrations": True,
            "notify_system_errors": True,
            "notify_security_alerts": True,
            "notify_failed_ai_workflows": True,
            "notify_weekly_health_reports": False,
        },
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="admin_profile")

    def __repr__(self) -> str:
        return f"<AdminProfile id={self.id} user_id={self.user_id} designation={self.designation}>"
