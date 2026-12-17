"""
Exam Strategy Agent for StudyOrbit AI (Phase 5).
Analyzes remaining days to examinations, syllabus depth, marks weightage,
and student strengths/weaknesses to formulate high-yield revision tactics.
Strictly disclaims false question predictions or guaranteed examination scores.
"""

import time
from datetime import datetime, date
from typing import Any, Dict, List, Optional
from app.core.logging import get_logger
from app.workflows.state import StudyOrbitState, AgentTraceItem

logger = get_logger("studyorbit.agents.exam_strategy")


class ExamStrategyAgent:
    """
    Formulates high-yield exam preparation strategies, time allocations,
    and feasibility advisories based on syllabus weightage and remaining days.
    """

    def generate_strategy(
        self,
        syllabus: Dict[str, Any],
        progress: Dict[str, Any],
        exam_date_str: Optional[str] = None,
        daily_hours: float = 3.0,
    ) -> Dict[str, Any]:
        # Compute days remaining
        days_remaining = 30  # Default reasonable window
        if exam_date_str:
            try:
                target_date = datetime.strptime(exam_date_str, "%Y-%m-%d").date()
                delta = (target_date - date.today()).days
                if delta > 0:
                    days_remaining = delta
            except Exception:
                pass

        total_available_hours = round(days_remaining * daily_hours, 1)

        # Collect topics sorted by marks weightage and difficulty
        high_yield_topics = []
        for sub in syllabus.get("subjects", []):
            sub_name = sub.get("name", "Subject")
            for u in sub.get("units", []):
                for t in u.get("topics", []):
                    weight = t.get("marks_weightage", 0.0)
                    diff = t.get("difficulty", "medium")
                    high_yield_topics.append({
                        "subject": sub_name,
                        "title": t.get("title"),
                        "marks_weightage": weight,
                        "difficulty": diff,
                        "is_completed": t.get("is_completed", False),
                    })

        # Sort by weightage descending, then incomplete first
        high_yield_topics.sort(key=lambda x: (x["marks_weightage"], not x["is_completed"]), reverse=True)

        top_priority = high_yield_topics[:7]
        total_estimated_study = sum(2.0 if t["difficulty"] in ("hard", "very_hard") else 1.0 for t in high_yield_topics)

        feasibility_warnings = []
        feasibility_status = "Feasible"
        if total_estimated_study > total_available_hours:
            feasibility_status = "Intense / High Workload"
            feasibility_warnings.append(
                f"Workload Warning: Complete syllabus requires ~{total_estimated_study:.0f} study hours, "
                f"but only {total_available_hours} hours remain before the target exam date. Focus on High-Yield topics."
            )

        strategy_phases = [
            {"phase": "Phase 1: High-Yield Topic Mastery (Days 1 to " + str(max(1, days_remaining // 3)) + ")", "action": "Master high-weightage topics and core theorems first."},
            {"phase": "Phase 2: Active Problem Solving & Question Papers (Days " + str(days_remaining // 3 + 1) + " to " + str(2 * days_remaining // 3) + ")", "action": "Solve past university question papers and mock tests under timed conditions."},
            {"phase": "Phase 3: Final Spaced Recall & Formula Drill (Days " + str(2 * days_remaining // 3 + 1) + " to " + str(days_remaining) + ")", "action": "Rapid flashcard review, formula derivation, and high-frequency question synthesis."},
        ]

        return {
            "title": f"Targeted Examination Preparation Strategy ({days_remaining} Days Remaining)",
            "days_remaining": days_remaining,
            "daily_study_hours": daily_hours,
            "total_available_hours": total_available_hours,
            "estimated_syllabus_hours": round(total_estimated_study, 1),
            "feasibility_status": feasibility_status,
            "feasibility_warnings": feasibility_warnings,
            "high_yield_topics": top_priority,
            "preparation_phases": strategy_phases,
            "disclaimer": "Academic strategy based on curriculum weightage. StudyOrbit AI does not guarantee marks or claim to predict exam questions.",
        }

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        syllabus = state.get("syllabus_data", {})
        progress = state.get("progress_data", {})
        params = state.get("parameters", {})
        exam_date = params.get("exam_date")
        daily_hours = float(params.get("daily_study_hours") or state.get("academic_profile", {}).get("daily_study_hours") or 3.0)

        strategy = self.generate_strategy(
            syllabus=syllabus,
            progress=progress,
            exam_date_str=exam_date,
            daily_hours=daily_hours,
        )

        duration_ms = int((time.time() - start_time) * 1000)
        action_summary = (
            f"Formulated exam strategy for {strategy['days_remaining']} days remaining "
            f"({strategy['total_available_hours']} available hours). Identified {len(strategy['high_yield_topics'])} high-yield topics."
        )

        trace_item: AgentTraceItem = {
            "agent_name": "exam_strategy",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": "completed",
            "action_summary": action_summary,
            "input_summary": f"Days remaining: {strategy['days_remaining']}, Target: {daily_hours}h/day",
            "output_summary": f"Workload: {strategy['feasibility_status']}; {len(strategy['preparation_phases'])} phases generated.",
            "duration_ms": max(duration_ms, 5),
            "tokens_used": 0,
            "error_message": None,
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        res: Dict[str, Any] = {
            "exam_strategy_data": strategy,
            "current_agent": "exam_strategy",
            "execution_trace": trace,
        }
        if state.get("workflow_type") == "exam_strategy":
            res["final_result"] = strategy
        return res


exam_strategy_agent = ExamStrategyAgent()
