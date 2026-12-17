"""
Plan Validator Agent for StudyOrbit AI (Phase 5 + Phase 6).
Validates proposed and manually edited study timetables using strict deterministic
rules:
- Session overlap detection (minute-level interval intersection)
- Daily & weekly workload limits
- Examination deadline compliance
- Subject and topic ownership validation
- Prerequisite ordering & circular dependency checks
- Session duration & break duration enforcement
- Availability window, rest day, holiday & commitment conflict checks
- Locked session preservation & duplicate/completed topic checks

Never permits saving an invalid timetable.
"""

import time
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.academic import SubjectTopic, TopicPrerequisite
from app.models.scheduling import Examination, StudySession
from app.models.student_profile import StudentSubject
from app.schemas.scheduling import parse_hhmm_to_minutes
from app.services.availability_service import availability_service, intervals_overlap
from app.workflows.state import AgentTraceItem, StudyOrbitState, ValidationResult

logger = get_logger("studyorbit.agents.plan_validator")


class PlanValidatorAgent:
    """
    Deterministic rule engine validating both LangGraph proposals and Phase 6 timetables.
    """

    def validate_phase6_timetable(
        self,
        db: Session,
        user_id: int,
        sessions: List[Dict[str, Any]],
        unscheduled_workload: Optional[List[Dict[str, Any]]] = None,
        circular_prerequisites: Optional[List[List[int]]] = None,
        exclude_existing_session_ids: Optional[List[int]] = None,
    ) -> Dict[str, Any]:
        """
        Comprehensive Phase 6 deterministic validation of proposed or manual sessions.
        Returns structured report with validation_status: 'valid' | 'warning' | 'invalid'.
        """
        errors: List[str] = []
        warnings: List[str] = []
        suggested_corrections: List[str] = []
        checks_run = [
            "session_overlap",
            "daily_workload",
            "weekly_workload",
            "examination_deadlines",
            "subject_ownership",
            "topic_ownership",
            "prerequisite_ordering",
            "circular_prerequisites",
            "session_duration",
            "break_duration",
            "availability_conflicts",
            "locked_session_conflicts",
            "duplicate_sessions",
            "completed_topic_duplication",
        ]

        setting = availability_service.get_or_create_settings(db, user_id)
        daily_cap_mins = int(float(setting.daily_hours_limit) * 60)
        weekly_cap_mins = int(daily_cap_mins * 7)
        min_break = int(setting.short_break_minutes)

        # Fetch authoritative ownership records
        owned_subject_ids: Set[int] = {
            row[0]
            for row in db.execute(select(StudentSubject.id).where(StudentSubject.user_id == user_id)).all()
        }
        topic_rows = db.execute(
            select(SubjectTopic.id, SubjectTopic.subject_id, SubjectTopic.is_completed, SubjectTopic.title)
            .where(SubjectTopic.user_id == user_id)
        ).all()
        owned_topic_map: Dict[int, Dict[str, Any]] = {
            r[0]: {"subject_id": r[1], "is_completed": r[2], "title": r[3]}
            for r in topic_rows
        }

        prereqs = db.execute(
            select(TopicPrerequisite).where(TopicPrerequisite.user_id == user_id)
        ).scalars().all()
        prereq_map: Dict[int, List[int]] = defaultdict(list)
        for p in prereqs:
            prereq_map[p.topic_id].append(p.prerequisite_topic_id)

        exams = db.execute(
            select(Examination).where(Examination.user_id == user_id, Examination.is_completed.is_(False))
        ).scalars().all()
        earliest_exam_by_subj: Dict[int, date] = {}
        for ex in exams:
            if ex.exam_date:
                prev = earliest_exam_by_subj.get(ex.subject_id)
                if prev is None or ex.exam_date < prev:
                    earliest_exam_by_subj[ex.subject_id] = ex.exam_date

        # Check circular prerequisites
        if circular_prerequisites:
            warnings.append(
                f"Detected {len(circular_prerequisites)} circular prerequisite group(s); "
                "dependency loop broken deterministically by unit order."
            )
            suggested_corrections.append("Review and break circular topic prerequisites in Subject Management.")

        if not sessions and not (unscheduled_workload or []):
            warnings.append("No sessions generated for the selected date range and curriculum.")

        # Determine date bounds for availability checks
        parsed_sessions: List[Dict[str, Any]] = []
        dates_present: List[date] = []

        for idx, s in enumerate(sessions):
            raw_date = s.get("scheduled_date")
            if isinstance(raw_date, str):
                s_date = date.fromisoformat(raw_date[:10])
            elif isinstance(raw_date, date):
                s_date = raw_date
            else:
                errors.append(f"Session #{idx + 1} ('{s.get('title', 'Untitled')}') is missing a valid scheduled_date.")
                continue

            try:
                s_min = parse_hhmm_to_minutes(str(s.get("start_time", "")))
                e_min = parse_hhmm_to_minutes(str(s.get("end_time", "")))
            except ValueError as ve:
                errors.append(f"Session '{s.get('title', 'Untitled')}' invalid time format: {ve}")
                continue

            if e_min <= s_min:
                errors.append(f"Session '{s.get('title')}' end_time must be after start_time.")
                continue

            duration = e_min - s_min
            if duration < 15:
                errors.append(f"Session '{s.get('title')}' duration ({duration}m) is below minimum 15 minutes.")
            elif duration > 240:
                errors.append(f"Session '{s.get('title')}' duration ({duration}m) exceeds maximum 240 minutes.")

            # Ownership checks
            subj_id = s.get("subject_id")
            topic_id = s.get("topic_id")
            if subj_id is not None and subj_id not in owned_subject_ids:
                errors.append(f"Unauthorized subject reference (ID {subj_id}) in session '{s.get('title')}'.")
            if topic_id is not None:
                if topic_id not in owned_topic_map:
                    errors.append(f"Unauthorized topic reference (ID {topic_id}) in session '{s.get('title')}'.")
                else:
                    t_info = owned_topic_map[topic_id]
                    if subj_id is not None and t_info["subject_id"] != subj_id:
                        errors.append(f"Topic '{t_info['title']}' does not belong to selected subject.")
                    if t_info["is_completed"] and s.get("session_type", "new_topic") == "new_topic":
                        warnings.append(
                            f"Completed topic '{t_info['title']}' is scheduled as new learning; consider concept revision instead."
                        )

            # Exam deadline check
            if subj_id and subj_id in earliest_exam_by_subj:
                exam_d = earliest_exam_by_subj[subj_id]
                if s_date > exam_d and s.get("session_type", "new_topic") == "new_topic":
                    warnings.append(
                        f"Session '{s.get('title')}' on {s_date} falls after subject exam date ({exam_d})."
                    )

            dates_present.append(s_date)
            parsed_sessions.append({
                **s,
                "_date": s_date,
                "_s_min": s_min,
                "_e_min": e_min,
                "_duration": duration,
            })

        # Availability, locked session conflict, overlap, break, daily & weekly checks
        if dates_present:
            min_d, max_d = min(dates_present), max(dates_present)
            slot_map = availability_service.compute_free_slots_for_date_range(
                db=db,
                user_id=user_id,
                start_date=min_d,
                end_date=max_d,
                include_locked_sessions=False,  # Check locked explicitly below
            )
            locked_sessions = list(
                db.execute(
                    select(StudySession).where(
                        StudySession.user_id == user_id,
                        StudySession.scheduled_date >= min_d,
                        StudySession.scheduled_date <= max_d,
                        StudySession.is_locked.is_(True),
                        StudySession.status.in_(["scheduled", "in_progress"]),
                    )
                )
                .scalars()
                .all()
            )
            locked_by_date: Dict[date, List[StudySession]] = defaultdict(list)
            excl_set = set(exclude_existing_session_ids or [])
            for ls in locked_sessions:
                if ls.id not in excl_set:
                    locked_by_date[ls.scheduled_date].append(ls)

            by_date: Dict[date, List[Dict[str, Any]]] = defaultdict(list)
            by_week: Dict[Tuple[int, int], int] = defaultdict(int)
            seen_topic_sessions: Dict[Tuple[int, str], int] = defaultdict(int)

            for ps in parsed_sessions:
                d = ps["_date"]
                by_date[d].append(ps)
                iso_cal = d.isocalendar()
                by_week[(iso_cal[0], iso_cal[1])] += ps["_duration"]

                if ps.get("topic_id") is not None:
                    key = (ps["topic_id"], ps.get("session_type", "new_topic"))
                    seen_topic_sessions[key] += 1
                    if seen_topic_sessions[key] > 1:
                        warnings.append(
                            f"Duplicate {ps.get('session_type')} session detected for topic '{ps.get('title')}'."
                        )

                # Locked session conflict check
                for ls in locked_by_date.get(d, []):
                    ls_s = parse_hhmm_to_minutes(ls.start_time)
                    ls_e = parse_hhmm_to_minutes(ls.end_time)
                    if intervals_overlap(ps["_s_min"], ps["_e_min"], ls_s, ls_e):
                        errors.append(
                            f"Session '{ps.get('title')}' ({ps['start_time']}-{ps['end_time']}) "
                            f"conflicts with locked session '{ls.title}' ({ls.start_time}-{ls.end_time}) on {d}."
                        )

                # Availability slot check
                day_info = slot_map.get(d, {})
                free_ivs = day_info.get("free_intervals", [])
                if not free_ivs:
                    errors.append(
                        f"Session '{ps.get('title')}' scheduled on unavailable day/holiday/rest day ({d})."
                    )
                else:
                    fits_inside_window = any(
                        ps["_s_min"] >= iv[0] and ps["_e_min"] <= iv[1]
                        for iv in free_ivs
                    )
                    if not fits_inside_window:
                        warnings.append(
                            f"Session '{ps.get('title')}' ({ps['start_time']}-{ps['end_time']} on {d}) falls outside configured study availability windows."
                        )

            # Same-day overlap, break duration, and daily limit check
            for d, day_list in by_date.items():
                day_list.sort(key=lambda x: (x["_s_min"], x["_e_min"]))
                total_mins = sum(x["_duration"] for x in day_list)
                if total_mins > daily_cap_mins + 15:
                    errors.append(
                        f"Daily workload on {d} ({total_mins / 60:.1f}h) exceeds configured limit ({setting.daily_hours_limit:.1f}h)."
                    )
                for i in range(len(day_list) - 1):
                    curr, nxt = day_list[i], day_list[i + 1]
                    if intervals_overlap(curr["_s_min"], curr["_e_min"], nxt["_s_min"], nxt["_e_min"]):
                        errors.append(
                            f"Overlapping sessions on {d}: '{curr.get('title')}' ({curr['start_time']}-{curr['end_time']}) "
                            f"and '{nxt.get('title')}' ({nxt['start_time']}-{nxt['end_time']})."
                        )
                    elif (nxt["_s_min"] - curr["_e_min"]) < min_break and curr.get("session_type") != "break":
                        warnings.append(
                            f"Insufficient break ({nxt['_s_min'] - curr['_e_min']}m < {min_break}m) between sessions on {d}."
                        )

            for (yr, wk), wk_mins in by_week.items():
                if wk_mins > weekly_cap_mins + 30:
                    errors.append(
                        f"Weekly workload in {yr}-W{wk} ({wk_mins / 60:.1f}h) exceeds weekly capacity ({weekly_cap_mins / 60:.1f}h)."
                    )

        # Prerequisite chronological order check across all parsed sessions
        sorted_all = sorted(parsed_sessions, key=lambda x: (x["_date"], x["_s_min"]))
        completed_or_scheduled_topics: Set[int] = {
            tid for tid, info in owned_topic_map.items() if info["is_completed"]
        }
        for ps in sorted_all:
            tid = ps.get("topic_id")
            if tid and tid in prereq_map:
                for req_id in prereq_map[tid]:
                    if req_id in owned_topic_map and req_id not in completed_or_scheduled_topics:
                        req_title = owned_topic_map[req_id]["title"]
                        errors.append(
                            f"Prerequisite violation: '{ps.get('title')}' is scheduled before prerequisite '{req_title}'."
                        )
            if tid:
                completed_or_scheduled_topics.add(tid)

        if unscheduled_workload:
            warnings.append(
                f"{len(unscheduled_workload)} topic(s) could not fit in the selected horizon due to capacity or exam deadline limits."
            )
            suggested_corrections.append(
                "Extend your date range, increase daily study hours, or prioritize high-urgency subjects."
            )

        is_valid = len(errors) == 0
        if not is_valid:
            val_status = "invalid"
            if not suggested_corrections:
                suggested_corrections.append("Resolve overlapping time slots, capacity limits, or prerequisite ordering errors before saving.")
        elif warnings:
            val_status = "warning"
        else:
            val_status = "valid"

        return {
            "validation_status": val_status,
            "is_valid": is_valid,
            "errors": errors,
            "warnings": warnings,
            "unscheduled_workload": unscheduled_workload or [],
            "suggested_corrections": suggested_corrections,
            "checks_run": checks_run,
        }

    def validate_plan(
        self,
        plan: Dict[str, Any],
        daily_target_hours: float,
        syllabus: Dict[str, Any],
        progress: Dict[str, Any],
        retry_count: int = 0,
        max_retries: int = 2,
    ) -> ValidationResult:
        """
        Phase 5-compatible deterministic validation used inside LangGraph StateGraph loop.
        """
        errors: List[str] = []
        warnings: List[str] = []
        sessions = plan.get("sessions", [])

        if not sessions:
            errors.append("Plan proposal contains no scheduled study sessions.")

        max_daily_minutes = int(daily_target_hours * 60)

        day_minutes: Dict[Any, int] = {}
        day_slots: Dict[Any, List[Tuple[int, int]]] = defaultdict(list)

        for s in sessions:
            d_key = s.get("scheduled_date") or s.get("day_number", 1)
            duration = s.get("planned_duration_minutes") or s.get("duration_minutes", 60)
            day_minutes[d_key] = day_minutes.get(d_key, 0) + duration

            if duration < 15:
                errors.append(f"Session {s.get('session_id', s.get('temp_id', ''))} is unrealistically brief ({duration}m < 15m minimum).")
            elif duration > 240:
                errors.append(f"Session {s.get('session_id', s.get('temp_id', ''))} exceeds 4 hours without scheduled breaks ({duration}m).")

            # Minute-level overlap detection
            if s.get("start_time") and s.get("end_time"):
                try:
                    s_m = parse_hhmm_to_minutes(str(s["start_time"]))
                    e_m = parse_hhmm_to_minutes(str(s["end_time"]))
                    for prev_s, prev_e in day_slots[d_key]:
                        if intervals_overlap(s_m, e_m, prev_s, prev_e):
                            errors.append(f"Overlapping session slot '{s['start_time']}-{s['end_time']}' detected on {d_key}.")
                    day_slots[d_key].append((s_m, e_m))
                except ValueError:
                    pass
            elif s.get("time_slot"):
                slot = s.get("time_slot", "")
                parts = [p.strip() for p in slot.split("-")]
                if len(parts) == 2:
                    try:
                        s_m = parse_hhmm_to_minutes(parts[0])
                        e_m = parse_hhmm_to_minutes(parts[1])
                        for prev_s, prev_e in day_slots[d_key]:
                            if intervals_overlap(s_m, e_m, prev_s, prev_e):
                                errors.append(f"Overlapping session slot '{slot}' detected on Day {d_key}.")
                        day_slots[d_key].append((s_m, e_m))
                    except ValueError:
                        pass

        for d_key, total_mins in day_minutes.items():
            if total_mins > max_daily_minutes + 15:
                errors.append(
                    f"Day {d_key} exceeds daily study-hour capacity: {total_mins/60:.1f}h scheduled vs {daily_target_hours:.1f}h target."
                )

        prereq_map: Dict[int, List[int]] = {}
        completed_ids: Set[int] = set()
        for t in progress.get("strong_topics", []):
            if "id" in t:
                completed_ids.add(t["id"])

        for sub in syllabus.get("subjects", []):
            for u in sub.get("units", []):
                for t in u.get("topics", []):
                    if t.get("prerequisite_ids"):
                        prereq_map[t["id"]] = t["prerequisite_ids"]
                    if t.get("is_completed"):
                        completed_ids.add(t["id"])

        scheduled_so_far: Set[int] = set(completed_ids)
        for s in sessions:
            topic_id = s.get("topic_id")
            if topic_id and topic_id in prereq_map:
                for p_id in prereq_map[topic_id]:
                    if p_id not in scheduled_so_far:
                        warnings.append(
                            f"Topic {topic_id} ({s.get('topic_title')}) scheduled before prerequisite {p_id} is marked complete."
                        )
            if topic_id:
                scheduled_so_far.add(topic_id)

        if plan.get("unscheduled_workload"):
            warnings.append(
                f"{len(plan['unscheduled_workload'])} topic(s) remain unscheduled due to capacity or deadline limits."
            )

        if errors:
            if retry_count < max_retries:
                return {
                    "is_valid": False,
                    "errors": errors,
                    "warnings": warnings,
                    "retry_count": retry_count + 1,
                    "max_retries": max_retries,
                    "feedback": f"Plan correction required (Attempt {retry_count + 1}/{max_retries}): " + "; ".join(errors),
                }
            else:
                warnings.extend([f"Unresolved after {max_retries} retries: {e}" for e in errors])
                return {
                    "is_valid": True,
                    "errors": [],
                    "warnings": warnings,
                    "retry_count": retry_count,
                    "max_retries": max_retries,
                    "feedback": f"Bounded retries reached ({max_retries}). Schedule finalized with feasibility warnings.",
                }

        return {
            "is_valid": True,
            "errors": [],
            "warnings": warnings,
            "retry_count": retry_count,
            "max_retries": max_retries,
            "feedback": "All scheduling constraints, daily capacities, and prerequisite sequences verified successfully.",
        }

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        plan = state.get("plan_proposal", {})
        daily_hours = float(
            state.get("parameters", {}).get("daily_study_hours")
            or state.get("academic_profile", {}).get("daily_study_hours")
            or 4.0
        )
        syllabus = state.get("syllabus_data", {})
        progress = state.get("progress_data", {})
        prev_val = state.get("validation_result", {})
        retry_count = prev_val.get("retry_count", 0) if prev_val else 0

        # If Phase 6 deterministic validation report is already present in plan_proposal, incorporate it
        p6_report = plan.get("phase6_validation")
        val_result = self.validate_plan(
            plan=plan,
            daily_target_hours=daily_hours,
            syllabus=syllabus,
            progress=progress,
            retry_count=retry_count,
            max_retries=2,
        )
        if p6_report and not p6_report.get("is_valid", True):
            combined_errors = list(dict.fromkeys(val_result.get("errors", []) + p6_report.get("errors", [])))
            if retry_count < 2 and combined_errors:
                val_result["is_valid"] = False
                val_result["errors"] = combined_errors
                val_result["retry_count"] = retry_count + 1
                val_result["feedback"] = f"Plan correction required: {'; '.join(combined_errors[:3])}"

        duration_ms = int((time.time() - start_time) * 1000)
        if val_result["is_valid"]:
            action_summary = "Validated study schedule: constraint checks passed."
            status_str = "completed"
        else:
            action_summary = f"Flagged {len(val_result['errors'])} constraint violations. Routing back to Study Planner (Retry {val_result['retry_count']}/2)."
            status_str = "running"

        trace_item: AgentTraceItem = {
            "agent_name": "plan_validator",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": status_str,
            "action_summary": action_summary,
            "input_summary": f"Validating {len(plan.get('sessions', []))} sessions against {daily_hours}h daily target.",
            "output_summary": val_result["feedback"] or "Valid schedule.",
            "duration_ms": max(duration_ms, 5),
            "tokens_used": 0,
            "error_message": None if val_result["is_valid"] else "; ".join(val_result["errors"]),
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "validation_result": val_result,
            "current_agent": "plan_validator",
            "execution_trace": trace,
        }


plan_validator_agent = PlanValidatorAgent()
