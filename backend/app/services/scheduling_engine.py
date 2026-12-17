"""
Deterministic Study Scheduling Engine for StudyOrbit AI Phase 6.

Constructs feasible, overlap-free, prerequisite-respecting study timetables
from verified PostgreSQL academic records, availability windows, holidays,
locked sessions, and examination deadlines.

Hard constraints are ALWAYS enforced deterministically:
1. Never schedule into blocked commitments, rest days, or holidays/unavailable exceptions.
2. Never overlap existing locked sessions or already generated sessions.
3. Never exceed daily study-hour limits or continuous study thresholds without breaks.
4. Respect prerequisite topological order (with cycle detection via Kahn's algorithm).
5. Skip completed topics; avoid duplicating topics unnecessarily.
6. Never fabricate impossible slots; honestly report unscheduled workload.
"""

import uuid
from collections import defaultdict, deque
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.logging import get_logger
from app.models.academic import SubjectTopic, SubjectUnit, TopicPrerequisite
from app.models.exam_survival import ExtractedPastQuestion, PastPaperAnalysisRecord
from app.models.scheduling import Examination, RevisionSchedule, StudySession
from app.models.student_profile import StudentSubject
from app.schemas.scheduling import minutes_to_hhmm, parse_hhmm_to_minutes
from app.services.availability_service import availability_service
from app.services.prioritization_service import prioritization_service

logger = get_logger("studyorbit.services.scheduling_engine")


def topological_order_with_cycle_detection(
    topics: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[List[int]]]:
    """
    Orders topics respecting prerequisite dependencies using Kahn's algorithm,
    breaking ties by priority_score descending, then unit/order index.
    Returns (ordered_topics, detected_cycles).
    """
    topic_map = {t["id"]: t for t in topics if t.get("id") is not None}
    in_degree: Dict[int, int] = {tid: 0 for tid in topic_map}
    adj: Dict[int, List[int]] = defaultdict(list)

    for tid, t in topic_map.items():
        for prereq_id in t.get("prerequisite_ids", []):
            if prereq_id in topic_map and prereq_id != tid:
                adj[prereq_id].append(tid)
                in_degree[tid] += 1

    # Priority queue replacement: pick ready node with highest priority_score
    ready = [tid for tid, deg in in_degree.items() if deg == 0]
    ordered: List[Dict[str, Any]] = []
    visited: Set[int] = set()

    while ready:
        ready.sort(
            key=lambda x: (
                -float(topic_map[x].get("priority_score", 0.0)),
                topic_map[x].get("unit_number", 1),
                topic_map[x].get("order_index", 0),
                x,
            )
        )
        curr = ready.pop(0)
        visited.add(curr)
        ordered.append(topic_map[curr])
        for nxt in adj[curr]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                ready.append(nxt)

    # Check for circular prerequisites
    cycles: List[List[int]] = []
    remaining_ids = [tid for tid in topic_map if tid not in visited]
    if remaining_ids:
        cycles.append(remaining_ids)
        # Deterministically append remaining topics sorted by priority & order
        remaining_ids.sort(
            key=lambda x: (
                -float(topic_map[x].get("priority_score", 0.0)),
                topic_map[x].get("order_index", 0),
            )
        )
        for tid in remaining_ids:
            ordered.append(topic_map[tid])

    # Include any synthetic/unpersisted topics without ID if any exist
    for t in topics:
        if t.get("id") is None:
            ordered.append(t)

    return ordered, cycles


