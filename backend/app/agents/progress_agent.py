"""
Progress Analyzer Agent for StudyOrbit AI (Phase 5).
Analyzes actual PostgreSQL academic records: completed vs pending topics,
completion ratios, strong vs weak topics, and study consistency.
Strictly reports insufficient evidence when no progress data exists.
"""

import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.academic import SubjectTopic
from app.models.assessment import TopicAssessmentEvidence
from app.models.learning_twin import TopicLearningState
from app.workflows.state import StudyOrbitState, AgentTraceItem

logger = get_logger("studyorbit.agents.progress")


class ProgressAgent:
    """
    Progress Analyzer Agent inspecting PostgreSQL completion logs
    to identify student mastery, bottlenecks, and study priorities.
    """

    def analyze_progress(self, db: Session, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
        query = db.query(SubjectTopic).filter(SubjectTopic.user_id == user_id)
        if subject_id:
            query = query.filter(SubjectTopic.subject_id == subject_id)

        all_topics = query.all()
        if not all_topics:
            return {
                "insufficient_evidence": True,
                "summary": "No academic topic records registered yet for this student.",
                "total_topics": 0,
                "completed_topics": 0,
                "pending_topics": 0,
                "completion_percentage": 0.0,
                "strong_topics": [],
                "weak_topics": [],
                "recommended_focus": [],
            }

        completed = [t for t in all_topics if t.is_completed]
        pending = [t for t in all_topics if not t.is_completed]
        pct = (len(completed) / len(all_topics)) * 100.0 if all_topics else 0.0

        # Strong topics: completed topics
        strong = [{"id": t.id, "title": t.title, "difficulty": t.difficulty} for t in completed[:5]]

        # Weak/Bottleneck topics: pending topics with hard or very_hard difficulty
        weak = [
            {"id": t.id, "title": t.title, "difficulty": t.difficulty, "marks_weightage": t.marks_weightage}
            for t in pending if t.difficulty in ("hard", "very_hard")
        ][:5]

        # If few hard pending topics, take pending topics in order
        if not weak and pending:
            weak = [
                {"id": t.id, "title": t.title, "difficulty": t.difficulty, "marks_weightage": t.marks_weightage}
                for t in pending[:5]
            ]

        recommended_focus = [w["title"] for w in weak[:3]]

        # Incorporate Phase 8 real assessment evidence if available
        ev_stmt = db.query(TopicAssessmentEvidence).filter(TopicAssessmentEvidence.user_id == user_id)
        if subject_id:
            ev_stmt = ev_stmt.filter(TopicAssessmentEvidence.subject_id == subject_id)
        evidence_rows = ev_stmt.all()
        assessment_weak = [
            {
                "topic_id": ev.topic_id,
                "title": ev.topic_label,
                "accuracy_percent": ev.accuracy_percent,
                "attempts": ev.total_questions_attempted,
                "evidence_status": ev.evidence_status,
                "weak_concepts": ev.weak_concepts_json or [],
            }
            for ev in evidence_rows
            if ev.evidence_status == "needs_additional_practice"
        ]
        for aw in assessment_weak:
            if aw["title"] not in recommended_focus:
                recommended_focus.append(aw["title"])

        # Incorporate Phase 9 Digital Learning Twin strength & learning gap states
        tls_stmt = db.query(TopicLearningState).filter(TopicLearningState.user_id == user_id)
        if subject_id:
            tls_stmt = tls_stmt.filter(TopicLearningState.subject_id == subject_id)
        twin_states = tls_stmt.all()
        title_by_tid = {t.id: t.title for t in all_topics}
        twin_strengths = []
        twin_gaps = []
        for ts in twin_states:
            t_title = title_by_tid.get(ts.topic_id, f"Topic #{ts.topic_id}")
            if ts.strength_gap_label == "Performing well":
                twin_strengths.append(
                    {
                        "topic_id": ts.topic_id,
                        "title": t_title,
                        "estimated_mastery_percent": ts.estimated_mastery_percent,
                        "confidence": ts.evidence_confidence_level,
                        "explanation": ts.strength_gap_explanation,
                    }
                )
            elif ts.strength_gap_label in ("Needs additional practice", "Revision recommended"):
                twin_gaps.append(
                    {
                        "topic_id": ts.topic_id,
                        "title": t_title,
                        "label": ts.strength_gap_label,
                        "confidence": ts.evidence_confidence_level,
                        "explanation": ts.strength_gap_explanation,
                    }
                )
                if t_title not in recommended_focus:
                    recommended_focus.append(t_title)

        return {
            "insufficient_evidence": False,
            "total_topics": len(all_topics),
            "completed_topics": len(completed),
            "pending_topics": len(pending),
            "completion_percentage": round(pct, 1),
            "strong_topics": strong,
            "weak_topics": weak,
            "assessment_weak_topics": assessment_weak,
            "twin_strengths": twin_strengths,
            "twin_gaps": twin_gaps,
            "recommended_focus": recommended_focus[:5],
            "summary": (
                f"Completed {len(completed)} of {len(all_topics)} topics ({pct:.1f}%). "
                f"Identified {len(weak)} syllabus focus areas and {len(twin_gaps) or len(assessment_weak)} evidence-verified topics needing practice."
            ),
        }

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        user_id = state.get("user_id")
        subject_id = state.get("subject_id")

        with SessionLocal() as db:
            progress_info = self.analyze_progress(db, user_id, subject_id)

        duration_ms = int((time.time() - start_time) * 1000)
        action_summary = (
            f"Analyzed academic progress: {progress_info['completed_topics']}/{progress_info['total_topics']} completed "
            f"({progress_info['completion_percentage']}%). Found {len(progress_info['weak_topics'])} priority focus areas."
        )

        trace_item: AgentTraceItem = {
            "agent_name": "progress",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": "completed",
            "action_summary": action_summary,
            "input_summary": f"User ID: {user_id}, Subject: {subject_id}",
            "output_summary": progress_info["summary"],
            "duration_ms": max(duration_ms, 5),
            "tokens_used": 0,
            "error_message": None,
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "progress_data": progress_info,
            "current_agent": "progress",
            "execution_trace": trace,
        }


progress_agent = ProgressAgent()
