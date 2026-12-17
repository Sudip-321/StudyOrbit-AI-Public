"""
Pydantic Schemas for Phase 8:
Intelligent AI Quiz Generator, Mock Examination Blueprints, Protected Active Attempts,
Objective + AI Rubric Subjective Scoring, Question Bank, Weak Topics, Planner Sync & AI Viva Simulator.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ==============================================================================
# Question Bank Schemas
# ==============================================================================

class QuestionBankCreate(BaseModel):
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    note_id: Optional[int] = None
    question_type: str = Field(..., max_length=40)
    difficulty: str = Field("medium", pattern="^(beginner|easy|medium|hard|advanced)$")
    origin_type: str = Field(
        "student_created",
        pattern="^(ai_generated_practice|student_created|extracted_past_exam|document_grounded)$",
    )
    prompt_text: str = Field(..., min_length=8)
    code_snippet: Optional[str] = None
    diagram_mermaid: Optional[str] = None
    options_json: Any = Field(default_factory=list)
    correct_answer_json: Any = Field(default_factory=dict)
    answer_explanation: str = ""
    rubric_json: Dict[str, Any] = Field(default_factory=dict)
    numerical_config_json: Dict[str, Any] = Field(default_factory=dict)
    accepted_variants_json: List[str] = Field(default_factory=list)
    citations_json: List[Dict[str, Any]] = Field(default_factory=list)
    hints_json: List[str] = Field(default_factory=list)
    default_marks: float = Field(1.0, gt=0.0, le=100.0)


class QuestionBankUpdate(BaseModel):
    prompt_text: Optional[str] = Field(None, min_length=8)
    difficulty: Optional[str] = Field(None, pattern="^(beginner|easy|medium|hard|advanced)$")
    options_json: Optional[Any] = None
    correct_answer_json: Optional[Any] = None
    answer_explanation: Optional[str] = None
    rubric_json: Optional[Dict[str, Any]] = None
    numerical_config_json: Optional[Dict[str, Any]] = None
    accepted_variants_json: Optional[List[str]] = None
    hints_json: Optional[List[str]] = None
    default_marks: Optional[float] = Field(None, gt=0.0, le=100.0)
    is_bookmarked: Optional[bool] = None


class QuestionBankRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    question_type: str
    difficulty: str
    origin_type: str
    prompt_text: str
    code_snippet: Optional[str] = None
    diagram_mermaid: Optional[str] = None
    options_json: Any
    correct_answer_json: Any
    answer_explanation: str
    rubric_json: Dict[str, Any]
    numerical_config_json: Dict[str, Any]
    accepted_variants_json: List[str]
    citations_json: List[Dict[str, Any]]
    hints_json: List[str]
    default_marks: float
    is_bookmarked: bool
    times_attempted: int
    times_correct: int
    created_at: datetime
    updated_at: datetime


# ==============================================================================
# Assessment & Blueprint Generation Schemas
# ==============================================================================

class BlueprintSectionSpec(BaseModel):
    section_label: str = Field(..., min_length=1, max_length=40)
    title: str = Field(..., min_length=2, max_length=200)
    question_type: str = Field(..., max_length=40)
    difficulty: str = Field("medium", pattern="^(beginner|easy|medium|hard|advanced)$")
    question_count: int = Field(..., ge=1, le=30)
    required_count: Optional[int] = Field(None, ge=1, le=30)
    marks_per_question: float = Field(1.0, gt=0.0, le=50.0)
    negative_marks_per_wrong: float = Field(0.0, ge=0.0, le=10.0)


class AssessmentGenerateRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    mode: str = Field(
        "practice",
        pattern="^(practice|mock_exam|adaptive|incorrect_revision|paper)$",
    )
    source_mode: str = Field(
        "hybrid",
        pattern="^(syllabus|documents|notes|past_paper|weak_topics|question_bank|hybrid)$",
    )
    subject_ids: List[int] = Field(default_factory=list)
    unit_ids: List[int] = Field(default_factory=list)
    topic_ids: List[int] = Field(default_factory=list)
    document_ids: List[int] = Field(default_factory=list)
    note_ids: List[int] = Field(default_factory=list)
    question_bank_item_ids: List[int] = Field(default_factory=list)

    question_count: int = Field(5, ge=1, le=50)
    question_types: List[str] = Field(default_factory=lambda: ["mcq"])
    difficulty: str = Field(
        "medium", pattern="^(beginner|easy|medium|hard|advanced|adaptive)$"
    )
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")
    time_limit_minutes: Optional[int] = Field(None, ge=1, le=360)
    negative_marking_ratio: float = Field(0.0, ge=0.0, le=1.0)
    partial_marking_enabled: bool = True
    immediate_feedback: Optional[bool] = None
    show_explanations: bool = True
    academic_system: str = Field("semester", pattern="^(semester|annual|trimester|other)$")
    instructions: Optional[str] = None
    sections: List[BlueprintSectionSpec] = Field(default_factory=list)
    client_request_id: Optional[str] = Field(None, max_length=64)

    @field_validator("question_count")
    @classmethod
    def cap_question_count(cls, v: int) -> int:
        if v < 1 or v > 50:
            raise ValueError("question_count must be between 1 and 50.")
        return v


class SafeAssessmentQuestionRead(BaseModel):
    """
    Student-facing active examination question payload.
    NEVER includes correct_answer_json, answer_explanation, rubric_json, or accepted_variants_json!
    """
    model_config = ConfigDict(from_attributes=True)

    id: int
    section_id: Optional[int] = None
    order_index: int
    question_type: str
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    topic_label: Optional[str] = None
    difficulty: str
    max_marks: float
    negative_marks: float
    origin_type: str
    prompt_text: str
    code_snippet: Optional[str] = None
    diagram_mermaid: Optional[str] = None
    options_json: Any
    citations_json: List[Dict[str, Any]]
    hints_count: int = 0


class AssessmentSectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    section_label: str
    title: str
    section_order: int
    question_type: str
    difficulty: str
    question_count: int
    required_count: int
    marks_per_question: float
    total_section_marks: float
    negative_marks_per_wrong: float


class AssessmentSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: Optional[str] = None
    mode: str
    source_mode: str
    subject_ids_json: List[int]
    language: str
    difficulty: str
    academic_system: str
    total_questions: int
    total_marks: float
    time_limit_minutes: Optional[int] = None
    negative_marking_ratio: float
    immediate_feedback: bool
    generation_status: str
    generation_notes: Optional[str] = None
    created_at: datetime
    subject_names: List[str] = Field(default_factory=list)
    attempts_count: int = 0
    latest_attempt_id: Optional[int] = None
    latest_attempt_status: Optional[str] = None
    latest_score_percent: Optional[float] = None
    is_archived: bool = False


class AssessmentSafeDetailRead(AssessmentSummaryRead):
    instructions: str
    blueprint_json: Dict[str, Any]
    sections: List[AssessmentSectionRead] = []
    questions: List[SafeAssessmentQuestionRead] = []


# ==============================================================================
# Attempt, Auto-Save, Server Expiration, Scoring & Subjective Review Schemas
# ==============================================================================

class AttemptAnswerSaveRequest(BaseModel):
    question_id: int
    answer_payload: Any = Field(default_factory=dict)
    is_marked_for_review: Optional[bool] = None
    is_skipped: Optional[bool] = None
    request_hint: bool = False


class AttemptSubmitRequest(BaseModel):
    idempotency_key: Optional[str] = Field(None, max_length=64)
    answers: List[AttemptAnswerSaveRequest] = Field(default_factory=list)


class ReevaluateQuestionRequest(BaseModel):
    question_id: int


class AttemptStatusRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    attempt_number: int
    status: str
    started_at: datetime
    server_expires_at: Optional[datetime] = None
    remaining_seconds: Optional[int] = None
    submitted_at: Optional[datetime] = None
    last_saved_at: Optional[datetime] = None
    time_spent_seconds: int
    adaptive_current_difficulty: str
    total_max_marks: float
    obtained_marks: float
    objective_marks: float
    ai_estimated_subjective_marks: float
    correct_count: int
    incorrect_count: int
    unanswered_count: int
    pending_subjective_count: int
    evaluation_version: int
    report_summary_json: Dict[str, Any]


# ==============================================================================
# Topic Evidence, Weak Topics & Planner Recommendations
# ==============================================================================

class TopicEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    topic_label: str
    total_questions_attempted: int
    correct_count: int
    incorrect_count: int
    total_marks_possible: float
    total_marks_earned: float
    accuracy_percent: float
    evidence_status: str
    last_difficulty: str
    weak_concepts_json: List[str]
    last_assessed_at: Optional[datetime] = None


class RevisionRecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    attempt_id: Optional[int] = None
    viva_session_id: Optional[int] = None
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    topic_label: str
    reason: str
    priority: str
    recommended_duration_minutes: int
    suggested_date: Optional[date] = None
    suggested_start_time: Optional[str] = None
    suggested_end_time: Optional[str] = None
    status: str
    revision_schedule_id: Optional[int] = None
    study_session_id: Optional[int] = None
    created_at: datetime


class RevisionRecommendationActionRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|dismiss)$")
    override_date: Optional[date] = None


# ==============================================================================
# Interactive AI Viva Simulator Schemas
# ==============================================================================

class VivaCreateRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    viva_mode: str = Field("subject", pattern="^(subject|project_viva)$")
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    examiner_style: str = Field(
        "standard_university",
        pattern="^(friendly_professor|standard_university|strict_academic|conceptual_interviewer|project_viva_examiner)$",
    )
    difficulty: str = Field("medium", pattern="^(beginner|easy|medium|hard|advanced)$")
    language: str = Field("en", pattern="^(en|hi|ne)$")
    target_question_count: int = Field(5, ge=2, le=15)
    duration_minutes: int = Field(15, ge=5, le=60)
    voice_mode_enabled: bool = False
    voice_provider_info: str = Field("text_only", max_length=120)
    client_request_id: Optional[str] = Field(None, max_length=64)


class VivaAnswerRequest(BaseModel):
    turn_id: Optional[int] = None
    answer_text: str = Field("", max_length=6000)
    input_mode: str = Field("text", pattern="^(text|voice_transcript)$")
    was_transcript_edited: bool = False
    is_skipped: bool = False


class VivaTurnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    viva_session_id: int
    turn_number: int
    question_text: str
    question_focus: str
    target_concepts_json: List[str]
    student_answer_text: Optional[str] = None
    input_mode: str
    was_transcript_edited: bool
    is_skipped: bool
    evaluation_status: str
    ai_estimated_marks: float
    max_marks: float
    evaluation_json: Dict[str, Any]
    created_at: datetime


class VivaSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    viva_mode: str
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    examiner_style: str
    difficulty: str
    language: str
    target_question_count: int
    duration_minutes: int
    status: str
    started_at: datetime
    server_expires_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    voice_mode_enabled: bool
    voice_provider_info: str
    overall_ai_estimated_score: float
    max_score: float
    workflow_id: Optional[str] = None
    final_report_json: Dict[str, Any]
    turns: List[VivaTurnRead] = []
    remaining_seconds: Optional[int] = None
    subject_name: Optional[str] = None
    document_filename: Optional[str] = None
    document_indexing_status: Optional[str] = None
    questions_answered: int = 0
    evaluated_count: int = 0
    display_status: str = "In Progress"
    score_status: str = "not_evaluated"
    evaluation_state: str = "pending"
