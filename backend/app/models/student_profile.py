"""
Student Profile and Subject Enrollment Models for StudyOrbit AI.
Holds rich academic standing, onboarding constraints, and study preferences.
"""

from datetime import datetime
from typing import List, Optional, Any, Dict
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.base import TimestampMixin


class StudentProfile(Base, TimestampMixin):
    """
    Dedicated 1-to-1 profile for enrolled students, holding multi-agent planning constraints.
    """
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    # Academic Identity
    course: Mapped[str] = mapped_column(
        String(255), default="B.Tech Computer Science & Engineering", nullable=False
    )
    university: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default="")
    academic_system: Mapped[str] = mapped_column(
        String(50), default="semester", nullable=False
    )  # 'semester', 'annual', 'trimester', 'other'
    semester: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    trimester: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, default="")
    academic_year: Mapped[str] = mapped_column(String(50), default="Final Year", nullable=False)

    # Grading Constraints
    grading_system: Mapped[str] = mapped_column(
        String(50), default="gpa_4", nullable=False
    )  # 'gpa_4', 'cgpa_10', 'percentage', 'custom'
    target_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    current_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    target_gpa: Mapped[float] = mapped_column(Float, default=3.85, nullable=False)
    current_gpa: Mapped[float] = mapped_column(Float, default=3.75, nullable=False)
    grading_scale: Mapped[str] = mapped_column(String(10), default="4.0", nullable=False)

    # Availability & Scheduling Preferences
    daily_available_hours: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    preferred_study_times: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["morning", "late_evening"], nullable=False
    )
    weekly_availability: Mapped[Dict[str, int]] = mapped_column(
        JSON,
        default=lambda: {
            "Mon": 4,
            "Tue": 4,
            "Wed": 3,
            "Thu": 5,
            "Fri": 3,
            "Sat": 6,
            "Sun": 4,
        },
        nullable=False,
    )

    # Personalization & Cognitive Pacing
    topic_difficulty_preference: Mapped[str] = mapped_column(
        String(50), default="balanced", nullable=False
    )  # 'foundational', 'balanced', 'rigorous'
    learning_goals: Mapped[List[str]] = mapped_column(
        JSON,
        default=lambda: [
            "Ace Semester Examination",
            "Master Core Algorithms & Data Structures",
        ],
        nullable=False,
    )

    # Multilingual AI explanation language: English ('en'), Hindi ('hi'), Nepali ('ne')
    preferred_language: Mapped[str] = mapped_column(
        String(10), default="en", nullable=False
    )

    # Onboarding Completion Flag
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    onboarding_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    onboarding_current_step: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Visual Profile Picture
    avatar_url: Mapped[Optional[str]] = mapped_column(String, nullable=True, default="")

    # AI Provider Customization
    ai_provider: Mapped[str] = mapped_column(String(20), default="gemini", nullable=False)
    # Legacy & expanded academic profile fields (Phase 7.2)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    degree_program: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    major: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    program_duration_years: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    current_term_label: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # AI Orchestration Preferences & Phase 7.2 Persisted Preferences
    ai_provider: Mapped[str] = mapped_column(String(50), default="gemini", nullable=False)
    gemini_model: Mapped[str] = mapped_column(String(80), default="gemini-3.1-flash-lite-preview", nullable=False)
    openai_model: Mapped[str] = mapped_column(String(80), default="gpt-4o-mini", nullable=False)
    theme_preference: Mapped[str] = mapped_column(String(20), default="system", nullable=False)
    ai_learning_preferences: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "default_teaching_mode": "concept_learning",
            "default_answer_length": "balanced",
            "default_exam_marks": 5,
            "default_source_mode": "hybrid",
            "include_diagrams": False,
            "include_examples": True,
            "include_formulas": True,
            "include_revision_summary": False,
            "include_citations": True,
            "use_personal_context": True,
            "use_uploaded_documents": True,
        },
        nullable=False,
    )
    notification_preferences: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "study_session_reminders": True,
            "missed_session_alerts": True,
            "rescheduling_proposals": True,
            "exam_countdown_alerts": True,
            "revision_reminders": True,
            "in_app_notifications": True,
            "email_notifications": False,
        },
        nullable=False,
    )
    privacy_preferences: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "use_personal_context_in_tutor": True,
            "use_uploaded_documents_in_ai": True,
            "save_tutor_history": True,
            "save_study_analytics": True,
        },
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="student_profile")
    subjects: Mapped[List["StudentSubject"]] = relationship(
        "StudentSubject",
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="StudentSubject.id.asc()",
    )

    @property
    def full_name(self) -> Optional[str]:
        return self.user.full_name if self.user else None

    def __repr__(self) -> str:
        return f"<StudentProfile id={self.id} user_id={self.user_id} course={self.course}>"


class StudentSubject(Base, TimestampMixin):
    """
    Enrolled academic subjects/modules with specific exam targets collected during onboarding
    or managed directly within Phase 4 Subject Management.
    """
    __tablename__ = "student_subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    exam_date: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    target_grade: Mapped[str] = mapped_column(String(10), default="A", nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)  # high, medium, low
    difficulty: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)  # easy, medium, hard, very_hard
    color: Mapped[Optional[str]] = mapped_column(String(30), default="#6366F1", nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    syllabus_status: Mapped[str] = mapped_column(
        String(50), default="pending_syllabus", nullable=False
    )  # pending_syllabus, syllabus_uploaded, analyzed, in_progress, completed

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="subjects")
    profile: Mapped[Optional["StudentProfile"]] = relationship("StudentProfile", back_populates="subjects")
    units: Mapped[List["SubjectUnit"]] = relationship(
        "SubjectUnit",
        back_populates="subject",
        cascade="all, delete-orphan",
        order_by="SubjectUnit.order_index",
    )
    topics: Mapped[List["SubjectTopic"]] = relationship(
        "SubjectTopic",
        back_populates="subject",
        cascade="all, delete-orphan",
        order_by="SubjectTopic.order_index",
    )
    documents: Mapped[List["UploadedDocument"]] = relationship(
        "UploadedDocument",
        back_populates="subject",
    )

    def __repr__(self) -> str:
        return f"<StudentSubject id={self.id} code={self.code} name={self.name}>"
