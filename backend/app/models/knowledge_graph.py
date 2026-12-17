"""
Phase 10 Academic Knowledge Graph & Intelligent Learning Path PostgreSQL Models.

Supports:
- Node types: subject, unit, chapter, topic, concept, formula, academic_resource
- Relationship types: contains, belongs_to, prerequisite_of, builds_upon, related_to, applies_to, explained_by, supported_by_document
- Provenance tracking distinguishing confirmed_syllabus, verified_document, student_created, and ai_suggested
- Duplicate prevention via unique keys and composite unique constraints
- Intelligent Learning Path proposals respecting prerequisite DAGs
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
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


KG_NODE_TYPES = (
    "subject",
    "unit",
    "chapter",
    "topic",
    "concept",
    "formula",
    "academic_resource",
)

KG_RELATIONSHIP_TYPES = (
    "contains",
    "belongs_to",
    "prerequisite_of",
    "builds_upon",
    "related_to",
    "applies_to",
    "explained_by",
    "supported_by_document",
)

KG_ORIGINS = (
    "confirmed_syllabus",
    "verified_document",
    "student_created",
    "ai_suggested",
)


class KnowledgeGraphNode(Base, TimestampMixin):
    """
    Academic Knowledge Graph node linked to student-owned curriculum entities
    or verified extracted concepts/formulas/documents.
    """
    __tablename__ = "knowledge_graph_nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    node_key: Mapped[str] = mapped_column(String(180), nullable=False)
    node_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")

    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    unit_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_units.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_document_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_page_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default="")

    origin: Mapped[str] = mapped_column(
        String(40), default="confirmed_syllabus", nullable=False, index=True
    )  # confirmed_syllabus, verified_document, student_created, ai_suggested
    verification_status: Mapped[str] = mapped_column(
        String(30), default="confirmed", nullable=False, index=True
    )  # confirmed, pending_review, approved, rejected

    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(20), default="10.0.0", nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "node_key", name="uq_kg_node_user_key"),
        Index("ix_kg_nodes_user_type_subject", "user_id", "node_type", "subject_id"),
    )


class KnowledgeGraphRelationship(Base, TimestampMixin):
    """
    Directed or associative relationship between two student-owned KnowledgeGraphNode records.
    Maintains provenance, source document reference, and student review state.
    """
    __tablename__ = "knowledge_graph_relationships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_node_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("knowledge_graph_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_node_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("knowledge_graph_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(20), default="directed", nullable=False)  # directed, bidirectional

    origin: Mapped[str] = mapped_column(
        String(40), default="confirmed_syllabus", nullable=False, index=True
    )  # confirmed_syllabus, verified_document, student_created, ai_suggested
    verification_status: Mapped[str] = mapped_column(
        String(30), default="confirmed", nullable=False, index=True
    )  # confirmed, pending_review, approved, rejected

    source_document_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("uploaded_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_page_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default="")
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(20), default="10.0.0", nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "source_node_id",
            "target_node_id",
            "relationship_type",
            name="uq_kg_relationship_unique",
        ),
        Index("ix_kg_rel_user_type_status", "user_id", "relationship_type", "verification_status"),
    )


class KnowledgeGraphGenerationRun(Base):
    """
    Operational audit log of Knowledge Graph generation & AI suggestion runs (zero PII in Admin metrics).
    """
    __tablename__ = "knowledge_graph_generation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True
    )
    workflow_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="completed", nullable=False)  # completed, failed, partial
    nodes_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    relationships_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ai_suggestions_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_failures_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_errors_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class LearningPathProposal(Base, TimestampMixin):
    """
    Deterministic topologically ordered Intelligent Learning Path tailored to a student goal.
    Supports missing-prerequisite detection, cycle rejection notes, and Study Planner opt-in.
    """
    __tablename__ = "learning_path_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("student_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subject_topics.id", ondelete="SET NULL"), nullable=True
    )
    exam_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("examinations.id", ondelete="SET NULL"), nullable=True
    )
    goal_title: Mapped[str] = mapped_column(String(255), nullable=False)
    target_deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    include_ai_suggestions: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    ordered_steps_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    cycles_detected_json: Mapped[List[List[str]]] = mapped_column(JSON, default=list, nullable=False)
    warnings_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    total_estimated_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="draft", nullable=False, index=True
    )  # draft, suggested_to_planner, approved
    linked_study_plan_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("study_plans.id", ondelete="SET NULL"), nullable=True
    )
    algorithm_version: Mapped[str] = mapped_column(String(20), default="10.0.0", nullable=False)
