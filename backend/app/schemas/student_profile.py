"""
Student Profile & Onboarding Pydantic Schemas for StudyOrbit AI.
Supports multilingual AI preferences (English, Hindi, Nepali),
subjects with target exam dates, and daily study availability.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator


class SubjectEnrollmentSchema(BaseModel):
    """
    Academic subject entry collected during onboarding.
    """
    id: Optional[int] = None
    code: str = Field(..., min_length=2, max_length=50, description="e.g. CS-301")
    name: str = Field(..., min_length=2, max_length=255, description="e.g. Data Structures & Algorithms")
    credits: int = Field(4, ge=1, le=10)
    exam_date: Optional[str] = Field(None, description="ISO Date string e.g. 2026-12-15")
    target_grade: str = Field("A", max_length=10)

    model_config = ConfigDict(from_attributes=True)


class StudentProfileBase(BaseModel):
    """
    Core academic and scheduling parameters for multi-agent optimization.
    """
    course: str = Field("B.Tech Computer Science & Engineering", max_length=255)
    university: Optional[str] = Field("", max_length=255)
    academic_system: str = Field("semester", max_length=50)  # semester, annual, trimester, other
    semester: Optional[str] = Field("", max_length=50)
    trimester: Optional[str] = Field("", max_length=50)
    academic_year: str = Field("Final Year", max_length=50)
    grading_system: str = Field("gpa_4", max_length=50)  # gpa_4, cgpa_10, percentage, custom
    target_score: Optional[float] = None
    current_score: Optional[float] = None
    target_gpa: float = Field(3.85, ge=0.0, le=10.0)
    current_gpa: float = Field(3.75, ge=0.0, le=10.0)
    grading_scale: str = Field("4.0")
    daily_available_hours: int = Field(4, ge=1, le=16)
    preferred_study_times: List[str] = Field(
        default_factory=lambda: ["morning", "late_evening"]
    )
    weekly_availability: Dict[str, int] = Field(
        default_factory=lambda: {
            "Mon": 4,
            "Tue": 4,
            "Wed": 3,
            "Thu": 5,
            "Fri": 3,
            "Sat": 6,
            "Sun": 4,
        }
    )
    topic_difficulty_preference: str = Field(
        "balanced", pattern="^(foundational|balanced|rigorous)$"
    )
    learning_goals: List[str] = Field(
        default_factory=lambda: [
            "Ace Academic Examinations",
            "Master Core Subject Knowledge",
        ]
    )
    # Multilingual AI explanation language
    preferred_language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")
    ai_provider: str = Field("gemini", pattern="^(gemini|openai)$")
    gemini_model: str = Field("gemini-3.1-flash-lite-preview", max_length=80)
    openai_model: str = Field("gpt-4o-mini", max_length=80)
    avatar_url: Optional[str] = ""
    bio: Optional[str] = Field(None, max_length=600)
    degree_program: Optional[str] = Field(None, max_length=255)
    major: Optional[str] = Field(None, max_length=255)
    program_duration_years: int = Field(4, ge=1, le=10)
    current_term_label: Optional[str] = Field(None, max_length=100)
    theme_preference: str = Field("system", pattern="^(light|dark|system)$")
    ai_learning_preferences: Dict[str, Any] = Field(
        default_factory=lambda: {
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
        }
    )
    notification_preferences: Dict[str, Any] = Field(
        default_factory=lambda: {
            "study_session_reminders": True,
            "missed_session_alerts": True,
            "rescheduling_proposals": True,
            "exam_countdown_alerts": True,
            "revision_reminders": True,
            "in_app_notifications": True,
            "email_notifications": False,
        }
    )
    privacy_preferences: Dict[str, Any] = Field(
        default_factory=lambda: {
            "use_personal_context_in_tutor": True,
            "use_uploaded_documents_in_ai": True,
            "save_tutor_history": True,
            "save_study_analytics": True,
        }
    )
    onboarding_current_step: int = Field(1, ge=1, le=5)
    onboarding_completed_at: Optional[datetime] = None


class StudentProfileUpdate(BaseModel):
    """
    Partial update payload for student settings and constraints.
    Preserves existing onboarding_completed status cleanly.
    """
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    bio: Optional[str] = Field(None, max_length=600)
    course: Optional[str] = Field(None, min_length=2, max_length=255)
    degree_program: Optional[str] = Field(None, min_length=2, max_length=255)
    major: Optional[str] = Field(None, min_length=2, max_length=255)
    program_duration_years: Optional[int] = Field(None, ge=1, le=10)
    current_term_label: Optional[str] = Field(None, max_length=100)
    university: Optional[str] = None
    academic_system: Optional[str] = None
    semester: Optional[str] = None
    trimester: Optional[str] = None
    academic_year: Optional[str] = None
    grading_system: Optional[str] = None
    target_score: Optional[float] = Field(None, ge=0.0, le=100.0)
    current_score: Optional[float] = Field(None, ge=0.0, le=100.0)
    target_gpa: Optional[float] = Field(None, ge=0.0, le=10.0)
    current_gpa: Optional[float] = Field(None, ge=0.0, le=10.0)
    grading_scale: Optional[str] = None
    daily_available_hours: Optional[int] = Field(None, ge=1, le=16)
    preferred_study_times: Optional[List[str]] = None
    weekly_availability: Optional[Dict[str, int]] = None
    topic_difficulty_preference: Optional[str] = Field(None, pattern="^(foundational|balanced|rigorous)$")
    learning_goals: Optional[List[str]] = None
    preferred_language: Optional[str] = Field(None, pattern="^(en|hi|ne|en_hi|en_ne)$")
    ai_provider: Optional[str] = Field(None, pattern="^(gemini|openai)$")
    gemini_model: Optional[str] = Field(None, max_length=80)
    openai_model: Optional[str] = Field(None, max_length=80)
    avatar_url: Optional[str] = None
    theme_preference: Optional[str] = Field(None, pattern="^(light|dark|system)$")
    ai_learning_preferences: Optional[Dict[str, Any]] = None
    notification_preferences: Optional[Dict[str, Any]] = None
    privacy_preferences: Optional[Dict[str, Any]] = None
    onboarding_current_step: Optional[int] = Field(None, ge=1, le=5)
    onboarding_completed: Optional[bool] = None


class StudentProfileRead(StudentProfileBase):
    """
    Detailed student profile including enrolled subjects and status flags.
    """
    id: int
    user_id: int
    full_name: Optional[str] = None
    onboarding_completed: bool
    onboarding_current_step: int = 1
    subjects: List[SubjectEnrollmentSchema] = []
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProfileResetDefaultsRequest(BaseModel):
    """Optional reset sections supported cleanly without altering academic core or auth."""
    sections: List[str] = Field(
        default_factory=lambda: ["ai_learning_preferences", "notification_preferences", "privacy_preferences", "theme_preference"]
    )


class PrivacyPurgeConversationsRequest(BaseModel):
    """Explicit confirmation payload before deleting student's AI Tutor conversations."""
    confirm: bool = Field(..., description="Must be true to purge owned conversations")
    confirm_phrase: Optional[str] = Field(None, description="Optional DELETE confirmation phrase")


