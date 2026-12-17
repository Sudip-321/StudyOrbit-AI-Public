"""
Phase 10 Exam Survival Mode, Previous Exam Paper Analysis, Revision Kits,
and Advanced Focus Workspace PostgreSQL Models.

Reuses Phase 4/6/7/8/9 core models cleanly without duplicating student records.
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


class ExamSurvivalPlan(Base, TimestampMixin):
    """
    Emergency short-term examination preparation proposal & strategy record.
    Respects student availability, sleep/rest hours, locked sessions, and honest capacity limits.
    """
    __tablename__ = "exam_survival_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    examination_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("examinations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    study_plan_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plans.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    window_type: Mapped[str] = mapped_column(
        String(30), default="48h", nullable=False
    )  # 24h, 48h, 3d, 7d, 15d, custom
    is_hypothetical_deadline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exam_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    exam_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    hours_remaining: Mapped[float] = mapped_column(Float, default=48.0, nullable=False)
    available_study_hours: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(30), default="english", nullable=False)
    explanation_depth: Mapped[str] = mapped_column(String(30), default="exam_focused", nullable=False)
    revision_approach: Mapped[str] = mapped_column(String(40), default="balanced", nullable=False)

    subject_ids_json: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    unit_ids_json: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    priority_topics_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    proposed_sessions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    unscheduled_topics_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    limitations_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    past_paper_summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    status: Mapped[str] = mapped_column(
        String(30), default="pending_review", nullable=False, index=True
    )  # pending_review, approved, superseded, archived
    workflow_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(20), default="10.0.0", nullable=False)


class RevisionKit(Base, TimestampMixin):
    """
    Structured Last-Minute Revision Kit saved by a student (supports EN/HI/NE and Academic Notes export).
    Distinguishes verified syllabus/document citations from AI practice questions.
    """
    __tablename__ = "revision_kits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True
    )
    survival_plan_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("exam_survival_plans.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    language: Mapped[str] = mapped_column(String(30), default="english", nullable=False)
    kit_type: Mapped[str] = mapped_column(String(40), default="comprehensive", nullable=False)

    summary_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    definitions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    formulas_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    short_answers_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    long_answers_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    worked_examples_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    diagrams_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    practice_questions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    viva_questions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    checklist_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    citations_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)

    saved_note_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_notes.id", ondelete="SET NULL"), nullable=True
    )
    algorithm_version: Mapped[str] = mapped_column(String(20), default="10.0.0", nullable=False)


class PastPaperAnalysisRecord(Base, TimestampMixin):
    """
    Tracks uploaded previous university/internal/model/practice examination papers analyzed
    by a student. Prevents duplicate paper counting via unique (user_id, document_id) and file_hash checks.
    """
    __tablename__ = "past_paper_analysis_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("uploaded_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    paper_classification: Mapped[str] = mapped_column(
        String(40), default="university_previous", nullable=False
    )  # university_previous, internal_exam, model_paper, practice_paper
    exam_year: Mapped[str] = mapped_column(String(30), default="unknown", nullable=False)
    exam_session: Mapped[str] = mapped_column(String(60), default="unknown", nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    extraction_status: Mapped[str] = mapped_column(
        String(30), default="completed", nullable=False
    )  # completed, limited_text, failed
    extraction_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    questions_extracted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "document_id", name="uq_past_paper_user_doc"),
    )


class ExtractedPastQuestion(Base):
    """
    Individual question extracted verbatim from an uploaded student exam paper with source page & marks.
    """
    __tablename__ = "extracted_past_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_record_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("past_paper_analysis_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("uploaded_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True, index=True
    )
    question_number: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str] = mapped_column(Text, nullable=False)
    marks: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    marks_display: Mapped[str] = mapped_column(String(40), default="unknown", nullable=False)
    exam_year: Mapped[str] = mapped_column(String(30), default="unknown", nullable=False)
    topic_label: Mapped[str] = mapped_column(String(255), default="General / Unmapped", nullable=False)
    source_page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    similarity_cluster_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_extracted_past_q_user_subject", "user_id", "subject_id"),
    )


class AdvancedFocusSession(Base, TimestampMixin):
    """
    Extended Phase 10 Focus Mode workspace metadata bound 1-to-1 with a timestamp-grounded FocusTimerLog.
    Preserves pause exclusions, session objective, quick study notes, reflection, and resource links.
    """
    __tablename__ = "advanced_focus_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    focus_timer_log_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("focus_timer_logs.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    study_session_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_sessions.id", ondelete="SET NULL"), nullable=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True
    )

    session_objective: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    quick_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reflection_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    linked_document_ids_json: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    paused_total_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fullscreen_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    saved_note_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_notes.id", ondelete="SET NULL"), nullable=True
    )
