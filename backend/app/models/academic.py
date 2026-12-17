"""
Academic Models for StudyOrbit AI Phase 4:
Intelligent AI Syllabus Upload, Document Processing and Academic Knowledge Management.

Includes:
- SubjectUnit: Units/Chapters within a subject
- SubjectTopic: Granular topics within a unit with progress tracking
- TopicPrerequisite: Prerequisite relationships between topics
- UploadedDocument: Multi-format uploaded syllabi and academic documents
- DocumentChunk: Text chunks for semantic retrieval / PostgreSQL Full-Text Search
- SyllabusExtractionJob: AI extraction pipeline tracking and structured cache
"""

from datetime import datetime
from typing import List, Optional, Any, Dict
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    JSON,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.base import TimestampMixin


class SubjectUnit(Base, TimestampMixin):
    """
    Academic Unit or Chapter within a Subject.
    Organizes topics hierarchically with estimated study hours.
    """
    __tablename__ = "subject_units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    estimated_hours: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    subject: Mapped["StudentSubject"] = relationship("StudentSubject", back_populates="units")
    topics: Mapped[List["SubjectTopic"]] = relationship(
        "SubjectTopic",
        back_populates="unit",
        cascade="all, delete-orphan",
        order_by="SubjectTopic.order_index",
    )

    def __repr__(self) -> str:
        return f"<SubjectUnit id={self.id} unit={self.unit_number} title='{self.title}'>"


class SubjectTopic(Base, TimestampMixin):
    """
    Granular academic topic within a unit.
    Supports student completion tracking, difficulty rating, estimated study time,
    and learning objectives.
    """
    __tablename__ = "subject_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    unit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subject_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)  # easy, medium, hard, very_hard
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    learning_objectives: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    marks_weightage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    source_page_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default="")

    # Relationships
    unit: Mapped["SubjectUnit"] = relationship("SubjectUnit", back_populates="topics")
    subject: Mapped["StudentSubject"] = relationship("StudentSubject", back_populates="topics")
    prerequisites: Mapped[List["TopicPrerequisite"]] = relationship(
        "TopicPrerequisite",
        foreign_keys="TopicPrerequisite.topic_id",
        back_populates="topic",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<SubjectTopic id={self.id} title='{self.title}' completed={self.is_completed}>"


class TopicPrerequisite(Base):
    """
    Directed prerequisite dependency graph between topics.
    Allows StudyOrbit AI agents to construct topologically sorted learning sequences.
    """
    __tablename__ = "topic_prerequisites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    topic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prerequisite_topic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    topic: Mapped["SubjectTopic"] = relationship(
        "SubjectTopic", foreign_keys=[topic_id], back_populates="prerequisites"
    )
    prerequisite_topic: Mapped["SubjectTopic"] = relationship(
        "SubjectTopic", foreign_keys=[prerequisite_topic_id]
    )

    def __repr__(self) -> str:
        return f"<TopicPrerequisite topic_id={self.topic_id} requires={self.prerequisite_topic_id}>"


class UploadedDocument(Base, TimestampMixin):
    """
    Records files uploaded by students (PDF, DOCX, TXT) for AI syllabus parsing
    and academic knowledge management.
    """
    __tablename__ = "uploaded_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)  # "pdf", "docx", "txt"
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # SHA-256
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default="uploaded", nullable=False, index=True
    )  # uploaded, validating, extracting, analyzed, review_required, completed, failed
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_scanned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extraction_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    indexing_status: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False, index=True
    )  # pending, indexing, indexed, partial, failed
    indexed_chunks_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_indexed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieval_mode: Mapped[str] = mapped_column(
        String(60), default="postgresql_fts_only", nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="documents")
    subject: Mapped[Optional["StudentSubject"]] = relationship("StudentSubject", back_populates="documents")
    chunks: Mapped[List["DocumentChunk"]] = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )
    extraction_jobs: Mapped[List["SyllabusExtractionJob"]] = relationship(
        "SyllabusExtractionJob", back_populates="document", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<UploadedDocument id={self.id} filename='{self.filename}' status={self.status}>"


class DocumentChunk(Base):
    """
    Partitioned segments of parsed syllabus and academic text.
    Indexed using PostgreSQL Full-Text Search (tsvector / GIN) for fast keyword & semantic retrieval.
    """
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("uploaded_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    chapter_heading: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    unit_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_units.id", ondelete="SET NULL"), nullable=True
    )
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    indexed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    document: Mapped["UploadedDocument"] = relationship("UploadedDocument", back_populates="chunks")

    def __repr__(self) -> str:
        return f"<DocumentChunk id={self.id} doc={self.document_id} chunk={self.chunk_index}>"


class SyllabusExtractionJob(Base, TimestampMixin):
    """
    State tracking and intermediate cache for the AI Syllabus Analyzer Agent.
    Stores raw Gemini LLM outputs, structured unit/topic proposals, and review flags.
    """
    __tablename__ = "syllabus_extraction_jobs"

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
    status: Mapped[str] = mapped_column(
        String(50), default="pending", nullable=False, index=True
    )  # pending, processing, review_ready, completed, failed
    ai_provider: Mapped[str] = mapped_column(String(50), default="gemini", nullable=False)
    ai_model: Mapped[str] = mapped_column(String(50), default="gemini-1.5-flash", nullable=False)
    raw_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    structured_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    reviewed_by_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    applied_to_subject: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    document: Mapped["UploadedDocument"] = relationship("UploadedDocument", back_populates="extraction_jobs")
    subject: Mapped[Optional["StudentSubject"]] = relationship("StudentSubject")

    def __repr__(self) -> str:
        return f"<SyllabusExtractionJob id={self.id} doc={self.document_id} status={self.status}>"
