"""
Pydantic Schemas for Phase 7:
Advanced AI Personal Tutor, Hybrid RAG Retrieval, Verified Citations,
Persistent Conversations, Academic Notes, Intelligent Diagrams,
Flashcard Studio, Practice Questions, Document Exports & Admin Monitoring.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


# ==============================================================================
# RAG, Chunking, Indexing & Citation Schemas
# ==============================================================================

class DocumentIndexResponse(BaseModel):
    document_id: int
    indexing_status: str
    retrieval_method: str
    total_chunks: int
    embedded_chunks: int
    embedding_model: Optional[str] = None
    dimensions: Optional[int] = None
    pgvector_available: bool = False
    is_scanned_warning: bool = False
    message: str


class VerifiedCitationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    document_id: Optional[int] = None
    chunk_id: Optional[int] = None
    document_title: str
    page_number: Optional[int] = None
    section_heading: Optional[str] = None
    excerpt: str
    relevance_score: float = 0.0
    verified: bool = True


class RetrievalChunkResult(BaseModel):
    chunk_id: int
    document_id: int
    document_name: str
    subject_id: Optional[int] = None
    page_number: Optional[int] = None
    section_heading: Optional[str] = None
    chapter_heading: Optional[str] = None
    content: str
    fts_rank: float = 0.0
    vector_similarity: Optional[float] = None
    hybrid_score: float = 0.0


class RetrievalSearchResponse(BaseModel):
    query: str
    retrieval_method: str
    pgvector_available: bool = False
    results: List[RetrievalChunkResult]


class DocumentPagePreviewResponse(BaseModel):
    document_id: int
    document_title: str
    file_type: str
    page_number: int
    total_pages: int
    page_text: str
    chunks_on_page: List[Dict[str, Any]] = Field(default_factory=list)


# ==============================================================================
# Persistent Tutor Conversations & Messages
# ==============================================================================

VALID_TEACHING_MODES = (
    "beginner",
    "concept_learning",
    "examination",
    "numerical",
    "programming",
    "revision",
    "socratic",
    "viva",
)

VALID_SOURCE_MODES = (
    "hybrid",
    "my_documents",
    "my_syllabus",
    "general",
    "selected_document",
)

VALID_LANGUAGES = ("en", "hi", "ne", "en_hi", "en_ne")


class ConversationCreate(BaseModel):
    title: Optional[str] = Field("New Academic Conversation", max_length=255)
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    study_session_id: Optional[int] = None
    selected_document_id: Optional[int] = None
    teaching_mode: Optional[str] = Field(None, pattern="^(beginner|concept_learning|examination|numerical|programming|revision|socratic|viva)$")
    preferred_language: Optional[str] = Field(None, pattern="^(en|hi|ne|en_hi|en_ne)$")
    source_mode: Optional[str] = Field(None, pattern="^(hybrid|my_documents|my_syllabus|general|selected_document)$")
    use_personal_context: Optional[bool] = None


class ConversationUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    selected_document_id: Optional[int] = None
    teaching_mode: Optional[str] = Field(None, pattern="^(beginner|concept_learning|examination|numerical|programming|revision|socratic|viva)$")
    preferred_language: Optional[str] = Field(None, pattern="^(en|hi|ne|en_hi|en_ne)$")
    source_mode: Optional[str] = Field(None, pattern="^(hybrid|my_documents|my_syllabus|general|selected_document)$")
    use_personal_context: Optional[bool] = None
    is_pinned: Optional[bool] = None
    is_archived: Optional[bool] = None


class TutorMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    status: str
    teaching_mode: Optional[str] = None
    language: Optional[str] = None
    source_mode: Optional[str] = None
    retrieval_method: Optional[str] = None
    model_name: Optional[str] = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    error_message: Optional[str] = None
    workflow_id: Optional[str] = None
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    citations: List[VerifiedCitationRead] = Field(default_factory=list)
    created_at: datetime


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    study_session_id: Optional[int] = None
    selected_document_id: Optional[int] = None
    title: str
    teaching_mode: str
    preferred_language: str
    source_mode: str
    use_personal_context: bool
    is_pinned: bool
    is_archived: bool
    running_summary: Optional[str] = ""
    last_message_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    conversation: ConversationRead
    messages: List[TutorMessageRead]
    total_messages: int
    page: int
    limit: int


class TutorMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    selected_document_id: Optional[int] = None
    teaching_mode: Optional[str] = Field(None, pattern="^(beginner|concept_learning|examination|numerical|programming|revision|socratic|viva)$")
    language: Optional[str] = Field(None, pattern="^(en|hi|ne|en_hi|en_ne)$")
    source_mode: Optional[str] = Field(None, pattern="^(hybrid|my_documents|my_syllabus|general|selected_document)$")
    use_personal_context: Optional[bool] = None
    exam_marks: Optional[int] = Field(None, ge=1, le=50)
    include_diagram: bool = False
    request_uuid: Optional[str] = Field(None, max_length=64)


class TutorSendResponse(BaseModel):
    conversation: ConversationRead
    user_message: TutorMessageRead
    assistant_message: TutorMessageRead


# ==============================================================================
# Examination Answer Generator & Academic Notes
# ==============================================================================

class GenerateExamAnswerRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    marks: int = Field(5, ge=1, le=50)
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")
    include_diagram: bool = True
    source_mode: str = Field("hybrid", pattern="^(hybrid|my_documents|my_syllabus|general|selected_document)$")
    selected_document_id: Optional[int] = None


class GenerateNotesRequest(BaseModel):
    note_type: str = Field(
        "unit",
        pattern="^(subject|unit|chapter|topic|short_revision|detailed_exam|important_qa|formula_sheet|definitions|last_minute)$",
    )
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    custom_topic: Optional[str] = Field(None, max_length=500)
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")
    note_length: str = Field("standard", pattern="^(concise|standard|comprehensive)$")
    difficulty: str = Field("medium", pattern="^(easy|medium|hard|very_hard)$")
    exam_marks: Optional[int] = Field(None, ge=1, le=50)
    include_diagrams: bool = True
    include_examples: bool = True
    include_formulas: bool = True
    include_practice_questions: bool = True
    include_revision_summary: bool = True
    save_to_notebook: bool = True


class AcademicNoteCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    note_type: str = Field("personal", max_length=40)
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    conversation_id: Optional[int] = None
    content_markdown: str = Field(..., min_length=1)
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")
    difficulty: str = Field("medium", max_length=30)
    tags: List[str] = Field(default_factory=list)
    is_pinned: bool = False


class AcademicNoteUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    content_markdown: Optional[str] = None
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    tags: Optional[List[str]] = None
    is_pinned: Optional[bool] = None


class AcademicNoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    conversation_id: Optional[int] = None
    title: str
    note_type: str
    content_markdown: str
    language: str
    difficulty: str
    tags: List[str] = Field(default_factory=list)
    topic_coverage: Dict[str, Any] = Field(default_factory=dict)
    source_references: List[Dict[str, Any]] = Field(default_factory=list)
    origin: str
    is_pinned: bool
    created_at: datetime
    updated_at: datetime


# ==============================================================================
# Academic Diagrams
# ==============================================================================

class GenerateDiagramRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=1000)
    diagram_type: str = Field(
        "flowchart",
        pattern="^(flowchart|block|architecture|process|concept_map|tree|dfd|network|sequence|state|algorithm)$",
    )
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    conversation_id: Optional[int] = None
    note_id: Optional[int] = None
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")


class AcademicDiagramRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    conversation_id: Optional[int] = None
    note_id: Optional[int] = None
    title: str
    diagram_type: str
    mermaid_syntax: str
    is_syntax_valid: bool
    validation_error: Optional[str] = None
    explanation: str
    text_alternative: str
    created_at: datetime


class RepairDiagramRequest(BaseModel):
    mermaid_syntax: str = Field(..., min_length=1, max_length=12000)
    context_hint: Optional[str] = Field(None, max_length=400)
    allow_ai_regeneration: bool = True
    force_regenerate: bool = False
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")


class RepairDiagramResponse(BaseModel):
    is_valid: bool
    repaired: bool
    repair_mode: str  # valid_as_is | deterministic_repair | ai_regenerated | unrepairable
    mermaid_syntax: str
    extracted_caption: Optional[str] = None
    text_alternative: str
    diagnostic_error: Optional[str] = None


# ==============================================================================
# Flashcards & Spaced Repetition
# ==============================================================================

class FlashcardDeckCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = ""
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None


class FlashcardCreate(BaseModel):
    deck_id: int
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    card_type: str = Field("qa", pattern="^(definition|formula|concept|qa|fill_blank|comparison|numerical)$")
    front_text: str = Field(..., min_length=2, max_length=2000)
    back_text: str = Field(..., min_length=1, max_length=4000)
    difficulty: str = Field("medium", pattern="^(easy|medium|hard)$")
    source_reference: Optional[str] = ""


class FlashcardUpdate(BaseModel):
    front_text: Optional[str] = None
    back_text: Optional[str] = None
    card_type: Optional[str] = None
    difficulty: Optional[str] = None


class GenerateFlashcardsRequest(BaseModel):
    deck_id: Optional[int] = None
    deck_title: Optional[str] = Field(None, max_length=255)
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    topic_id: Optional[int] = None
    document_id: Optional[int] = None
    note_id: Optional[int] = None
    conversation_id: Optional[int] = None
    count: int = Field(8, ge=1, le=25)
    card_types: List[str] = Field(default_factory=lambda: ["definition", "formula", "concept", "qa"])
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")


class FlashcardRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    deck_id: int
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    card_type: str
    front_text: str
    back_text: str
    difficulty: str
    source_reference: Optional[str] = ""
    next_review_date: Optional[date] = None
    interval_days: int
    ease_factor: float
    repetitions: int
    created_at: datetime


class FlashcardDeckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    note_id: Optional[int] = None
    title: str
    description: Optional[str] = ""
    source_type: str
    cards_count: int = 0
    due_count: int = 0
    cards: List[FlashcardRead] = Field(default_factory=list)
    created_at: datetime


class FlashcardReviewRequest(BaseModel):
    rating: str = Field(..., pattern="^(again|hard|good|easy)$")


class FlashcardReviewResponse(BaseModel):
    flashcard: FlashcardRead
    rating: str
    previous_interval_days: int
    new_interval_days: int
    next_review_date: date


# ==============================================================================
# Important Practice Questions & Document Exports
# ==============================================================================

class GeneratePracticeQuestionsRequest(BaseModel):
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    document_id: Optional[int] = None
    topic_focus: Optional[str] = Field(None, max_length=400)
    difficulty: str = Field("medium", pattern="^(easy|medium|hard|mixed)$")
    question_types: List[str] = Field(
        default_factory=lambda: ["short_answer", "long_answer", "numerical", "conceptual", "viva"]
    )
    count: int = Field(8, ge=1, le=20)
    language: str = Field("en", pattern="^(en|hi|ne|en_hi|en_ne)$")


class PracticeQuestionSetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: Optional[int] = None
    unit_id: Optional[int] = None
    document_id: Optional[int] = None
    title: str
    difficulty: str
    question_types: List[str]
    questions: List[Dict[str, Any]]
    created_at: datetime


class ExportCreateRequest(BaseModel):
    source_type: str = Field(..., pattern="^(note|flashcard_deck|conversation|practice_questions)$")
    source_id: int
    export_format: str = Field("pdf", pattern="^(pdf|md)$")


class AcademicExportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_type: str
    source_id: int
    export_format: str
    filename: str
    file_size_bytes: int
    language: str
    created_at: datetime


# ==============================================================================
# Admin AI Tutor & RAG Telemetry (Aggregate Only - Zero Private Leakage)
# ==============================================================================

class AdminTutorMonitoringTelemetry(BaseModel):
    total_tutor_requests: int = 0
    successful_tutor_requests: int = 0
    failed_tutor_requests: int = 0
    total_conversations: int = 0
    total_academic_notes: int = 0
    total_flashcard_decks: int = 0
    total_flashcards: int = 0
    total_diagrams: int = 0
    total_indexed_documents: int = 0
    total_document_chunks: int = 0
    total_vector_embeddings: int = 0
    average_response_duration_ms: float = 0.0
    total_tokens_used: int = 0
    estimated_cost_usd: float = 0.0
    cost_note: str = "Estimated token cost based on configured rate; refer to Google AI Studio billing for actual charges."
    provider_quota_errors: int = 0
    provider_auth_errors: int = 0
    model_availability_errors: int = 0
    active_retrieval_method: str = "postgresql_fts_only"
    pgvector_available: bool = False
