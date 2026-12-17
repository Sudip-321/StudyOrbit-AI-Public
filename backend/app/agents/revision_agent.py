"""
Revision Agent for StudyOrbit AI (Phase 5).
Generates spaced repetition schedules, active recall prompts,
and prioritized review checkpoints based on student progress history.
"""

import time
from typing import Any, Dict, List
from app.core.logging import get_logger
from app.workflows.state import StudyOrbitState, AgentTraceItem

logger = get_logger("studyorbit.agents.revision")

SPACED_REPETITION_INTERVALS = [
    {"interval_name": "Day 1", "days_offset": 1, "description": "Immediate active recall & foundational verification"},
    {"interval_name": "Day 3", "days_offset": 3, "description": "Interleaved practice & problem solving"},
    {"interval_name": "Day 7", "days_offset": 7, "description": "Weakness diagnosis & formula derivation"},
    {"interval_name": "Day 14", "days_offset": 14, "description": "Conceptual synthesis & cross-topic application"},
    {"interval_name": "Day 30", "days_offset": 30, "description": "High-stakes retention checkpoint & timed mock exam"},
]


class RevisionAgent:
    """
    Spaced repetition scheduling and cognitive active-recall engine.
    """

    def generate_revision_plan(
        self,
        progress: Dict[str, Any],
        syllabus: Dict[str, Any],
    ) -> Dict[str, Any]:
        weak_topics = progress.get("weak_topics", [])
        strong_topics = progress.get("strong_topics", [])

        # Priority topics for revision: weak topics first, followed by strong topics needing maintenance
        revision_queue = []
        for w in weak_topics:
            revision_queue.append({
                "title": w.get("title", "Core Topic"),
                "priority": "HIGH (Remedial Focus)",
                "recommended_minutes": 45,
                "recall_exercise": f"Feynman Technique: Explain {w.get('title')} in simple terms without notes, then derive key equations/steps.",
            })

        for s in strong_topics[:3]:
            revision_queue.append({
                "title": s.get("title", "Mastered Topic"),
                "priority": "NORMAL (Retention Check)",
                "recommended_minutes": 25,
                "recall_exercise": f"Quick 10-minute active recall drill and 3 rapid practice problems on {s.get('title')}.",
            })

        if not revision_queue:
            revision_queue = [
                {
                    "title": "Fundamental Concepts & Definitions",
                    "priority": "NORMAL",
                    "recommended_minutes": 30,
                    "recall_exercise": "Flashcard active recall: Define all core terminology and write down the foundational theorems.",
                }
            ]

        # Build schedule matrix across spaced repetition intervals
        schedule_matrix = []
        for interval in SPACED_REPETITION_INTERVALS:
            assigned_topics = [t["title"] for t in revision_queue[:2]]
            schedule_matrix.append({
                "checkpoint": interval["interval_name"],
                "days_offset": interval["days_offset"],
                "focus": interval["description"],
                "topics_to_review": assigned_topics,
            })

        return {
            "title": "Scientific Spaced Repetition & Active Recall Strategy",
            "total_review_items": len(revision_queue),
            "priority_revision_topics": revision_queue,
            "spaced_repetition_schedule": schedule_matrix,
            "recommended_strategy": (
                "Apply Active Recall before looking at notes. "
                "Use the Feynman Technique for High-Priority topics and timed quizzes for retention checkpoints."
            ),
        }

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        progress = state.get("progress_data", {})
        syllabus = state.get("syllabus_data", {})

        revision_info = self.generate_revision_plan(progress=progress, syllabus=syllabus)
        duration_ms = int((time.time() - start_time) * 1000)

        action_summary = (
            f"Generated spaced repetition schedule for {revision_info['total_review_items']} topics "
            f"across 5 intervals (Day 1 through Day 30) with active recall prompts."
        )

        trace_item: AgentTraceItem = {
            "agent_name": "revision",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": "completed",
            "action_summary": action_summary,
            "input_summary": f"Progress: {len(progress.get('weak_topics', []))} weak, {len(progress.get('strong_topics', []))} strong topics.",
            "output_summary": f"{revision_info['total_review_items']} topics scheduled across {len(SPACED_REPETITION_INTERVALS)} retention intervals.",
            "duration_ms": max(duration_ms, 5),
            "tokens_used": 0,
            "error_message": None,
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "revision_data": revision_info,
            "current_agent": "revision",
            "execution_trace": trace,
        }


revision_agent = RevisionAgent()
