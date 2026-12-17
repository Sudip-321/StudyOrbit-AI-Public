"""
Shared Typed State for StudyOrbit AI LangGraph Multi-Agent Workflows (Phase 5).

Provides strongly-typed workflow state passed between all specialized agent nodes.
Guarantees strict student data isolation (user_id determined from authentication).
"""

from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class AgentTraceItem(TypedDict, total=False):
    agent_name: str
    step: int
    status: str  # running, completed, failed, skipped
    action_summary: str
    input_summary: str
    output_summary: str
    duration_ms: int
    tokens_used: int
    error_message: Optional[str]


class ValidationResult(TypedDict, total=False):
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    retry_count: int
    max_retries: int
    feedback: Optional[str]


class StudyOrbitState(TypedDict, total=False):
    """
    Typed shared state for the StudyOrbit AI Multi-Agent Engine.
    All agents read from and write to this shared dictionary.
    """
    # Core Workflow Metadata
    workflow_id: str
    user_id: int
    workflow_type: str  # study_plan, tutoring, assessment, syllabus_analysis, revision_planning, exam_strategy, resource_recommendation
    request_text: str
    subject_id: Optional[int]
    topic_id: Optional[int]
    parameters: Dict[str, Any]

    # Academic & Student Context
    academic_profile: Dict[str, Any]
    syllabus_data: Dict[str, Any]
    progress_data: Dict[str, Any]
    document_chunks: List[Dict[str, Any]]

    # Specialized Agent Output Payloads
    plan_proposal: Dict[str, Any]
    validation_result: ValidationResult
    tutor_response: Dict[str, Any]
    assessment_data: Dict[str, Any]
    revision_data: Dict[str, Any]
    exam_strategy_data: Dict[str, Any]
    learning_twin_data: Dict[str, Any]
    knowledge_graph_data: Dict[str, Any]

    # Orchestration & Audit Traces
    current_agent: str
    next_agent: str
    execution_trace: List[AgentTraceItem]
    total_tokens: int
    estimated_cost_usd: float
    error: Optional[str]
    is_terminated: bool
    final_result: Dict[str, Any]