class DeterministicSchedulingEngine:
    """
    Core Phase 6 constraint solver generating conflict-free study session proposals.
    """

    def resolve_date_range(
        self,
        scope: str,
        today: date,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        target_exam_date: Optional[date] = None,
    ) -> Tuple[date, date]:
        if start_date and end_date and end_date >= start_date:
            return start_date, end_date
        s_date = start_date or today
        if scope == "today":
            return s_date, s_date
        if scope == "tomorrow":
            tmrw = today + timedelta(days=1)
            return tmrw, tmrw
        if scope == "monthly":
            return s_date, s_date + timedelta(days=29)
        if scope == "exam_prep" and target_exam_date and target_exam_date >= s_date:
            # Cap single timetable generation window cleanly at 45 days max for clarity
            capped_end = min(target_exam_date, s_date + timedelta(days=45))
            return s_date, capped_end
        # Default weekly (7 days)
        return s_date, s_date + timedelta(days=6)

    def build_timetable(
        self,
        db: Session,
        user_id: int,
        plan_scope: str = "weekly",
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        target_exam_date: Optional[date] = None,
        subject_ids: Optional[List[int]] = None,
        include_revisions: bool = True,
        preserve_locked_sessions: bool = True,
        ai_learning_objectives: Optional[Dict[int, str]] = None,
    ) -> Dict[str, Any]:
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)
        range_start, range_end = self.resolve_date_range(
            plan_scope, today, start_date, end_date, target_exam_date
        )

        # 1. Fetch confirmed student subjects, units, pending topics, and prerequisites
        subj_q = (
            select(StudentSubject)
            .where(StudentSubject.user_id == user_id)
            .options(selectinload(StudentSubject.units).selectinload(SubjectUnit.topics))
            .order_by(StudentSubject.code)
        )
        if subject_ids:
            subj_q = subj_q.where(StudentSubject.id.in_(subject_ids))
        subjects = list(db.execute(subj_q).scalars().all())

        prereqs_rows = list(
            db.execute(select(TopicPrerequisite).where(TopicPrerequisite.user_id == user_id))
            .scalars()
            .all()
        )
        prereq_by_topic: Dict[int, List[int]] = defaultdict(list)
        dependent_counts: Dict[int, int] = defaultdict(int)
        for pr in prereqs_rows:
            prereq_by_topic[pr.topic_id].append(pr.prerequisite_topic_id)
            dependent_counts[pr.prerequisite_topic_id] += 1

        # 2. Fetch examinations & due/scheduled revisions
        exams = list(
            db.execute(select(Examination).where(Examination.user_id == user_id))
            .scalars()
            .all()
        )
        exams_by_subject: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        for ex in exams:
            exams_by_subject[ex.subject_id].append({
                "id": ex.id,
                "exam_date": ex.exam_date,
                "priority": ex.priority,
                "weightage_percent": ex.weightage_percent,
                "is_completed": ex.is_completed,
            })

        revisions = list(
            db.execute(
                select(RevisionSchedule).where(
                    RevisionSchedule.user_id == user_id,
                    RevisionSchedule.status.in_(["scheduled", "due"]),
                )
            )
            .scalars()
            .all()
        )
        rev_by_topic: Dict[int, Dict[str, Any]] = {}
        for rv in revisions:
            rev_by_topic[rv.topic_id] = {
                "revision_id": rv.id,
                "due_date": rv.due_date,
                "confidence_rating": rv.confidence_rating,
                "is_due": rv.due_date <= range_end,
            }

        # Collect genuine analyzed past-paper topic frequency map (never penalizes subjects without papers)
        past_paper_freq_map: Dict[int, Dict[str, Any]] = {}
        try:
            pp_records = list(
                db.execute(
                    select(PastPaperAnalysisRecord).where(PastPaperAnalysisRecord.user_id == user_id)
                )
                .scalars()
                .all()
            )
            if pp_records:
                unique_by_subj: Dict[Optional[int], Set[str]] = defaultdict(set)
                unique_rec_ids: List[int] = []
                seen_hashes: Set[str] = set()
                for pr in pp_records:
                    unique_by_subj[pr.subject_id].add(pr.file_hash)
                    if pr.file_hash not in seen_hashes:
                        seen_hashes.add(pr.file_hash)
                        unique_rec_ids.append(pr.id)
                if unique_rec_ids:
                    pp_qs = list(
                        db.execute(
                            select(ExtractedPastQuestion).where(
                                ExtractedPastQuestion.user_id == user_id,
                                ExtractedPastQuestion.analysis_record_id.in_(unique_rec_ids),
                                ExtractedPastQuestion.topic_id.isnot(None),
                            )
                        )
                        .scalars()
                        .all()
                    )
                    topic_paper_sets: Dict[int, Set[int]] = defaultdict(set)
                    topic_subj_map: Dict[int, Optional[int]] = {}
                    for pq in pp_qs:
                        if pq.topic_id:
                            topic_paper_sets[pq.topic_id].add(pq.analysis_record_id)
                            topic_subj_map[pq.topic_id] = pq.subject_id
                    for tid, pset in topic_paper_sets.items():
                        sid = topic_subj_map.get(tid)
                        tot_p = len(unique_by_subj.get(sid) or seen_hashes)
                        past_paper_freq_map[tid] = {
                            "paper_count": len(pset),
                            "total_papers": max(len(pset), tot_p),
                        }
        except Exception as exc:
            logger.debug(f"Past paper frequency map lookup skipped: {exc}")

        # 3. Collect remaining incomplete workload (never schedule completed topics as new learning)
        candidate_tasks: List[Dict[str, Any]] = []
        subject_lookup: Dict[int, StudentSubject] = {}

        for sub in subjects:
            subject_lookup[sub.id] = sub
            sub_dict = {
                "id": sub.id,
                "code": sub.code,
                "name": sub.name,
                "priority": sub.priority,
                "difficulty": sub.difficulty,
                "exam_date": sub.exam_date,
            }
            if sub.units:
                for unit in sub.units:
                    for topic in unit.topics:
                        if topic.is_completed:
                            continue
                        t_dict = {
                            "id": topic.id,
                            "unit_id": unit.id,
                            "unit_number": unit.unit_number,
                            "unit_title": unit.title,
                            "subject_id": sub.id,
                            "subject_code": sub.code,
                            "subject_name": sub.name,
                            "subject_color": sub.color or "#6366F1",
                            "title": topic.title,
                            "description": topic.description or "",
                            "estimated_minutes": max(20, min(240, int(topic.estimated_minutes or setting.preferred_session_minutes))),
                            "difficulty": topic.difficulty,
                            "marks_weightage": topic.marks_weightage,
                            "order_index": topic.order_index,
                            "prerequisite_ids": prereq_by_topic.get(topic.id, []),
                            "learning_objectives": topic.learning_objectives or [],
                        }
                        prio = prioritization_service.score_topic(
                            topic=t_dict,
                            subject=sub_dict,
                            today=today,
                            exams_by_subject=exams_by_subject,
                            dependent_counts=dependent_counts,
                            revision_map=rev_by_topic,
                            past_paper_frequency_map=past_paper_freq_map,
                        )
                        t_dict.update(prio)
                        t_dict["session_type"] = "new_topic"
                        candidate_tasks.append(t_dict)
            else:
                # Subject exists with no uploaded units/topics yet: create 1 honest foundational study block
                prio = prioritization_service.score_topic(
                    topic={"id": None, "difficulty": sub.difficulty, "marks_weightage": 0.0},
                    subject=sub_dict,
                    today=today,
                    exams_by_subject=exams_by_subject,
                    dependent_counts={},
                )
                candidate_tasks.append({
                    "id": None,
                    "unit_id": None,
                    "unit_number": 1,
                    "unit_title": "Core Subject Study",
                    "subject_id": sub.id,
                    "subject_code": sub.code,
                    "subject_name": sub.name,
                    "subject_color": sub.color or "#6366F1",
                    "title": f"{sub.name} – Core Foundations & Syllabus Review",
                    "description": f"Foundational study session for {sub.code} ({sub.name}). Upload syllabus PDF for granular unit breakdown.",
                    "estimated_minutes": setting.preferred_session_minutes,
                    "difficulty": sub.difficulty,
                    "order_index": 0,
                    "prerequisite_ids": [],
                    "learning_objectives": [f"Review core fundamentals of {sub.name}"],
                    "session_type": "new_topic",
                    **prio,
                })

        # Add due spaced-repetition revisions for completed topics if requested
        if include_revisions:
            for rv in revisions:
                if rv.due_date <= range_end:
                    # Fetch topic + subject
                    topic_obj = db.get(SubjectTopic, rv.topic_id)
                    sub_obj = subject_lookup.get(rv.subject_id) or db.get(StudentSubject, rv.subject_id)
                    if not topic_obj or not sub_obj:
                        continue
                    # Only add revision session if topic isn't already queued as new_topic
                    if any(ct.get("id") == topic_obj.id for ct in candidate_tasks):
                        continue
                    candidate_tasks.append({
                        "id": topic_obj.id,
                        "unit_id": topic_obj.unit_id,
                        "unit_number": 99,
                        "unit_title": "Spaced Repetition",
                        "subject_id": sub_obj.id,
                        "subject_code": sub_obj.code,
                        "subject_name": sub_obj.name,
                        "subject_color": sub_obj.color or "#6366F1",
                        "title": f"Revision: {topic_obj.title}",
                        "description": rv.recall_prompt or f"Active recall session (Day {rv.interval_days} checkpoint)",
                        "estimated_minutes": min(45, setting.preferred_session_minutes),
                        "difficulty": topic_obj.difficulty,
                        "order_index": 999,
                        "prerequisite_ids": [],
                        "learning_objectives": [rv.recall_prompt or f"Recall core concepts of {topic_obj.title}"],
                        "session_type": "concept_revision",
                        "priority_score": 82.0 if rv.due_date <= today else 70.0,
                        "priority_label": "high",
                        "explanation": f"Spaced repetition due ({rv.interval_days}-day retention interval)",
                        "source_breakdown": {
                            "revision_interval": {
                                "source_type": "performance_record",
                                "detail": f"Day {rv.interval_days} scheduled review",
                            }
                        },
                        "earliest_exam_date": None,
                    })

        # 4. Topological prerequisite sorting + circular prerequisite detection
        ordered_tasks, detected_cycles = topological_order_with_cycle_detection(candidate_tasks)

        # 5. Compute available time slots per day (excluding locked sessions if requested)
        # Note: if regenerating unlocked sessions, we keep ONLY locked + completed/in_progress sessions as fixed
        locked_or_done = db.execute(
            select(StudySession).where(
                StudySession.user_id == user_id,
                StudySession.scheduled_date >= range_start,
                StudySession.scheduled_date <= range_end,
                StudySession.status.in_(["scheduled", "in_progress", "completed", "partially_completed"]),
            )
        ).scalars().all()
        unlocked_future_ids = [
            s.id for s in locked_or_done
            if (not s.is_locked and s.status == "scheduled") or (not preserve_locked_sessions and s.status == "scheduled")
        ]
        slot_map = availability_service.compute_free_slots_for_date_range(
            db=db,
            user_id=user_id,
            start_date=range_start,
            end_date=range_end,
            include_locked_sessions=True,
            exclude_session_ids=unlocked_future_ids,
        )

        # Mutable daily state tracking free intervals and remaining daily capacity
        day_cursor_list = sorted(slot_map.keys())
        free_ivs_by_day: Dict[date, List[List[int]]] = {
            d: [[iv[0], iv[1]] for iv in slot_map[d]["free_intervals"]]
            for d in day_cursor_list
        }
        rem_cap_by_day: Dict[date, int] = {
            d: int(slot_map[d]["max_minutes"])
            for d in day_cursor_list
        }
        continuous_study_by_day: Dict[date, int] = {d: 0 for d in day_cursor_list}

        proposed_sessions: List[Dict[str, Any]] = []
        unscheduled_workload: List[Dict[str, Any]] = []
        scheduled_topic_end: Dict[int, Tuple[date, int]] = {}  # topic_id -> (date, end_min)

        short_break = int(setting.short_break_minutes)
        long_break = int(setting.long_break_minutes)
        max_continuous = int(setting.max_continuous_study_minutes)

        # 6. Allocate tasks deterministically into earliest feasible slots respecting prerequisites & deadlines
        for task in ordered_tasks:
            duration = int(task["estimated_minutes"])
            # Respect max single session ceiling
            session_chunk = min(duration, max_continuous, 180)
            if session_chunk < 15:
                session_chunk = 20

            # Earliest date allowed based on prerequisite completion/scheduling
            min_allowed_date = range_start
            min_allowed_min_on_date = 0
            for p_id in task.get("prerequisite_ids", []):
                if p_id in scheduled_topic_end:
                    p_date, p_end = scheduled_topic_end[p_id]
                    if p_date > min_allowed_date:
                        min_allowed_date = p_date
                        min_allowed_min_on_date = p_end + short_break
                    elif p_date == min_allowed_date:
                        min_allowed_min_on_date = max(min_allowed_min_on_date, p_end + short_break)

            # Exam deadline constraint
            deadline_date: Optional[date] = None
            if task.get("earliest_exam_date"):
                try:
                    deadline_date = date.fromisoformat(task["earliest_exam_date"])
                except Exception:
                    deadline_date = None

            placed = False
            for d in day_cursor_list:
                if d < min_allowed_date:
                    continue
                if deadline_date and d > deadline_date:
                    # Deadline already passed relative to remaining days; do not place past exam date if infeasible
                    break
                if rem_cap_by_day[d] < min(session_chunk, 20):
                    continue

                # Determine actual allocatable duration for this day
                alloc_len = min(session_chunk, rem_cap_by_day[d])
                if alloc_len < 15:
                    continue

                ivs = free_ivs_by_day[d]
                for idx, iv in enumerate(ivs):
                    eff_start = iv[0]
                    if d == min_allowed_date:
                        eff_start = max(eff_start, min_allowed_min_on_date)
                    if iv[1] - eff_start >= alloc_len:
                        s_start = eff_start
                        s_end = s_start + alloc_len

                        # Update interval with break gap
                        continuous_study_by_day[d] += alloc_len
                        gap = long_break if continuous_study_by_day[d] >= max_continuous else short_break
                        if continuous_study_by_day[d] >= max_continuous:
                            continuous_study_by_day[d] = 0

                        # Split or advance interval
                        new_ivs = []
                        if s_start > iv[0] + 15:
                            new_ivs.append([iv[0], s_start])
                        if iv[1] - (s_end + gap) >= 15:
                            new_ivs.append([s_end + gap, iv[1]])
                        free_ivs_by_day[d] = ivs[:idx] + new_ivs + ivs[idx + 1:]
                        rem_cap_by_day[d] -= alloc_len

                        obj_text = (
                            (ai_learning_objectives or {}).get(task["id"])
                            or (task["learning_objectives"][0] if task.get("learning_objectives") else "")
                            or task.get("description")
                            or f"Complete structured study of {task['title']}"
                        )

                        proposed_sessions.append({
                            "temp_id": f"prop_{uuid.uuid4().hex[:10]}",
                            "subject_id": task.get("subject_id"),
                            "subject_code": task.get("subject_code"),
                            "subject_name": task.get("subject_name"),
                            "subject_color": task.get("subject_color", "#6366F1"),
                            "unit_id": task.get("unit_id"),
                            "unit_title": task.get("unit_title"),
                            "topic_id": task.get("id"),
                            "topic_title": task.get("title"),
                            "title": task.get("title"),
                            "learning_objective": obj_text,
                            "scheduled_date": d,
                            "start_time": minutes_to_hhmm(s_start),
                            "end_time": minutes_to_hhmm(s_end),
                            "planned_duration_minutes": alloc_len,
                            "session_type": task.get("session_type", "new_topic"),
                            "priority_score": float(task.get("priority_score", 50.0)),
                            "priority_label": task.get("priority_label", "medium"),
                            "priority_explanation": task.get("explanation", ""),
                            "priority_source_breakdown": task.get("source_breakdown", {}),
                        })
                        if task.get("id") is not None:
                            scheduled_topic_end[task["id"]] = (d, s_end)
                        placed = True
                        break

                if placed:
                    break

            if not placed:
                reason = (
                    f"Insufficient available study time before exam deadline ({deadline_date.isoformat()})"
                    if deadline_date
                    else f"Insufficient available study hours between {range_start.isoformat()} and {range_end.isoformat()}"
                )
                unscheduled_workload.append({
                    "topic_id": task.get("id"),
                    "title": task.get("title"),
                    "subject_code": task.get("subject_code"),
                    "subject_name": task.get("subject_name"),
                    "estimated_minutes": duration,
                    "priority_label": task.get("priority_label", "medium"),
                    "deadline": deadline_date.isoformat() if deadline_date else None,
                    "reason": reason,
                })

        total_planned_minutes = sum(s["planned_duration_minutes"] for s in proposed_sessions)
        unscheduled_minutes = sum(u["estimated_minutes"] for u in unscheduled_workload)

        return {
            "plan_scope": plan_scope,
            "start_date": range_start,
            "end_date": range_end,
            "timezone": setting.timezone,
            "daily_hours_limit": setting.daily_hours_limit,
            "proposed_sessions": proposed_sessions,
            "total_planned_minutes": total_planned_minutes,
            "unscheduled_workload": unscheduled_workload,
            "unscheduled_workload_minutes": unscheduled_minutes,
            "circular_prerequisites": detected_cycles,
            "prioritized_topics": [
                {
                    "topic_id": t.get("id"),
                    "title": t.get("title"),
                    "subject_code": t.get("subject_code"),
                    "priority_score": t.get("priority_score"),
                    "priority_label": t.get("priority_label"),
                    "explanation": t.get("explanation"),
                    "source_breakdown": t.get("source_breakdown"),
                }
                for t in ordered_tasks[:15]
            ],
            "feasible": len(unscheduled_workload) == 0 and len(detected_cycles) == 0,
        }


scheduling_engine = DeterministicSchedulingEngine()
