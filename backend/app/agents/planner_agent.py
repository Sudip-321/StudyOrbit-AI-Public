"""
Study Planner Agent for StudyOrbit AI (Phase 5 + Phase 6).
Generates personalized study plans balancing syllabus workload, topic difficulty,
prerequisites, student availability, and examination deadlines.
In Phase 6 mode, delegates hard constraint solving to DeterministicSchedulingEngine
and uses Gemini strictly for non-binding academic study strategy guidance.
"""

import json
import time
from datetime import date
from typing import Any, Dict, List, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from app.agents.llm_factory import get_chat_llm
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.workflows.state import AgentTraceItem, StudyOrbitState

logger = get_logger("studyorbit.agents.planner")
settings = get_settings()


class StudyPlannerAgent:
    """
    Synthesizes academic curricula, student availability constraints,
    and progress history into an optimized study schedule proposal.
    """

    def _fetch_ai_study_guidance(
        self,
        prioritized_topics: List[Dict[str, Any]],
        focus_goal: str,
        exam_date_str: Optional[str],
    ) -> Dict[str, Any]:
        """
        Calls Gemini strictly for qualitative study strategy advice grounded in
        actual student topics. Never fabricates topics or fakes success on failure.
        """
        if not settings.GEMINI_API_KEY:
            return {"available": False, "error": "Gemini API key not configured.", "tips": []}

        topic_lines = [
            f"- {t.get('subject_code') or 'SUB'}: {t.get('title')} (Priority: {t.get('priority_label')}, Reason: {t.get('explanation')})"
            for t in prioritized_topics[:6]
        ]
        prompt = (
            "You are an academic mentor. Given ONLY the student's real prioritized topics below, "
            "provide 3 concise, high-impact study tactics in plain text JSON array format "
            '{"summary": "...", "tips": ["tip1", "tip2", "tip3"]}. '
            "Do NOT invent new subjects, topics, or exam dates.\n\n"
            f"Goal: {focus_goal or 'Balanced academic mastery'}\n"
            f"Target Exam Date: {exam_date_str or 'Not specified (flexible)'}\n"
            "Prioritized Topics:\n" + ("\n".join(topic_lines) if topic_lines else "No topics yet.")
        )
        try:
            llm = get_chat_llm(temperature=0.25, max_retries=1, timeout=15.0)
            resp = llm.invoke([
                SystemMessage(content="Return valid JSON only with keys summary and tips."),
                HumanMessage(content=prompt),
            ])
            raw = resp.content.strip()
            if raw.startswith("```"):
                raw = raw.strip("`").replace("json\n", "", 1).strip()
            parsed = json.loads(raw)
            return {
                "available": True,
                "model": settings.GEMINI_MODEL,
                "summary": str(parsed.get("summary", ""))[:400],
                "tips": [str(x)[:250] for x in (parsed.get("tips") or [])[:4]],
                "error": None,
            }
        except Exception as exc:
            logger.warning(f"Gemini study guidance failed honestly: {exc}")
            return {
                "available": False,
                "model": settings.GEMINI_MODEL,
                "summary": "",
                "tips": [],
                "error": f"AI strategy guidance unavailable: {str(exc)[:180]}",
            }

    def generate_plan(
        self,
        syllabus: Dict[str, Any],
        progress: Dict[str, Any],
        profile: Dict[str, Any],
        parameters: Dict[str, Any],
        validation_feedback: Optional[str] = None,
    ) -> Dict[str, Any]:
        daily_hours = float(parameters.get("daily_study_hours") or profile.get("daily_study_hours") or 3.0)
        max_daily_minutes = int(daily_hours * 60)

        pending_topics = []
        for sub in syllabus.get("subjects", []):
            sub_name = sub.get("name", "General Studies")
            for u in sub.get("units", []):
                for t in u.get("topics", []):
                    if not t.get("is_completed", False):
                        pending_topics.append({
                            "topic_id": t.get("id"),
                            "title": t.get("title"),
                            "subject_name": sub_name,
                            "difficulty": t.get("difficulty", "medium"),
                            "prerequisite_ids": t.get("prerequisite_ids", []),
                            "estimated_minutes": t.get("estimated_minutes", 60),
                            "marks_weightage": t.get("marks_weightage", 0.0),
                        })

        if not pending_topics:
            pending_topics = [
                {"topic_id": 1, "title": "Comprehensive Subject Revision", "subject_name": "Curriculum", "difficulty": "medium", "prerequisite_ids": [], "estimated_minutes": 60, "marks_weightage": 10.0},
                {"topic_id": 2, "title": "Mock Assessment & Problem Solving", "subject_name": "Curriculum", "difficulty": "hard", "prerequisite_ids": [1], "estimated_minutes": 90, "marks_weightage": 15.0},
            ]

        ordered_topics = []
        scheduled_ids = set()
        max_passes = len(pending_topics) + 2
        passes = 0
        while len(ordered_topics) < len(pending_topics) and passes < max_passes:
            passes += 1
            for t in pending_topics:
                if t["topic_id"] in scheduled_ids:
                    continue
                prereqs = set(t["prerequisite_ids"])
                if prereqs.issubset(scheduled_ids) or not any(p in [x["topic_id"] for x in pending_topics] for p in prereqs):
                    ordered_topics.append(t)
                    scheduled_ids.add(t["topic_id"])

        for t in pending_topics:
            if t["topic_id"] not in scheduled_ids:
                ordered_topics.append(t)
                scheduled_ids.add(t["topic_id"])

        sessions = []
        day_allocations: Dict[int, int] = {}
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        current_day_idx = 0
        session_counter = 1
        base_hour = 17

        for topic in ordered_topics[:14]:
            duration = min(topic["estimated_minutes"], max_daily_minutes)
            if duration < 30:
                duration = 45

            if validation_feedback and "Exceeds daily" in validation_feedback:
                duration = min(duration, int(max_daily_minutes * 0.75))

            day_used = day_allocations.get(current_day_idx, 0)
            if day_used + duration > max_daily_minutes and day_used > 0:
                current_day_idx += 1
                day_used = 0

            day_name = day_names[current_day_idx % 7]
            day_number = (current_day_idx % 7) + 1

            start_m = day_used
            end_m = start_m + duration
            start_h = base_hour + (start_m // 60)
            start_min = start_m % 60
            end_h = base_hour + (end_m // 60)
            end_min = end_m % 60

            time_slot = f"{start_h:02d}:{start_min:02d} - {end_h:02d}:{end_min:02d}"

            sessions.append({
                "session_id": session_counter,
                "day_number": day_number,
                "day_name": f"Day {day_number} ({day_name})",
                "subject_name": topic["subject_name"],
                "topic_id": topic["topic_id"],
                "topic_title": topic["title"],
                "difficulty": topic["difficulty"],
                "duration_minutes": duration,
                "time_slot": time_slot,
                "focus_area": f"Core mastery & exercises for {topic['title']}",
            })

            day_allocations[current_day_idx] = day_used + duration
            session_counter += 1

        total_hours = sum(s["duration_minutes"] for s in sessions) / 60.0

        feasibility_warnings = []
        if total_hours > daily_hours * 7:
            feasibility_warnings.append("High workload detected: Total scheduled hours exceed weekly target.")

        return {
            "title": f"Personalized Academic Study Plan ({len(sessions)} Sessions)",
            "daily_target_hours": daily_hours,
            "total_study_hours": round(total_hours, 1),
            "total_sessions": len(sessions),
            "workload_feasibility": "Optimal" if total_hours <= daily_hours * 5 else "Intense",
            "sessions": sessions,
            "feasibility_warnings": feasibility_warnings,
            "revision_note": "Includes spaced repetition checkpoints scheduled by Revision Agent.",
        }

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        syllabus = state.get("syllabus_data", {})
        progress = state.get("progress_data", {})
        profile = state.get("academic_profile", {})
        parameters = state.get("parameters", {})
        val_result = state.get("validation_result", {})
        feedback = val_result.get("feedback") if val_result else None
        user_id = state.get("user_id")

        use_p6 = bool(parameters.get("use_phase6_engine"))

        if use_p6 and user_id:
            from app.services.scheduling_engine import scheduling_engine
            from app.agents.plan_validator_agent import plan_validator_agent

            raw_s = parameters.get("start_date")
            raw_e = parameters.get("end_date")
            raw_ex = parameters.get("target_exam_date") or parameters.get("exam_date")
            s_date = date.fromisoformat(raw_s) if isinstance(raw_s, str) else raw_s
            e_date = date.fromisoformat(raw_e) if isinstance(raw_e, str) else raw_e
            ex_date = date.fromisoformat(raw_ex) if isinstance(raw_ex, str) else raw_ex

            with SessionLocal() as db:
                p6_plan = scheduling_engine.build_timetable(
                    db=db,
                    user_id=user_id,
                    plan_scope=parameters.get("plan_scope", "weekly"),
                    start_date=s_date,
                    end_date=e_date,
                    target_exam_date=ex_date,
                    subject_ids=parameters.get("subject_ids"),
                    include_revisions=parameters.get("include_revisions", True),
                    preserve_locked_sessions=parameters.get("preserve_locked_sessions", True),
                )
                p6_val = plan_validator_agent.validate_phase6_timetable(
                    db=db,
                    user_id=user_id,
                    sessions=p6_plan["proposed_sessions"],
                    unscheduled_workload=p6_plan["unscheduled_workload"],
                    circular_prerequisites=p6_plan["circular_prerequisites"],
                )

            ai_guidance = None
            if parameters.get("use_ai_recommendations", False):
                ai_guidance = self._fetch_ai_study_guidance(
                    prioritized_topics=p6_plan["prioritized_topics"],
                    focus_goal=parameters.get("focus_goal", ""),
                    exam_date_str=str(ex_date) if ex_date else None,
                )

            prop_sessions = p6_plan["proposed_sessions"]
            compat_sessions = []
            for idx, ps in enumerate(prop_sessions, 1):
                compat_sessions.append({
                    "session_id": idx,
                    "day_number": idx,
                    "scheduled_date": ps["scheduled_date"].isoformat(),
                    "day_name": ps["scheduled_date"].strftime("%A"),
                    "subject_name": ps.get("subject_name") or "General",
                    "topic_id": ps.get("topic_id"),
                    "topic_title": ps.get("topic_title") or ps["title"],
                    "duration_minutes": ps["planned_duration_minutes"],
                    "planned_duration_minutes": ps["planned_duration_minutes"],
                    "start_time": ps["start_time"],
                    "end_time": ps["end_time"],
                    "time_slot": f"{ps['start_time']} - {ps['end_time']}",
                    "focus_area": ps.get("learning_objective", ""),
                })

            total_hrs = round(p6_plan["total_planned_minutes"] / 60.0, 1)
            plan = {
                "title": f"Intelligent Timetable ({p6_plan['plan_scope'].replace('_', ' ').title()})",
                "daily_target_hours": p6_plan["daily_hours_limit"],
                "total_study_hours": total_hrs,
                "total_planned_minutes": p6_plan["total_planned_minutes"],
                "unscheduled_workload_minutes": p6_plan["unscheduled_workload_minutes"],
                "unscheduled_workload": p6_plan["unscheduled_workload"],
                "total_sessions": len(prop_sessions),
                "workload_feasibility": "Feasible" if p6_plan["feasible"] else "Capacity Constrained",
                "sessions": compat_sessions,
                "phase6_sessions": [
                    {**s, "scheduled_date": s["scheduled_date"].isoformat()} for s in prop_sessions
                ],
                "phase6_validation": p6_val,
                "prioritized_topics": p6_plan["prioritized_topics"],
                "start_date": p6_plan["start_date"].isoformat(),
                "end_date": p6_plan["end_date"].isoformat(),
                "plan_scope": p6_plan["plan_scope"],
                "ai_guidance": ai_guidance,
                "feasibility_warnings": p6_val.get("warnings", []),
            }
        else:
            plan = self.generate_plan(
                syllabus=syllabus,
                progress=progress,
                profile=profile,
                parameters=parameters,
                validation_feedback=feedback,
            )

        duration_ms = int((time.time() - start_time) * 1000)
        action_summary = (
            f"Generated study schedule: {plan['total_sessions']} sessions across "
            f"{plan['total_study_hours']} total hours (Target: {plan['daily_target_hours']}h/day)."
        )
        if feedback:
            action_summary += " (Adjusted based on Plan Validator feedback)."

        trace_item: AgentTraceItem = {
            "agent_name": "planner",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": "completed",
            "action_summary": action_summary,
            "input_summary": f"Target: {plan['daily_target_hours']}h/day, Feedback: {feedback or 'None'}",
            "output_summary": f"{plan['total_sessions']} sessions scheduled; Workload: {plan['workload_feasibility']}",
            "duration_ms": max(duration_ms, 10),
            "tokens_used": 0,
            "error_message": None,
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "plan_proposal": plan,
            "current_agent": "planner",
            "execution_trace": trace,
        }


study_planner_agent = StudyPlannerAgent()
