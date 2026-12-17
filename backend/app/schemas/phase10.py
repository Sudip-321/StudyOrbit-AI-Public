"""
Pydantic Schemas for StudyOrbit AI Phase 10:
- Academic Knowledge Graph & Relationship Review
- Intelligent Learning Paths
- Exam Survival Mode & Emergency Scheduling
- Last-Minute Revision Kits
- Previous Exam Paper & Recurring Question Analysis
- Advanced Focus Mode & Academic Productivity
- Administrator Aggregate Monitoring
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ==============================================================================
# Knowledge Graph & Learning Paths
# ==============================================================================

class KnowledgeGraphNodeRead(BaseModel):
    id: int
    node_key: str
    node_type: str  # subject, unit, chapter, topic, concept, formula, academic_resource
    title: str
    description: str = ""
    subject_id: Optional[int] = None
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    source_document_id: Optional[int] = None
    source_page_ref: Optional[str] = None
    origin: str  # confirmed_syllabus, verified_document, student_created, ai_suggested
    verification_status: str  # confirmed, pending_review, approved, rejected
    metadata: Dict[str, Any] = Field(default_factory=dict)
    # Enriched live academic & Digital Learning Twin fields (never fabricated)
    is_completed: Optional[bool] = None
    learning_state: Optional[str] = None
    estimated_mastery_percent: Optional[float] = None
    evidence_confidence: Optional[str] = None
    estimated_retention: Optional[float] = None


class KnowledgeGraphRelationshipRead(BaseModel):
    id: int
    source_node_id: int
    target_node_id: int
    source_title: Optional[str] = None
    target_title: Optional[str] = None
    relationship_type: str
    direction: str
    origin: str
    verification_status: str
    source_document_id: Optional[int] = None
    source_document_name: Optional[str] = None
    source_page_ref: Optional[str] = None
    rationale: str = ""
    created_at: datetime
    updated_at: datetime


class KnowledgeGraphResponse(BaseModel):
    algorithm_version: str = "10.0.0"
    total_nodes_in_curriculum: int = 0
    displayed_nodes_count: int = 0
    is_truncated_subgraph: bool = False
    nodes: List[KnowledgeGraphNodeRead] = Field(default_factory=list)
    relationships: List[KnowledgeGraphRelationshipRead] = Field(default_factory=list)
    pending_suggestions_count: int = 0
    subjects_available: List[Dict[str, Any]] = Field(default_factory=list)
    empty_state_message: Optional[str] = None


class KnowledgeGraphGenerateRequest(BaseModel):
    subject_id: Optional[int] = None
    include_ai_suggestions: bool = True
    regenerate_suggestions: bool = False


class CreateRelationshipRequest(BaseModel):
    source_node_id: int
    target_node_id: int
    relationship_type: str = Field(
        ...,
        pattern="^(contains|belongs_to|prerequisite_of|builds_upon|related_to|applies_to|explained_by|supported_by_document)$",
    )
    direction: str = Field(default="directed", pattern="^(directed|bidirectional)$")
    source_document_id: Optional[int] = None
    source_page_ref: Optional[str] = Field(default="", max_length=100)
    rationale: Optional[str] = Field(default="", max_length=500)


class CreatePersonalNodeRequest(BaseModel):
    node_type: str = Field(..., pattern="^(concept|formula|chapter)$")
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = Field(default="", max_length=1000)
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    connect_to_node_id: Optional[int] = None
    relationship_type: str = Field(
        default="related_to",
        pattern="^(contains|belongs_to|prerequisite_of|builds_upon|related_to|applies_to|explained_by|supported_by_document)$",
    )


class ReviewRelationshipRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject)$")
    corrected_relationship_type: Optional[str] = Field(
        default=None,
        pattern="^(contains|belongs_to|prerequisite_of|builds_upon|related_to|applies_to|explained_by|supported_by_document)$",
    )


class KnowledgeGraphNodeDetailsResponse(BaseModel):
    node: KnowledgeGraphNodeRead
    prerequisites: List[KnowledgeGraphNodeRead] = Field(default_factory=list)
    unlocks: List[KnowledgeGraphNodeRead] = Field(default_factory=list)
    related_concepts: List[KnowledgeGraphNodeRead] = Field(default_factory=list)
    relevant_documents: List[Dict[str, Any]] = Field(default_factory=list)
    learning_evidence: Optional[Dict[str, Any]] = None
    revision_recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    relationships: List[KnowledgeGraphRelationshipRead] = Field(default_factory=list)


class LearningPathGenerateRequest(BaseModel):
    subject_id: Optional[int] = None
    target_topic_id: Optional[int] = None
    exam_id: Optional[int] = None
    goal_title: Optional[str] = Field(default=None, max_length=255)
    include_completed: bool = False
    include_approved_ai_suggestions: bool = True


class LearningPathStepRead(BaseModel):
    step_order: int
    node_id: int
    topic_id: int
    title: str
    subject_id: Optional[int] = None
    subject_name: str = ""
    unit_number: int = 1
    difficulty: str = "medium"
    estimated_minutes: int = 45
    is_completed: bool = False
    learning_state: str = "Not Started"
    evidence_confidence: str = "Insufficient evidence"
    prerequisite_titles: List[str] = Field(default_factory=list)
    incomplete_prerequisite_titles: List[str] = Field(default_factory=list)
    reason: str = ""


class LearningPathResponse(BaseModel):
    id: int
    goal_title: str
    subject_id: Optional[int] = None
    target_topic_id: Optional[int] = None
    exam_id: Optional[int] = None
    target_deadline: Optional[date] = None
    total_estimated_minutes: int = 0
    steps: List[LearningPathStepRead] = Field(default_factory=list)
    cycles_detected: List[List[str]] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    status: str = "draft"
    linked_study_plan_id: Optional[int] = None
    created_at: datetime


# ==============================================================================
# Exam Survival Mode, Past Papers & Revision Kits
# ==============================================================================

class ExamSurvivalGenerateRequest(BaseModel):
    examination_id: Optional[int] = None
    subject_ids: List[int] = Field(default_factory=list)
    unit_ids: List[int] = Field(default_factory=list)
    window_type: str = Field(default="48h", pattern="^(24h|48h|3d|7d|15d|custom)$")
    custom_exam_date: Optional[date] = None
    custom_exam_time: Optional[str] = Field(default="09:00", max_length=10)
    daily_study_hours: Optional[float] = Field(default=None, ge=0.5, le=14.0)
    preferred_periods: List[str] = Field(default_factory=list)
    preferred_language: Optional[str] = Field(default=None, max_length=30)
    explanation_depth: str = Field(default="exam_focused", pattern="^(concise|exam_focused|comprehensive)$")
    revision_approach: str = Field(default="balanced", pattern="^(high_yield_first|past_paper_driven|balanced|flashcard_intensive)$")
    past_paper_document_ids: List[int] = Field(default_factory=list)
    student_priority_topic_ids: List[int] = Field(default_factory=list)


class ExamSurvivalPlanResponse(BaseModel):
    id: int
    title: str
    examination_id: Optional[int] = None
    study_plan_id: Optional[int] = None
    window_type: str
    is_hypothetical_deadline: bool
    exam_date: date
    exam_time: Optional[str] = None
    hours_remaining: float
    available_study_hours: float
    preferred_language: str
    explanation_depth: str
    revision_approach: str
    priority_topics: List[Dict[str, Any]] = Field(default_factory=list)
    proposed_sessions: List[Dict[str, Any]] = Field(default_factory=list)
    unscheduled_topics: List[Dict[str, Any]] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    past_paper_summary: Dict[str, Any] = Field(default_factory=dict)
    readiness: Dict[str, Any] = Field(default_factory=dict)
    status: str
    disclaimer: str = (
        "Preparation guidance only. Does not predict official exam questions, guarantee pass marks, or recommend sacrificing essential sleep."
    )
    created_at: datetime


class RevisionKitGenerateRequest(BaseModel):
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    survival_plan_id: Optional[int] = None
    title: Optional[str] = Field(default=None, max_length=255)
    language: str = Field(default="english", pattern="^(english|hindi|nepali)$")
    kit_type: str = Field(default="comprehensive", pattern="^(comprehensive|formulas|questions|checklist)$")
    save_to_notebook: bool = True


class RevisionKitResponse(BaseModel):
    id: int
    title: str
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    survival_plan_id: Optional[int] = None
    language: str
    kit_type: str
    summary_markdown: str
    definitions: List[Dict[str, Any]] = Field(default_factory=list)
    formulas: List[Dict[str, Any]] = Field(default_factory=list)
    short_answers: List[Dict[str, Any]] = Field(default_factory=list)
    long_answers: List[Dict[str, Any]] = Field(default_factory=list)
    worked_examples: List[Dict[str, Any]] = Field(default_factory=list)
    diagrams: List[Dict[str, Any]] = Field(default_factory=list)
    practice_questions: List[Dict[str, Any]] = Field(default_factory=list)
    viva_questions: List[Dict[str, Any]] = Field(default_factory=list)
    checklist: List[Dict[str, Any]] = Field(default_factory=list)
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    saved_note_id: Optional[int] = None
    created_at: datetime


class AnalyzePastPaperRequest(BaseModel):
    document_id: int
    subject_id: Optional[int] = None
    paper_classification: str = Field(
        default="university_previous",
        pattern="^(university_previous|internal_exam|model_paper|practice_paper)$",
    )
    exam_year: Optional[str] = Field(default=None, max_length=30)
    exam_session: Optional[str] = Field(default=None, max_length=60)


class ExtractedPastQuestionRead(BaseModel):
    id: int
    document_id: int
    document_name: Optional[str] = None
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    question_number: str
    question_text: str
    marks: Optional[float] = None
    marks_display: str
    exam_year: str
    topic_label: str
    source_page: Optional[int] = None
    similarity_cluster_id: Optional[str] = None


class PastPaperAnalysisResponse(BaseModel):
    id: int
    document_id: int
    document_name: str
    subject_id: Optional[int] = None
    paper_classification: str
    exam_year: str
    exam_session: str
    extraction_status: str
    extraction_note: str = ""
    questions_extracted_count: int
    questions: List[ExtractedPastQuestionRead] = Field(default_factory=list)
    created_at: datetime


class RecurringQuestionAnalysisResponse(BaseModel):
    total_unique_papers: int
    total_extracted_questions: int
    limited_evidence_notice: Optional[str] = None
    repeated_questions: List[Dict[str, Any]] = Field(default_factory=list)
    recurring_topics: List[Dict[str, Any]] = Field(default_factory=list)
    marks_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    year_wise_coverage: List[Dict[str, Any]] = Field(default_factory=list)
    disclaimer: str = (
        "Observed historical patterns across uploaded papers only — does not predict guaranteed future examination questions."
    )


# ==============================================================================
# Advanced Focus Mode & Academic Productivity
# ==============================================================================

class AdvancedFocusStartRequest(BaseModel):
    client_session_uuid: str = Field(..., min_length=6, max_length=64)
    session_id: Optional[int] = None
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    mode: str = Field(default="pomodoro", pattern="^(pomodoro|custom|short_break|long_break)$")
    planned_minutes: int = Field(default=25, ge=1, le=180)
    session_objective: str = Field(default="", max_length=255)
    linked_document_ids: List[int] = Field(default_factory=list)


class AdvancedFocusUpdateRequest(BaseModel):
    action: str = Field(..., pattern="^(heartbeat|pause|resume|update_notes|complete|stop)$")
    elapsed_seconds: Optional[int] = Field(default=None, ge=0, le=36000)
    quick_notes: Optional[str] = None
    reflection_text: Optional[str] = None
    fullscreen_used: Optional[bool] = None
    mark_linked_session_completed: bool = False
    mark_topic_completed: bool = False
    confidence_rating: Optional[int] = Field(default=None, ge=1, le=5)
    save_quick_notes_to_notebook: bool = False


class AdvancedFocusSessionResponse(BaseModel):
    timer_log_id: int
    advanced_session_id: int
    client_session_uuid: str
    mode: str
    status: str
    planned_minutes: int
    actual_seconds: int
    paused_total_seconds: int = 0
    started_at: datetime
    ended_at: Optional[datetime] = None
    study_session_id: Optional[int] = None
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    session_objective: str = ""
    quick_notes: str = ""
    reflection_text: str = ""
    linked_document_ids: List[int] = Field(default_factory=list)
    fullscreen_used: bool = False
    saved_note_id: Optional[int] = None


# ==============================================================================
# Admin Operational Monitoring (Zero PII)
# ==============================================================================

class AdminPhase10Monitoring(BaseModel):
    knowledge_graphs_generated: int = 0
    graph_generation_failures: int = 0
    relationship_validation_failures: int = 0
    total_graph_nodes: int = 0
    total_graph_relationships: int = 0
    learning_paths_generated: int = 0
    exam_survival_plans_generated: int = 0
    revision_kits_generated: int = 0
    past_paper_analyses: int = 0
    extracted_past_questions: int = 0
    advanced_focus_sessions: int = 0
    related_workflow_executions: int = 0
    privacy_notice: str = (
        "Strictly anonymized aggregate Phase 10 operational counts; student documents, graphs, notes, and schedules remain isolated."
    )
