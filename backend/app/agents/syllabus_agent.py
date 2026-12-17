"""
Syllabus Agent for StudyOrbit AI (Phase 5).
Retrieves confirmed academic curricula, units, chapters, topics, prerequisites,
and explicitly available examination weightages from PostgreSQL.
Strictly distinguishes verbatim academic records from AI estimates.
"""

import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.academic import SubjectUnit, SubjectTopic, TopicPrerequisite
from app.models.student_profile import StudentSubject, StudentProfile
from app.workflows.state import StudyOrbitState, AgentTraceItem

logger = get_logger("studyorbit.agents.syllabus")


class SyllabusAgent:
    """
    Syllabus Agent responsible for grounding multi-agent workflows in confirmed
    academic curriculum data from the database.
    """

    def fetch_student_syllabus(
        self, db: Session, user_id: int, target_subject_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Retrieves real syllabus hierarchy from PostgreSQL for authenticated student.
        """
        query = db.query(StudentSubject).filter(StudentSubject.user_id == user_id)
        if target_subject_id:
            query = query.filter(StudentSubject.id == target_subject_id)

        subjects = query.all()
        if not subjects and not target_subject_id:
            # Fallback query if subjects are tied to student profile
            query_all = db.query(StudentSubject).join(
                StudentProfile, StudentSubject.profile_id == StudentProfile.id
            ).filter(StudentProfile.user_id == user_id)
            subjects = query_all.all()

        structured_subjects = []
        all_topics_count = 0
        all_units_count = 0

        for sub in subjects:
            units = (
                db.query(SubjectUnit)
                .filter(SubjectUnit.subject_id == sub.id)
                .order_by(SubjectUnit.unit_number)
                .all()
            )
            unit_list = []
            for u in units:
                all_units_count += 1
                topics = (
                    db.query(SubjectTopic)
                    .filter(SubjectTopic.unit_id == u.id)
                    .order_by(SubjectTopic.order_index)
                    .all()
                )
                topic_list = []
                for t in topics:
                    all_topics_count += 1
                    # Fetch prerequisites
                    prereqs = (
                        db.query(TopicPrerequisite)
                        .filter(TopicPrerequisite.topic_id == t.id)
                        .all()
                    )
                    prereq_ids = [p.prerequisite_topic_id for p in prereqs]

                    topic_list.append({
                        "id": t.id,
                        "title": t.title,
                        "description": t.description or "",
                        "is_completed": t.is_completed,
                        "estimated_minutes": t.estimated_minutes,
                        "difficulty": t.difficulty,
                        "marks_weightage": t.marks_weightage,
                        "prerequisite_ids": prereq_ids,
                    })

                unit_list.append({
                    "id": u.id,
                    "unit_number": u.unit_number,
                    "title": u.title,
                    "estimated_hours": u.estimated_hours,
                    "topics": topic_list,
                })

            structured_subjects.append({
                "id": sub.id,
                "name": sub.name,
                "code": sub.code or "SUB101",
                "priority": getattr(sub, "priority", "medium"),
                "difficulty": getattr(sub, "difficulty", "medium"),
                "units": unit_list,
            })

        return {
            "has_curriculum": len(structured_subjects) > 0,
            "subjects": structured_subjects,
            "total_subjects": len(structured_subjects),
            "total_units": all_units_count,
            "total_topics": all_topics_count,
            "is_ai_estimate": False,  # Grounded in confirmed DB records
        }

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        user_id = state.get("user_id")
        target_subject_id = state.get("subject_id")

        with SessionLocal() as db:
            syllabus_info = self.fetch_student_syllabus(db, user_id, target_subject_id)

        duration_ms = int((time.time() - start_time) * 1000)
        action_summary = (
            f"Retrieved confirmed curriculum: {syllabus_info['total_subjects']} subjects, "
            f"{syllabus_info['total_units']} units, {syllabus_info['total_topics']} topics."
        )

        trace_item: AgentTraceItem = {
            "agent_name": "syllabus",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": "completed",
            "action_summary": action_summary,
            "input_summary": f"User ID: {user_id}, Subject Filter: {target_subject_id}",
            "output_summary": f"{syllabus_info['total_topics']} topics available for planning and tutoring.",
            "duration_ms": max(duration_ms, 5),
            "tokens_used": 0,
            "error_message": None,
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "syllabus_data": syllabus_info,
            "current_agent": "syllabus",
            "execution_trace": trace,
        }


syllabus_agent = SyllabusAgent()
