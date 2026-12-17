"""
Phase 8 PostgreSQL Models for StudyOrbit AI:
- QuestionBankItem (reusable student-owned & AI-grounded questions)
- Assessment, AssessmentSection, AssessmentQuestion (protected answer keys & blueprints)
- AssessmentAttempt, AttemptAnswer (server-authoritative timers, idempotent auto-save, rubrics)
- TopicAssessmentEvidence & AssessmentRevisionRecommendation (Weak Topic -> Planner sync)
- VivaSession & VivaTurn (Interactive Multi-Turn & Project AI Viva Simulator)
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin


class QuestionBankItem(Base, TimestampMixin):
    """Reusable student-owned academic question bank item preserving source origin and citations."""
    __tablename__ = "question_bank_items"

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
    document_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_documents.id", ondelete="SET NULL"), nullable=True
    )
    note_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_notes.id", ondelete="SET NULL"), nullable=True
    )

    question_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(30), default="medium", nullable=False, index=True)
    origin_type: Mapped[str] = mapped_column(
        String(40), default="ai_generated_practice", nullable=False, index=True
    )  # ai_generated_practice, student_created, extracted_past_exam, document_grounded

    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diagram_mermaid: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    options_json: Mapped[Any] = mapped_column(JSON, default=list, nullable=False)
    correct_answer_json: Mapped[Any] = mapped_column(JSON, default=dict, nullable=False)
    answer_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rubric_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    numerical_config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    accepted_variants_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    citations_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    hints_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    default_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    times_attempted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    times_correct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    __table_args__ = (
        Index("ix_qbank_user_subject_diff", "user_id", "subject_id", "difficulty"),
    )


class Assessment(Base, TimestampMixin):
    """Master quiz, adaptive practice, timed mock examination, or practice question paper definition."""
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mode: Mapped[str] = mapped_column(
        String(30), default="practice", nullable=False, index=True
    )  # practice, mock_exam, adaptive, incorrect_revision, paper
    source_mode: Mapped[str] = mapped_column(
        String(40), default="syllabus", nullable=False
    )  # syllabus, documents, notes, past_paper, weak_topics, question_bank, hybrid

    subject_ids_json: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    unit_ids_json: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    topic_ids_json: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    document_ids_json: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)

    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(30), default="medium", nullable=False)
    academic_system: Mapped[str] = mapped_column(String(30), default="semester", nullable=False)

    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    time_limit_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    negative_marking_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    partial_marking_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    immediate_feedback: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    show_explanations: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    blueprint_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    workflow_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    generation_status: Mapped[str] = mapped_column(String(30), default="ready", nullable=False)
    generation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assessment_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    sections: Mapped[List["AssessmentSection"]] = relationship(
        "AssessmentSection", back_populates="assessment", cascade="all, delete-orphan"
    )
    questions: Mapped[List["AssessmentQuestion"]] = relationship(
        "AssessmentQuestion", back_populates="assessment", cascade="all, delete-orphan"
    )
    attempts: Mapped[List["AssessmentAttempt"]] = relationship(
        "AssessmentAttempt", back_populates="assessment", cascade="all, delete-orphan"
    )


class AssessmentSection(Base):
    """Custom examination blueprint section (supports compulsory vs optional question choices)."""
    __tablename__ = "assessment_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_label: Mapped[str] = mapped_column(String(40), nullable=False)  # e.g. Section A
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    section_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    question_type: Mapped[str] = mapped_column(String(40), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(30), default="medium", nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    required_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # <= question_count
    marks_per_question: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    total_section_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    negative_marks_per_wrong: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="sections")


class AssessmentQuestion(Base):
    """
    Immutable snapshot of a validated question inside an Assessment.
    Correct answers & rubrics are stored server-side and omitted from active exam API payloads.
    """
    __tablename__ = "assessment_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("assessment_sections.id", ondelete="SET NULL"), nullable=True
    )
    question_bank_item_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("question_bank_items.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    question_type: Mapped[str] = mapped_column(String(40), nullable=False)
    subject_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    unit_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    topic_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    topic_label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    difficulty: Mapped[str] = mapped_column(String(30), default="medium", nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    negative_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    origin_type: Mapped[str] = mapped_column(String(40), default="ai_generated_practice", nullable=False)

    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diagram_mermaid: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    options_json: Mapped[Any] = mapped_column(JSON, default=list, nullable=False)
    correct_answer_json: Mapped[Any] = mapped_column(JSON, default=dict, nullable=False)
    answer_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rubric_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    numerical_config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    accepted_variants_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    citations_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    hints_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="questions")


class AssessmentAttempt(Base, TimestampMixin):
    """
    Server-authoritative attempt record tracking start/expiration timestamps,
    auto-saved answers, objective marks, and AI-estimated subjective marks.
    """
    __tablename__ = "assessment_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="in_progress", nullable=False, index=True
    )  # in_progress, submitted, expired, evaluated

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    server_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_saved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    adaptive_current_difficulty: Mapped[str] = mapped_column(String(30), default="medium", nullable=False)
    total_max_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    obtained_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    objective_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ai_estimated_subjective_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unanswered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pending_subjective_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    idempotency_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    evaluation_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    report_summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="attempts")
    answers: Mapped[List["AttemptAnswer"]] = relationship(
        "AttemptAnswer", back_populates="attempt", cascade="all, delete-orphan"
    )


class AttemptAnswer(Base, TimestampMixin):
    """Per-question auto-saved answer & server-computed evaluation result inside an AssessmentAttempt."""
    __tablename__ = "attempt_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    answer_payload_json: Mapped[Any] = mapped_column(JSON, default=dict, nullable=False)
    is_marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_skipped: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hint_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    scoring_status: Mapped[str] = mapped_column(
        String(30), default="unanswered", nullable=False
    )  # unanswered, auto_scored, ai_estimated, pending_ai, ai_failed
    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    awarded_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    evaluation_feedback_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    attempt: Mapped["AssessmentAttempt"] = relationship("AssessmentAttempt", back_populates="answers")

    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_attempt_question_answer"),
    )


class TopicAssessmentEvidence(Base, TimestampMixin):
    """
    Evidence-based per-topic assessment tracker shared across ProgressAgent, Adaptive Engine,
    and future Phase 9 Digital Learning Twin. Avoids false mastery claims when evidence is low.
    """
    __tablename__ = "topic_assessment_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    unit_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_label: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    total_questions_attempted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_marks_possible: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_marks_earned: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    accuracy_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence_status: Mapped[str] = mapped_column(
        String(40), default="not_enough_evidence", nullable=False
    )  # not_enough_evidence, needs_additional_practice, developing, strong_evidence
    last_difficulty: Mapped[str] = mapped_column(String(30), default="medium", nullable=False)
    weak_concepts_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    last_assessed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AssessmentRevisionRecommendation(Base, TimestampMixin):
    """
    Revision proposals generated from weak topic assessment evidence.
    Must be approved by the student before inserting StudySessions into Phase 6 schedules.
    """
    __tablename__ = "assessment_revision_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("assessment_attempts.id", ondelete="SET NULL"), nullable=True
    )
    viva_session_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("viva_sessions.id", ondelete="SET NULL"), nullable=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True
    )
    topic_label: Mapped[str] = mapped_column(String(255), nullable=False)

    reason: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="high", nullable=False)
    recommended_duration_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    suggested_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    suggested_start_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    suggested_end_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )  # pending, approved, dismissed
    revision_schedule_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    study_session_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class VivaSession(Base, TimestampMixin):
    """Interactive Multi-Turn AI Oral Examination & Project Viva Simulator Session."""
    __tablename__ = "viva_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    viva_mode: Mapped[str] = mapped_column(
        String(30), default="subject", nullable=False
    )  # subject, project_viva
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True
    )
    unit_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_units.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_documents.id", ondelete="SET NULL"), nullable=True
    )

    examiner_style: Mapped[str] = mapped_column(
        String(40), default="standard_university", nullable=False
    )  # friendly_professor, standard_university, strict_academic, conceptual_interviewer, project_viva_examiner
    difficulty: Mapped[str] = mapped_column(String(30), default="medium", nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    target_question_count: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)

    status: Mapped[str] = mapped_column(
        String(30), default="in_progress", nullable=False, index=True
    )  # in_progress, paused, completed, expired
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    server_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    elapsed_paused_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    voice_mode_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    voice_provider_info: Mapped[str] = mapped_column(String(120), default="text_only", nullable=False)
    overall_ai_estimated_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    workflow_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    final_report_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    turns: Mapped[List["VivaTurn"]] = relationship(
        "VivaTurn", back_populates="session", cascade="all, delete-orphan", order_by="VivaTurn.turn_number"
    )


class VivaTurn(Base, TimestampMixin):
    """Single examiner-student turn inside a VivaSession (question -> answer/transcript -> rubric eval)."""
    __tablename__ = "viva_turns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    viva_session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("viva_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)

    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_focus: Mapped[str] = mapped_column(String(40), default="conceptual", nullable=False)
    target_concepts_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    student_answer_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_mode: Mapped[str] = mapped_column(String(30), default="text", nullable=False)
    was_transcript_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_skipped: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    evaluation_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending, evaluated, skipped, failed
    ai_estimated_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    evaluation_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    session: Mapped["VivaSession"] = relationship("VivaSession", back_populates="turns")
