"""
Pydantic Schemas for Multi-Agent Workflows, Agent Status Cards,
Graph Visualizations, and Admin Monitoring (Phase 5).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ==============================================================================
# Workflow Request & Response Schemas
# ==============================================================================

class WorkflowStartRequest(BaseModel):
    workflow_type: str = Field(
        ...,
        description="One of: study_plan, tutoring, assessment, syllabus_analysis, revision_planning, exam_strategy, resource_recommendation",
        example="study_plan",
    )
    request_text: str = Field(
        ...,
        min_length=2,
        max_length=2000,
        description="Student request or query text",
        example="Generate a personalized study plan for Operating Systems considering my upcoming exams.",
    )
    subject_id: Optional[int] = Field(None, description="Optional target subject ID")
    topic_id: Optional[int] = Field(None, description="Optional target topic ID")
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional configuration (e.g. language, mode, difficulty, exam_date, available_hours)",
    )


class AgentExecutionStepRead(BaseModel):
    step_number: int
    agent_name: str
    status: str
    action_summary: Optional[str] = ""
    duration_ms: int = 0
    tokens_used: int = 0
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class WorkflowStatusResponse(BaseModel):
    workflow_id: str
    user_id: int
    workflow_type: str
    status: str  # pending, running, completed, failed, cancelled
    summary: Optional[str] = ""
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    error_category: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    total_duration_ms: Optional[int] = None
    execution_steps: List[AgentExecutionStepRead] = []
    final_result: Optional[Dict[str, Any]] = None


# ==============================================================================
# Live AI Agent Command Center Schemas
# ==============================================================================

class AgentCardStatus(BaseModel):
    agent_id: str  # supervisor, syllabus, planner, tutor, quiz, progress, revision, resource, exam_strategy, plan_validator
    name: str
    role_title: str
    responsibility: str
    icon_name: str
    status: str  # idle, queued, running
    last_execution_status: str = "never_run"  # never_run, completed, failed, cancelled, running
    current_workflow_id: Optional[str] = None
    last_active_at: Optional[datetime] = None
    last_duration_ms: int = 0
    action_summary: str = "Ready for instructions."
    total_executions: int = 0


# ==============================================================================
# Interactive Graph Visualization Schemas
# ==============================================================================

class GraphNodePosition(BaseModel):
    x: float
    y: float


class InteractiveGraphNode(BaseModel):
    id: str
    label: str
    agent_name: str
    status: str  # idle, queued, running, completed, failed, skipped
    icon: str
    action_summary: Optional[str] = ""
    duration_ms: int = 0
    position: GraphNodePosition


class InteractiveGraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: Optional[str] = ""
    animated: bool = False
    is_active: bool = False
    is_conditional: bool = False


class InteractiveGraphResponse(BaseModel):
    workflow_id: str
    workflow_type: str
    status: str
    nodes: List[InteractiveGraphNode]
    edges: List[InteractiveGraphEdge]
    current_agent: Optional[str] = None
    execution_trace: List[Dict[str, Any]] = []


# ==============================================================================
# Administrator AI Monitoring Schemas
# ==============================================================================

class AdminAgentExecutionStat(BaseModel):
    agent_name: str
    total_executions: int
    successful_executions: int
    failed_executions: int
    avg_duration_ms: float
    total_tokens: int


class AdminAIMonitoringTelemetry(BaseModel):
    total_workflows: int
    successful_workflows: int
    failed_workflows: int
    running_workflows: int
    cancelled_workflows: int
    total_tokens_consumed: int
    estimated_total_cost_usd: float
    ai_provider: str
    ai_model: str
    provider_connectivity: str  # healthy, degraded, offline
    agent_telemetry: List[AdminAgentExecutionStat]
    recent_error_categories: Dict[str, int] = {}
