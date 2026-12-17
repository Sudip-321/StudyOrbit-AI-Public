"""
Pydantic Schemas for StudyOrbit AI Phase 9:
Digital Learning Twin, Topic Mastery & Retention Modeling,
Learning Analytics, What-If Simulation, Recommendations & Admin Monitoring.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SourceReferenceItem(BaseModel):
    type: str
    id: str | int
    label: str
    timestamp: Optional[str] = None


class TopicLearningStateRead(BaseModel):
    topic_id: int
    subject_id: int
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    unit_id: Optional[int] = None
    unit_title: Optional[str] = None
    topic_title: str
    difficulty: str = "medium"
    is_completed: bool = False

    # Measured observations (distinct from calculated estimates)
    learning_evidence_count: int = 0
    completed_study_minutes: int = 0
    assessment_attempts_count: int = 0
    distinct_questions_count: int = 0
    objective_accuracy_percent: Optional[float] = None
    subjective_viva_score_percent: Optional[float] = None
    flashcard_reviews_count: int = 0
    flashcard_recall_rate_percent: Optional[float] = None
    revisions_completed_count: int = 0
    student_confidence_rating: Optional[float] = None
    last_reviewed_at: Optional[datetime] = None
    last_activity_at: Optional[datetime] = None

    # Calculated estimates & transparency metadata
    estimated_mastery_percent: Optional[float] = None
    learning_state_category: str = "Not Started"
    evidence_confidence_level: str = "Insufficient evidence"
    evidence_confidence_reason: str = ""
    strength_gap_label: str = "Insufficient evidence"
    strength_gap_explanation: str = ""

    estimated_retention: Optional[float] = None
    memory_stability_days: Optional[float] = None
    recommended_next_revision: Optional[date] = None
    source_references: List[Dict[str, Any]] = Field(default_factory=list)
    algorithm_version: str = "9.0.0"


class UnitLearningProfileRead(BaseModel):
    unit_id: int
    unit_number: int
    unit_title: str
    total_topics: int
    completed_topics: int
    topics: List[TopicLearningStateRead] = Field(default_factory=list)


class SubjectLearningProfileRead(BaseModel):
    subject_id: int
    subject_code: str
    subject_name: str
    color: str = "#6366F1"
    total_units: int = 0
    total_topics: int = 0
    completed_topics: int = 0
    pending_topics: int = 0
    recorded_study_minutes: int = 0
    assessment_attempts: int = 0
    objective_accuracy_percent: Optional[float] = None
    estimated_learning_state: str = "Not Started"
    pending_revisions_count: int = 0
    upcoming_exam_title: Optional[str] = None
    upcoming_exam_date: Optional[date] = None
    days_to_exam: Optional[int] = None
    evidence_confidence_level: str = "Insufficient evidence"
    units: List[UnitLearningProfileRead] = Field(default_factory=list)


class LearningRecommendationRead(BaseModel):
    id: int
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    title: str
    recommendation_type: str
    supporting_evidence: str
    recommended_action: str
    action_target: str
    priority: str
    estimated_duration_minutes: Optional[int] = None
    academic_deadline: Optional[date] = None
    status: str
    created_at: datetime


class LearningSnapshotRead(BaseModel):
    id: int
    trigger_event: str
    snapshot_at: datetime
    total_study_minutes: int
    topics_completed: int
    total_topics: int
    objective_accuracy_percent: Optional[float] = None
    readiness_indicator: Optional[float] = None
    due_revisions_count: int
    state_delta: Dict[str, Any] = Field(default_factory=dict)


class StudentLearningTwinResponse(BaseModel):
    algorithm_version: str = "9.0.0"
    last_updated_at: Optional[datetime] = None
    update_behavior_notice: str = (
        "Updated when you complete or log study sessions, quizzes, mock exams, viva sessions, flashcards, revisions, or syllabus changes."
    )
    has_sufficient_history: bool = False
    empty_state_message: Optional[str] = None

    # Personalization & Privacy transparency
    personalization_enabled: bool = True
    ai_insights_enabled: bool = True

    # Observed totals
    evidence_count: int = 0
    total_recorded_study_minutes: int = 0
    total_assessment_attempts: int = 0
    total_viva_sessions: int = 0
    total_flashcard_reviews: int = 0
    total_completed_revisions: int = 0

    # Consistency & Study Streaks
    consistency: Dict[str, Any] = Field(default_factory=dict)

    # Exam Preparation Readiness
    readiness: Dict[str, Any] = Field(default_factory=dict)

    # Workload Analysis
    workload: Dict[str, Any] = Field(default_factory=dict)

    # Profiles & Granular Topic States
    subject_profiles: List[SubjectLearningProfileRead] = Field(default_factory=list)
    topic_states: List[TopicLearningStateRead] = Field(default_factory=list)
    due_revisions_count: int = 0
    retention_summary_message: str = ""

    # Actionable Recommendations & Snapshots
    recommendations: List[LearningRecommendationRead] = Field(default_factory=list)
    snapshots: List[LearningSnapshotRead] = Field(default_factory=list)

    # Optional privacy-gated AI narrative
    ai_narrative_explanation: Optional[str] = None


class LearningAnalyticsResponse(BaseModel):
    range_key: str
    start_date: date
    end_date: date
    timezone: str

    # Observed time totals
    total_study_minutes: int = 0
    daily_study_minutes: int = 0
    weekly_study_minutes: int = 0
    monthly_study_minutes: int = 0
    planned_study_minutes: int = 0
    completed_sessions_count: int = 0
    missed_sessions_count: int = 0
    completed_topics_count: int = 0
    total_topics_count: int = 0
    completed_revisions_count: int = 0
    pending_revisions_count: int = 0

    # Separated score buckets (never mixed blindly)
    objective_average_percent: Optional[float] = None
    quiz_attempts_count: int = 0
    mock_exam_average_percent: Optional[float] = None
    mock_exam_attempts_count: int = 0
    ai_estimated_viva_average_percent: Optional[float] = None
    viva_sessions_count: int = 0
    student_confidence_average: Optional[float] = None
    flashcard_reviews_count: int = 0
    flashcard_positive_recall_percent: Optional[float] = None

    # Chart datasets (all backed by PostgreSQL)
    daily_planned_vs_actual_series: List[Dict[str, Any]] = Field(default_factory=list)
    subject_study_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    assessment_trend_series: List[Dict[str, Any]] = Field(default_factory=list)
    topic_state_breakdown: List[Dict[str, Any]] = Field(default_factory=list)
    revision_completion_series: List[Dict[str, Any]] = Field(default_factory=list)
    flashcard_recall_series: List[Dict[str, Any]] = Field(default_factory=list)
    syllabus_coverage_series: List[Dict[str, Any]] = Field(default_factory=list)
    confidence_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    consistency_calendar_30d: List[Dict[str, Any]] = Field(default_factory=list)


class WhatIfSimulationRequest(BaseModel):
    label: Optional[str] = Field(default="What-If Schedule Simulation", max_length=120)
    hypothetical_daily_hours: float = Field(..., ge=0.5, le=14.0)
    additional_revision_minutes_per_week: int = Field(default=0, ge=0, le=1200)
    extra_subject_id: Optional[int] = None
    extra_subject_hours: float = Field(default=0.0, ge=0.0, le=30.0)
    hypothetical_exam_date: Optional[date] = None
    days_horizon: int = Field(default=7, ge=1, le=60)


class WhatIfSimulationResponse(BaseModel):
    id: int
    label: str
    is_hypothetical: bool = True
    is_applied: bool = False
    disclaimer: str = (
        "Hypothetical capacity simulation only. Does not modify your approved schedule or predict examination marks."
    )
    input_parameters: Dict[str, Any]
    projected_outcome: Dict[str, Any]
    created_at: datetime


class LearningEventRead(BaseModel):
    id: int
    event_type: str
    source_table: str
    source_record_id: str
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    occurred_at: datetime
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class AdminLearningTwinMonitoring(BaseModel):
    total_learning_events: int = 0
    total_student_twins: int = 0
    total_topic_states: int = 0
    total_snapshots: int = 0
    active_recommendations: int = 0
    job_runs_completed: int = 0
    job_runs_failed: int = 0
    avg_calculation_duration_ms: float = 0.0
    recommendation_failures: int = 0
    related_workflow_executions: int = 0
    privacy_notice: str = (
        "Strictly anonymized aggregate operational counts; individual student learning profiles, tutor chats, and academic documents are hidden."
    )
