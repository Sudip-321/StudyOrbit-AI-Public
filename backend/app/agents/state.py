"""
LangGraph State Schemas for StudyOrbit AI Multi-Agent Architecture.
Prepares the state contracts for upcoming agent phases.
"""

from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage


def add_messages(left: List[BaseMessage], right: List[BaseMessage]) -> List[BaseMessage]:
    """Helper for combining message streams in LangGraph state."""
    return left + right


class StudyPlannerAgentState(TypedDict, total=False):
    """
    Shared orchestration state across MAAS agents:
    - Syllabus Parser Agent
    - Schedule Optimizer Agent
    - Workload Balancer Agent
    - Exam Predictor Agent
    """
    messages: Annotated[List[BaseMessage], add_messages]
    user_id: int
    study_plan_id: Optional[int]
    academic_level: str
    target_exam_date: Optional[str]
    raw_syllabus_text: Optional[str]
    parsed_topics: List[Dict[str, Any]]
    available_hours_per_week: float
    study_schedule: List[Dict[str, Any]]
    agent_logs: List[str]
    current_agent: str
    is_completed: bool
    error: Optional[str]
