"""
Multi-Agent Workflow & Execution Tracking Models for StudyOrbit AI Phase 5:
Real Multi-Agent AI Engine and Intelligent Agent Orchestration.

Includes:
- AIWorkflow: High-level multi-agent workflow instances (study plan, tutoring, assessment, etc.)
- AgentExecutionRecord: Granular tracking of individual agent execution steps
- WorkflowCheckpoint: LangGraph state snapshots for fault tolerance & visualization
- AIUsageEvent: Token usage, cost estimations, and provider telemetry
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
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


class AIWorkflow(Base, TimestampMixin):
    """
    Tracks a persistent LangGraph multi-agent workflow execution instance.
    Scoped strictly to the authenticated student (user_id).
    """
    __tablename__ = "ai_workflows"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)  # UUID string
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_type: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # study_plan, tutoring, assessment, syllabus_analysis, revision_planning, exam_strategy, resource_recommendation
    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False, index=True
    )  # pending, running, completed, failed, cancelled
    request_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    final_result: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="ai_workflows")
    execution_records: Mapped[List["AgentExecutionRecord"]] = relationship(
        "AgentExecutionRecord",
        back_populates="workflow",
        cascade="all, delete-orphan",
        order_by="AgentExecutionRecord.step_number",
    )
    checkpoints: Mapped[List["WorkflowCheckpoint"]] = relationship(
        "WorkflowCheckpoint",
        back_populates="workflow",
        cascade="all, delete-orphan",
        order_by="WorkflowCheckpoint.created_at",
    )

    def __repr__(self) -> str:
        return f"<AIWorkflow id={self.id} type='{self.workflow_type}' status='{self.status}'>"


class AgentExecutionRecord(Base):
    """
    Granular audit log of an individual agent step within a workflow.
    Feeds the Live AI Agent Command Center and Graph Visualization.
    """
    __tablename__ = "agent_execution_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    workflow_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("ai_workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_name: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # supervisor, syllabus, planner, tutor, quiz, progress, revision, resource, exam_strategy, plan_validator
    step_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="running", nullable=False, index=True
    )  # running, completed, failed, skipped
    input_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    output_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    action_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    workflow: Mapped["AIWorkflow"] = relationship("AIWorkflow", back_populates="execution_records")

    def __repr__(self) -> str:
        return f"<AgentExecutionRecord id={self.id} agent='{self.agent_name}' status='{self.status}'>"


class WorkflowCheckpoint(Base):
    """
    Stores an immutable state checkpoint at key graph execution boundaries.
    Enables workflow state recovery, visualization replay, and debugging.
    """
    __tablename__ = "workflow_checkpoints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    workflow_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("ai_workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_name: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    state_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False
    )

    # Relationships
    workflow: Mapped["AIWorkflow"] = relationship("AIWorkflow", back_populates="checkpoints")

    def __repr__(self) -> str:
        return f"<WorkflowCheckpoint id={self.id} step='{self.step_name}'>"


class AIUsageEvent(Base):
    """
    Tracks token counts, execution metrics, and estimated costs for AI monitoring.
    Never exposes raw prompts or model reasoning.
    """
    __tablename__ = "ai_usage_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    workflow_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("ai_workflows.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_name: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False, index=True
    )

    def __repr__(self) -> str:
        return f"<AIUsageEvent id={self.id} agent='{self.agent_name}' tokens={self.total_tokens}>"
