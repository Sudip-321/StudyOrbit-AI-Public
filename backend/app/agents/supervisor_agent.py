"""
Supervisor Agent for StudyOrbit AI (Phase 5).
Central orchestrator that identifies student intent, validates routing against supported workflows,
coordinates specialized agents, and compiles structured results.
"""

import re
from typing import Any, Dict, List, Optional
from app.core.logging import get_logger
from app.workflows.state import StudyOrbitState, AgentTraceItem

logger = get_logger("studyorbit.agents.supervisor")

SUPPORTED_WORKFLOWS = [
    "study_plan",
    "tutoring",
    "assessment",
    "syllabus_analysis",
    "revision_planning",
    "exam_strategy",
    "resource_recommendation",
    "learning_twin",
    "knowledge_graph",
    "exam_survival",
]

INTENT_KEYWORDS = {
    "study_plan": ["plan", "schedule", "routine", "timetable", "allocat", "study hours", "daily plan"],
    "tutoring": ["explain", "what is", "how does", "teach", "why", "concept", "doubt", "viva", "tutor"],
    "assessment": ["quiz", "test", "mcq", "assessment", "question", "exam practice", "practice questions"],
    "syllabus_analysis": ["syllabus", "curriculum", "topics", "units", "modules", "extract syllabus"],
    "revision_planning": ["revise", "revision", "spaced repetition", "recall", "brush up", "review"],
    "exam_strategy": ["exam strategy", "days left", "score", "weightage", "high priority", "exam prep"],
    "resource_recommendation": ["notes", "document", "chunk", "slides", "material", "reference", "pdf"],
    "learning_twin": ["learning twin", "twin", "mastery", "retention", "readiness", "analytics"],
    "knowledge_graph": ["knowledge graph", "concept map", "prerequisite", "learning path", "relationships"],
    "exam_survival": ["survival", "48 hour", "24 hour", "emergency exam", "last minute", "revision kit"],
}


class SupervisorAgent:
    """
    Central Supervisor Agent managing intent classification, routing decisions,
    and workflow lifecycle.
    """

    def classify_intent(self, request_text: str, explicit_workflow: Optional[str] = None) -> str:
        """
        Determines the academic intent from the request text or explicit parameter.
        Validates the choice against the explicit list of supported workflows.
        """
        if explicit_workflow and explicit_workflow in SUPPORTED_WORKFLOWS:
            return explicit_workflow

        lower_text = request_text.lower()
        scores: Dict[str, int] = {wf: 0 for wf in SUPPORTED_WORKFLOWS}

        for wf, keywords in INTENT_KEYWORDS.items():
            for kw in keywords:
                if kw in lower_text:
                    scores[wf] += 1

        best_match = max(scores, key=scores.get)
        if scores[best_match] > 0:
            return best_match

        # Default fallback intent is academic tutoring or study plan
        return "tutoring" if any(w in lower_text for w in ["?", "what", "how", "explain"]) else "study_plan"

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        """
        Supervisor execution step in the LangGraph workflow.
        """
        import time
        start_time = time.time()
        req_text = state.get("request_text", "")
        explicit_type = state.get("workflow_type", "")

        intent = self.classify_intent(req_text, explicit_type)
        logger.info(f"Supervisor Agent: Classified intent='{intent}' for workflow {state.get('workflow_id')}")

        action_summary = f"Identified student intent as '{intent}' and configured multi-agent routing."
        duration_ms = int((time.time() - start_time) * 1000)

        trace_item: AgentTraceItem = {
            "agent_name": "supervisor",
            "step": 1,
            "status": "completed",
            "action_summary": action_summary,
            "input_summary": f"Request: {req_text[:100]}...",
            "output_summary": f"Routing to workflow: {intent}",
            "duration_ms": max(duration_ms, 5),
            "tokens_used": 0,
            "error_message": None,
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "workflow_type": intent,
            "current_agent": "supervisor",
            "execution_trace": trace,
        }


supervisor_agent = SupervisorAgent()
