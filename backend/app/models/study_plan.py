"""
StudyPlan Model for StudyOrbit AI.
Represents an academic study plan managed, versioned, and validated by Phase 6 scheduling & AI agents.
"""

from datetime import date
from typing import Optional, Dict, Any, List
from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.base import TimestampMixin


class StudyPlan(Base, TimestampMixin):
    """
    StudyPlan entity storing master timetable scopes, approval states, and agent metadata.
    """
    __tablename__ = "study_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subject_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, default=None, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    plan_scope: Mapped[str] = mapped_column(
        String(50), default="weekly", nullable=False, index=True
    )  # today, tomorrow, weekly, monthly, exam_prep, custom
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    target_exam_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), default="draft", nullable=False, index=True
    )  # draft, pending_approval, approved, superseded, archived
    is_active_plan: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    active_version_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_planned_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unscheduled_workload_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    workflow_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    # Stores dynamic LangGraph execution snapshots and agent reasoning
    agent_state_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True, default=dict)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="study_plans")
    versions: Mapped[List["StudyPlanVersion"]] = relationship(
        "StudyPlanVersion",
        back_populates="study_plan",
        cascade="all, delete-orphan",
        order_by="StudyPlanVersion.version_number.desc()",
    )
    sessions: Mapped[List["StudySession"]] = relationship(
        "StudySession",
        back_populates="study_plan",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<StudyPlan id={self.id} title={self.title} status={self.status}>"
