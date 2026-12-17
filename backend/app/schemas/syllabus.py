"""
Pydantic Schemas for StudyOrbit AI Phase 4:
Intelligent AI Syllabus Upload, Document Processing and Academic Knowledge Management.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ConfigDict


# =====================================================================
# Extracted Syllabus Schemas (AI Pipeline)
# =====================================================================

class ExtractedTopic(BaseModel):
    """Granular topic extracted by AI syllabus analyzer."""
    model_config = ConfigDict(from_attributes=True)

    title: str = Field(..., description="Topic title")
    description: Optional[str] = Field(default="", description="Summary of subtopics or concepts")
    estimated_minutes: int = Field(default=60, ge=10, le=600, description="Estimated study duration in minutes")
    difficulty: str = Field(default="medium", description="Difficulty: easy, medium, hard, very_hard")
    marks_weightage: float = Field(default=0.0, ge=0.0, description="Exam marks or weightage percentage")
    learning_objectives: List[str] = Field(default_factory=list, description="Specific learning outcomes")
    prerequisites: List[str] = Field(default_factory=list, description="Titles of prerequisite topics")
    source_page_ref: Optional[str] = Field(default="", description="Reference page or section in uploaded document")


class ExtractedUnit(BaseModel):
    """Academic unit or chapter extracted by AI syllabus analyzer."""
    model_config = ConfigDict(from_attributes=True)

    unit_number: int = Field(..., ge=1, description="Unit or chapter index")
    title: str = Field(..., description="Unit or chapter name")
    description: Optional[str] = Field(default="", description="Summary of chapter focus")
    estimated_hours: float = Field(default=10.0, ge=0.5, description="Estimated study hours for this unit")
    topics: List[ExtractedTopic] = Field(default_factory=list, description="Contained topics")


class ExtractedSyllabus(BaseModel):
    """Complete structured syllabus extracted from uploaded document."""
    model_config = ConfigDict(from_attributes=True)

    course: Optional[str] = Field(default="", description="Degree program or course")
    subject_name: str = Field(..., description="Formal subject name")
    subject_code: Optional[str] = Field(default="", description="Official subject or course code")
    semester: Optional[str] = Field(default="", description="Academic semester or term")
    academic_year: Optional[str] = Field(default="", description="Academic year")
    total_credits: int = Field(default=4, ge=1, le=20, description="Course credit value")
    exam_date: Optional[str] = Field(default=None, description="Target exam date YYYY-MM-DD")
    overall_difficulty: str = Field(default="medium", description="easy, medium, hard, very_hard")
    estimated_total_study_hours: float = Field(default=40.0, ge=1.0, description="Sum of recommended study hours")
    units: List[ExtractedUnit] = Field(default_factory=list, description="Extracted units and chapters")
    prerequisites_summary: List[str] = Field(default_factory=list, description="Foundational requirements")
    recommended_textbooks: List[str] = Field(default_factory=list, description="Referenced textbooks/materials")
    confidence_score: float = Field(default=0.90, ge=0.0, le=1.0, description="AI extraction confidence")
    is_ai_estimate: bool = Field(default=True, description="Distinguishes AI-estimated values from verbatim document facts")


# =====================================================================
# Subject CRUD Schemas
# =====================================================================

class TopicCreate(BaseModel):
    unit_id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    estimated_minutes: int = Field(default=60, ge=10, le=600)
    difficulty: str = Field(default="medium")
    marks_weightage: float = Field(default=0.0, ge=0.0)
    order_index: int = Field(default=0, ge=0)
    learning_objectives: List[str] = Field(default_factory=list)
    source_page_ref: Optional[str] = None


class TopicUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    is_completed: Optional[bool] = None
    estimated_minutes: Optional[int] = None
    difficulty: Optional[str] = None
    marks_weightage: Optional[float] = None
    order_index: Optional[int] = None
    learning_objectives: Optional[List[str]] = None
    source_page_ref: Optional[str] = None


class TopicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    subject_id: int
    user_id: int
    title: str
    description: Optional[str] = None
    is_completed: bool
    completed_at: Optional[datetime] = None
    estimated_minutes: int
    difficulty: str
    order_index: int
    learning_objectives: List[str]
    marks_weightage: float
    source_page_ref: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class UnitCreate(BaseModel):
    subject_id: Optional[int] = None
    unit_number: int = Field(..., ge=1)
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    estimated_hours: float = Field(default=10.0, ge=0.5)
    order_index: int = Field(default=0, ge=0)


class UnitUpdate(BaseModel):
    unit_number: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None
    estimated_hours: Optional[float] = None
    order_index: Optional[int] = None


class UnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    user_id: int
    unit_number: int
    title: str
    description: Optional[str] = None
    estimated_hours: float
    order_index: int
    topics: List[TopicRead] = Field(default_factory=list)
    total_topics: int = 0
    completed_topics: int = 0
    progress_percentage: float = 0.0
    created_at: datetime
    updated_at: datetime


class SubjectCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=255)
    credits: int = Field(default=4, ge=1, le=20)
    exam_date: Optional[str] = None
    target_grade: str = Field(default="A", max_length=10)
    priority: str = Field(default="medium")  # high, medium, low
    difficulty: str = Field(default="medium")  # easy, medium, hard, very_hard
    color: Optional[str] = Field(default="#6366F1")
    description: Optional[str] = None


class SubjectUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    credits: Optional[int] = None
    exam_date: Optional[str] = None
    target_grade: Optional[str] = None
    priority: Optional[str] = None
    difficulty: Optional[str] = None
    color: Optional[str] = None
    description: Optional[str] = None
    syllabus_status: Optional[str] = None


class SubjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    profile_id: Optional[int] = None
    code: str
    name: str
    credits: int
    exam_date: Optional[str] = None
    target_grade: str
    priority: str
    difficulty: str
    color: Optional[str] = None
    description: Optional[str] = None
    syllabus_status: str
    units: List[UnitRead] = Field(default_factory=list)
    total_units: int = 0
    total_topics: int = 0
    completed_topics: int = 0
    progress_percentage: float = 0.0
    created_at: datetime
    updated_at: datetime


# =====================================================================
# Document Library Schemas
# =====================================================================

class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject_id: Optional[int] = None
    filename: str
    stored_filename: str
    file_size_bytes: int
    file_type: str
    mime_type: str
    file_hash: str
    extracted_char_count: int
    page_count: int
    status: str
    error_message: Optional[str] = None
    is_scanned: bool
    indexing_status: Optional[str] = "pending"
    indexed_chunks_count: int = 0
    last_indexed_at: Optional[datetime] = None
    retrieval_mode: Optional[str] = None
    extraction_metadata: Dict[str, Any]
    created_at: datetime
    updated_at: datetime


class DocumentChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    document_name: str
    subject_id: Optional[int] = None
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    content: str
    rank: float


# =====================================================================
# Review and Confirmation Schemas
# =====================================================================

class SyllabusReviewPayload(BaseModel):
    """
    Client submission to confirm/commit reviewed syllabus into confirmed Subject, Units, and Topics.
    Allows students to modify unit titles, add/remove topics, and adjust hours before saving.
    """
    subject_id: Optional[int] = Field(default=None, description="Target existing subject ID, or None to create a new subject")
    code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=255)
    credits: int = Field(default=4, ge=1, le=20)
    exam_date: Optional[str] = None
    target_grade: str = Field(default="A")
    priority: str = Field(default="medium")
    difficulty: str = Field(default="medium")
    color: Optional[str] = Field(default="#6366F1")
    description: Optional[str] = None
    units: List[ExtractedUnit] = Field(..., min_length=1)
