"""
Phase 9 PostgreSQL Models for StudyOrbit AI:
- AcademicLearningEvent: Idempotent event store recording authentic student academic activities.
- StudentLearningTwin: Evolving per-student computational learning profile (measured vs estimated).
- TopicLearningState: Measured evidence separated from deterministic mastery, confidence & retention estimates.
- LearningSnapshot: Meaningful historical snapshots without fabricated past activity.
- LearningRecommendation: Evidence-backed, deduplicated, actionable academic recommendations.
- WhatIfSimulation: Isolated hypothetical workload & availability capacity simulations.
- LearningTwinJobRun: Privacy-safe operational job telemetry for Admin monitoring.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin


class AcademicLearningEvent(Base):
    """
    Immutable, idempotent academic event ledger captured from genuine student activities.
    Prevents duplicate counting via (user_id, dedup_key) uniqueness.
    """
    __tablename__ = "academic_learning_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    unit_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_units.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True, index=True
    )

    event_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    source_table: Mapped[str] = mapped_column(String(60), nullable=False)
    source_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(180), nullable=False)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(30), default="processed", nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(20), default="9.0.0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("user_id", "dedup_key", name="uq_learning_event_user_dedup"),
        Index("ix_learning_events_user_type_time", "user_id", "event_type", "occurred_at"),
    )


class StudentLearningTwin(Base, TimestampMixin):
    """
    Top-level Digital Learning Twin representation for an enrolled student.
    Strictly distinguishes measured counts/durations from computed preparation indicators.
    """
    __tablename__ = "student_learning_twins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    algorithm_version: Mapped[str] = mapped_column(String(20), default="9.0.0", nullable=False)
    last_recomputed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_event_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Measured observations
    evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_recorded_study_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_assessment_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_viva_sessions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_flashcard_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_completed_revisions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Study consistency (timezone-aware, planned rest days respected)
    current_streak_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    longest_streak_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active_study_days_30d: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_target_completion_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    weekly_target_completion_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Preparation indicator (never presented as predicted examination marks)
    overall_readiness_indicator: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    readiness_status: Mapped[str] = mapped_column(
        String(40), default="insufficient_evidence", nullable=False
    )
    readiness_factors_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    workload_summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    profile_summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ai_narrative_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class TopicLearningState(Base, TimestampMixin):
    """
    Granular per-topic Digital Learning Twin state separating observed metrics from
    transparent deterministic estimates (mastery category, confidence, forgetting-curve retention).
    """
    __tablename__ = "topic_learning_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_units.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Measured observations (distinct from calculated estimates)
    learning_evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_study_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assessment_attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    distinct_questions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    objective_accuracy_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    subjective_viva_score_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    flashcard_reviews_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flashcard_recall_rate_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    revisions_completed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    student_confidence_rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_activity_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Calculated estimates & transparency metadata
    estimated_mastery_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    learning_state_category: Mapped[str] = mapped_column(
        String(40), default="Not Started", nullable=False
    )  # Not Started, Learning, Needs Practice, Developing Understanding, Strong Performance, Insufficient Evidence
    evidence_confidence_level: Mapped[str] = mapped_column(
        String(40), default="Insufficient evidence", nullable=False
    )  # Insufficient evidence, Limited evidence, Moderate evidence, Strong evidence
    evidence_confidence_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    strength_gap_label: Mapped[str] = mapped_column(
        String(40), default="Insufficient evidence", nullable=False
    )  # Performing well, Needs additional practice, Revision recommended, Insufficient evidence
    strength_gap_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)

    estimated_retention: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_stability_days: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recommended_next_revision: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    source_references_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(20), default="9.0.0", nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "topic_id", name="uq_twin_topic_state"),
        Index("ix_twin_topic_user_subject", "user_id", "subject_id"),
    )


class LearningSnapshot(Base):
    """
    Historical snapshot of a student's Digital Learning Twin taken on meaningful events.
    Never fabricated for periods without genuine student activity.
    """
    __tablename__ = "learning_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trigger_event: Mapped[str] = mapped_column(String(80), nullable=False)
    snapshot_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    total_study_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    topics_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_topics: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    objective_accuracy_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    readiness_indicator: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    due_revisions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    state_delta_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class LearningRecommendation(Base, TimestampMixin):
    """
    Personalized, evidence-grounded academic action recommendation with deduplication.
    """
    __tablename__ = "learning_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    recommendation_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    action_target: Mapped[str] = mapped_column(
        String(40), default="planner", nullable=False
    )  # planner, tutor, quiz, flashcards, notes, viva
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False, index=True)
    estimated_duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    academic_deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default="active", nullable=False, index=True
    )  # active, completed, dismissed
    dedup_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)

    __table_args__ = (
        Index("ix_learning_rec_user_status", "user_id", "status"),
    )


class WhatIfSimulation(Base):
    """
    Isolated hypothetical planning & workload simulation without mutating approved schedules.
    """
    __tablename__ = "what_if_simulations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(150), default="What-If Capacity Simulation", nullable=False)
    input_parameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    projected_outcome_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_applied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LearningTwinJobRun(Base):
    """
    Privacy-safe operational telemetry log for Admin System Monitoring of Learning Twin computations.
    """
    __tablename__ = "learning_twin_job_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    operation_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # completed, failed
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    events_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