class AvailabilitySyncProposalRequest(BaseModel):
    """Sync weekly availability targets/settings and trigger Phase 6 self-healing conflict detection."""
    daily_hours_limit: Optional[float] = Field(None, ge=0.5, le=16.0)
    daily_target_hours: Optional[float] = Field(None, ge=0.5, le=16.0)
    preferred_session_minutes: Optional[int] = Field(None, ge=15, le=180)
    short_break_minutes: Optional[int] = Field(None, ge=5, le=45)
    long_break_minutes: Optional[int] = Field(None, ge=10, le=90)
    max_continuous_study_minutes: Optional[int] = Field(None, ge=30, le=240)
    break_duration_minutes: Optional[int] = Field(None, ge=5, le=45)
    timezone: Optional[str] = Field(None, max_length=100)
    rest_days: Optional[List[Union[str, int]]] = None
    preferred_periods: Optional[List[str]] = None
    preferred_study_periods: Optional[List[str]] = None
    weekly_availability: Optional[Dict[str, int]] = None
    auto_apply_low_impact_reschedules: Optional[bool] = None
    auto_reschedule_low_impact: Optional[bool] = None
    generate_proposal_if_conflicts: bool = True


class OnboardingStepUpdateRequest(BaseModel):
    """
    Saves intermediate onboarding wizard step to prevent progress loss.
    """
    step: int = Field(..., ge=1, le=5)


class OnboardingSubmitRequest(BaseModel):
    """
    Multi-step onboarding completion request submitted by new students.
    """
    course: str = Field(..., min_length=2, max_length=255)
    university: Optional[str] = Field("", max_length=255)
    academic_system: str = Field("semester", max_length=50)
    semester: Optional[str] = Field("", max_length=50)
    trimester: Optional[str] = Field("", max_length=50)
    academic_year: str = Field("Final Year", max_length=50)
    grading_system: str = Field("gpa_4", max_length=50)
    target_score: Optional[float] = None
    target_gpa: Optional[float] = Field(3.85, ge=0.0, le=10.0)
    daily_available_hours: int = Field(4, ge=1, le=16)
    preferred_study_times: List[str] = Field(
        default_factory=lambda: ["morning", "late_evening"]
    )
    weekly_availability: Optional[Dict[str, int]] = None
    topic_difficulty_preference: str = Field(
        "balanced", pattern="^(foundational|balanced|rigorous)$"
    )
    learning_goals: List[str] = Field(default_factory=list)
    preferred_language: str = Field(
        "en", pattern="^(en|hi|ne)$", description="English ('en'), Hindi ('hi'), Nepali ('ne')"
    )
    subjects: List[SubjectEnrollmentSchema] = Field(
        ..., min_length=1, description="List of subjects with target exam dates"
    )

    @field_validator("subjects")
    @classmethod
    def validate_subjects_present(cls, v: List[SubjectEnrollmentSchema]) -> List[SubjectEnrollmentSchema]:
        if not v or len(v) == 0:
            raise ValueError("At least one subject must be enrolled during onboarding.")
        return v
