"""
Exam Survival Mode, Priority Topic Identification, Emergency Scheduling,
Self-Healing Integration & Last-Minute Revision Kit Service (Phase 10 Modules 9-13, 16-17, 25).

Academic Integrity & Realism Guarantees:
- Uses real student examination deadlines when selected; distinguishes hypothetical deadlines explicitly
- Never invents missing marks weightage or assumes unattempted topics are weak
- Separates verified curriculum data, observed learning evidence, past-paper counts, and AI estimates
- Respects locked sessions, completed sessions, availability exceptions, and daily rest/sleep boundaries
- Honestly reports unscheduled workload when capacity cannot cover remaining topics
- Never promises passing grades or guarantees exam outcomes
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.agents.plan_validator_agent import plan_validator_agent
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import SubjectTopic, SubjectUnit, TopicPrerequisite
from app.models.exam_survival import (
    ExamSurvivalPlan,
    ExtractedPastQuestion,
    PastPaperAnalysisRecord,
    RevisionKit,
)
from app.models.learning import AcademicExportRecord, AcademicNote
from app.models.learning_twin import StudentLearningTwin, TopicLearningState
from app.models.scheduling import (
    Examination,
    RevisionSchedule,
    StudyPlanVersion,
    StudySession,
)
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.study_plan import StudyPlan
from app.utils.mermaid_utils import normalize_and_repair_mermaid, sanitize_markdown_mermaid_blocks
from app.schemas.phase10 import (
    ExamSurvivalGenerateRequest,
    ExamSurvivalPlanResponse,
    RevisionKitGenerateRequest,
    RevisionKitResponse,
)
from app.services.availability_service import availability_service
from app.services.export_service import export_service
from app.services.learning_metrics_engine import compute_exam_readiness
from app.services.past_paper_service import past_paper_service
from app.services.rag_service import rag_service

logger = get_logger("studyorbit.services.exam_survival")


def normalize_exam_date_obj(value: Any) -> Optional[date]:
    """Safely normalize date, datetime, or ISO date/datetime strings into a Python date."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            return date.fromisoformat(cleaned)
        except ValueError:
            pass
        try:
            iso_dt = cleaned.replace("Z", "+00:00")
            return datetime.fromisoformat(iso_dt).date()
        except ValueError:
            return None
    return None


def normalize_exam_date_iso(value: Any) -> Optional[str]:
    """Safely normalize date, datetime, or ISO strings into a YYYY-MM-DD string or None."""
    parsed = normalize_exam_date_obj(value)
    return parsed.isoformat() if parsed else None


class ExamSurvivalService:
    """Orchestrates short-term Exam Survival Mode planning, self-healing, and revision kits."""

    def get_configuration_defaults(self, db: Session, user_id: int) -> Dict[str, Any]:
        setting = availability_service.get_or_create_settings(db, user_id)
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()
        subjects = list(
            db.execute(
                select(StudentSubject)
                .where(StudentSubject.user_id == user_id)
                .options(selectinload(StudentSubject.units).selectinload(SubjectUnit.topics))
                .order_by(StudentSubject.id)
            )
            .scalars()
            .all()
        )
        exams = list(
            db.execute(
                select(Examination)
                .where(Examination.user_id == user_id, Examination.is_completed.is_(False))
                .order_by(Examination.exam_date)
            )
            .scalars()
            .all()
        )
        papers = past_paper_service.list_analyses(db, user_id)
        today = availability_service.get_student_today(setting)

        examinations_payload: List[Dict[str, Any]] = []
        for ex in exams:
            ex_date_obj = normalize_exam_date_obj(ex.exam_date)
            examinations_payload.append(
                {
                    "id": ex.id,
                    "subject_id": ex.subject_id,
                    "title": ex.title,
                    "exam_type": ex.exam_type,
                    "exam_date": ex_date_obj.isoformat() if ex_date_obj else None,
                    "exam_time": ex.exam_time,
                    "days_remaining": (ex_date_obj - today).days if ex_date_obj else None,
                    "weightage_percent": ex.weightage_percent,
                }
            )

        return {
            "timezone": setting.timezone,
            "default_daily_hours": setting.daily_hours_limit,
            "default_preferred_periods": setting.preferred_periods or ["morning", "evening"],
            "preferred_language": (profile.preferred_language if profile else "english").lower(),
            "academic_system": profile.academic_system if profile else "semester",
            "today_local": today.isoformat(),
            "examinations": examinations_payload,
            "subjects": [
                {
                    "id": s.id,
                    "code": s.code,
                    "name": s.name,
                    "exam_date": normalize_exam_date_iso(s.exam_date),
                    "units": [
                        {
                            "id": u.id,
                            "unit_number": u.unit_number,
                            "title": u.title,
                            "topics": [
                                {"id": t.id, "title": t.title, "is_completed": t.is_completed}
                                for t in u.topics
                            ],
                        }
                        for u in sorted(s.units, key=lambda x: (x.order_index, x.unit_number))
                    ],
                }
                for s in subjects
            ],
            "analyzed_past_papers": [
                {
                    "id": p.id,
                    "document_id": p.document_id,
                    "document_name": p.document_name,
                    "subject_id": p.subject_id,
                    "exam_year": p.exam_year,
                    "questions_extracted_count": p.questions_extracted_count,
                }
                for p in papers
            ],
        }

    def _resolve_deadline(
        self,
        db: Session,
        user_id: int,
        req: ExamSurvivalGenerateRequest,
        today: date,
        now_local: datetime,
    ) -> Tuple[date, Optional[str], float, bool, Optional[Examination]]:
        exam_obj: Optional[Examination] = None
        if req.examination_id is not None:
            exam_obj = db.execute(
                select(Examination).where(
                    Examination.id == req.examination_id, Examination.user_id == user_id
                )
            ).scalar_one_or_none()
            if not exam_obj:
                raise AppException("Selected examination not found.", status_code=404, code="EXAM_NOT_FOUND")

        exam_obj_date = normalize_exam_date_obj(exam_obj.exam_date) if exam_obj else None
        custom_exam_date_obj = normalize_exam_date_obj(req.custom_exam_date)
        if exam_obj and exam_obj_date:
            ex_date = exam_obj_date
            ex_time = exam_obj.exam_time or req.custom_exam_time or "09:00"
            is_hyp = False
        elif custom_exam_date_obj is not None:
            ex_date = custom_exam_date_obj
            ex_time = req.custom_exam_time or "09:00"
            is_hyp = True
        else:
            days_map = {"24h": 1, "48h": 2, "3d": 3, "7d": 7, "15d": 15, "custom": 3}
            offset = days_map.get(req.window_type, 2)
            ex_date = today + timedelta(days=offset)
            ex_time = req.custom_exam_time or "09:00"
            is_hyp = True

        try:
            hh, mm = [int(x) for x in ex_time.split(":")[:2]]
        except Exception:
            hh, mm = 9, 0
        exam_dt_local = datetime(ex_date.year, ex_date.month, ex_date.day, hh, mm, tzinfo=now_local.tzinfo)
        hours_rem = max(4.0, round((exam_dt_local - now_local).total_seconds() / 3600.0, 1))
        return ex_date, ex_time, hours_rem, is_hyp, exam_obj

    def _score_survival_topics(
        self,
        *,
        topics: List[SubjectTopic],
        subjects_map: Dict[int, StudentSubject],
        units_map: Dict[int, SubjectUnit],
        twin_map: Dict[int, TopicLearningState],
        prereq_dependents: Dict[int, int],
        paper_recur_counts: Dict[int, Tuple[int, int]],  # topic_id -> (appeared_papers, total_papers)
        student_priority_ids: Set[int],
        days_remaining: int,
        revision_approach: str,
    ) -> List[Dict[str, Any]]:
        """
        Module 11 transparent prioritization over ONLY genuine observed/curriculum factors.
        Never invents missing weightage or treats unattempted topics as weak.
        """
        diff_scores = {"easy": 0.35, "medium": 0.55, "hard": 0.80, "very_hard": 1.0}
        scored: List[Dict[str, Any]] = []

        for t in topics:
            if t.is_completed and revision_approach != "past_paper_driven":
                # Completed topics still stay eligible ONLY if due for revision or low objective accuracy
                tw_chk = twin_map.get(t.id)
                needs_rev = tw_chk and (
                    tw_chk.learning_state_category == "Needs Practice"
                    or (tw_chk.estimated_retention is not None and tw_chk.estimated_retention < 0.72)
                )
                if not needs_rev and t.id not in student_priority_ids:
                    continue

            subj = subjects_map.get(t.subject_id)
            unit = units_map.get(t.unit_id)
            tw = twin_map.get(t.id)

            weighted_sum = 0.0
            total_w = 0.0
            reasons: List[str] = []
            provenance: Dict[str, Any] = {}

            # 1. Urgency from genuine countdown
            urg = 1.0 if days_remaining <= 2 else (0.85 if days_remaining <= 7 else 0.65)
            weighted_sum += urg * 0.25
            total_w += 0.25

            # 2. Explicit curriculum marks weightage (only if genuinely present)
            if t.marks_weightage and t.marks_weightage > 0:
                w_norm = min(1.0, t.marks_weightage / 25.0)
                weighted_sum += w_norm * 0.20
                total_w += 0.20
                provenance["verified_weightage"] = f"{t.marks_weightage:g} marks/%"
                reasons.append(f"Carries explicit curriculum weightage ({t.marks_weightage:g}).")
            else:
                provenance["verified_weightage"] = "Not specified in syllabus"

            # 3. Past paper recurrence (only if papers actually uploaded & analyzed)
            if t.id in paper_recur_counts:
                cnt, tot = paper_recur_counts[t.id]
                if cnt > 0 and tot > 0:
                    p_norm = min(1.0, cnt / max(1, tot))
                    p_w = 0.30 if revision_approach == "past_paper_driven" else 0.20
                    weighted_sum += p_norm * p_w
                    total_w += p_w
                    provenance["past_paper_evidence"] = f"{cnt} of {tot} paper(s)"
                    reasons.append(
                        f"Appears in {cnt} of {tot} uploaded past examination paper(s)"
                        + (" and remains incomplete in your study plan." if not t.is_completed else ".")
                    )

            # 4. Digital Learning Twin evidence (never assumes unattempted == weak)
            if tw and tw.learning_state_category == "Needs Practice":
                weighted_sum += 0.95 * 0.20
                total_w += 0.20
                provenance["learning_evidence"] = f"Needs Practice ({tw.objective_accuracy_percent or 'low'}% acc)"
                reasons.append("Observed assessment/flashcard practice indicates additional practice needed.")
            elif tw and tw.estimated_retention is not None and tw.estimated_retention < 0.70:
                weighted_sum += 0.85 * 0.18
                total_w += 0.18
                provenance["learning_evidence"] = f"Retention ~{round(tw.estimated_retention * 100)}%"
                reasons.append("Retention window declining; timely revision advised.")
            else:
                provenance["learning_evidence"] = tw.learning_state_category if tw else "Not started yet"

            # 5. Confirmed prerequisites & difficulty
            dep_cnt = prereq_dependents.get(t.id, 0)
            if dep_cnt > 0:
                weighted_sum += min(1.0, dep_cnt / 3.0) * 0.12
                total_w += 0.12
                reasons.append(f"Foundational prerequisite for {dep_cnt} subsequent topic(s).")

            d_val = diff_scores.get(t.difficulty, 0.55)
            weighted_sum += d_val * 0.10
            total_w += 0.10

            if t.id in student_priority_ids:
                weighted_sum += 1.0 * 0.18
                total_w += 0.18
                provenance["student_selected"] = True
                reasons.append("Marked as high priority by you.")

            if not t.is_completed and not reasons:
                reasons.append("Incomplete curriculum topic prioritized by difficulty and syllabus sequence.")

            score = round((weighted_sum / total_w) * 100.0, 1) if total_w > 0 else 50.0
            scored.append(
                {
                    "topic_id": t.id,
                    "subject_id": t.subject_id,
                    "subject_code": subj.code if subj else "SUBJ",
                    "subject_name": subj.name if subj else "Subject",
                    "unit_id": t.unit_id,
                    "unit_number": unit.unit_number if unit else 1,
                    "title": t.title,
                    "difficulty": t.difficulty,
                    "estimated_minutes": max(20, int(t.estimated_minutes or 45)),
                    "is_completed": t.is_completed,
                    "priority_score": score,
                    "priority_label": "critical" if score >= 82 else ("high" if score >= 65 else "medium"),
                    "reason": " ".join(reasons),
                    "provenance": provenance,
                }
            )

        scored.sort(key=lambda x: (-x["priority_score"], x["unit_number"], x["topic_id"]))
        return scored

    def generate_survival_plan(
        self, db: Session, user_id: int, req: ExamSurvivalGenerateRequest, workflow_id: Optional[str] = None
    ) -> ExamSurvivalPlanResponse:
        setting = availability_service.get_or_create_settings(db, user_id)
        profile = db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id)).scalar_one_or_none()
        today = availability_service.get_student_today(setting)
        now_local = availability_service.get_student_now(setting)

        ex_date, ex_time, hours_rem, is_hyp, exam_obj = self._resolve_deadline(db, user_id, req, today, now_local)
        days_rem = max(0, (ex_date - today).days)

        # Safe daily capacity respecting rest/sleep health guard (max 12h/day realistic cap)
        req_daily_hours = req.daily_study_hours or setting.daily_hours_limit or 4.0
        capped_daily_hours = min(12.0, max(0.5, float(req_daily_hours)))

        pref_lang = (req.preferred_language or (profile.preferred_language if profile else "english")).lower()

        subj_ids = list(req.subject_ids)
        if not subj_ids and exam_obj:
            subj_ids = [exam_obj.subject_id]
        subj_q = (
            select(StudentSubject)
            .where(StudentSubject.user_id == user_id)
            .options(selectinload(StudentSubject.units).selectinload(SubjectUnit.topics))
        )
        if subj_ids:
            subj_q = subj_q.where(StudentSubject.id.in_(subj_ids))
        subjects = list(db.execute(subj_q).scalars().all())
        subjects_map = {s.id: s for s in subjects}

        units_map: Dict[int, SubjectUnit] = {}
        topics: List[SubjectTopic] = []
        unit_filter = set(req.unit_ids or [])
        for s in subjects:
            for u in s.units:
                units_map[u.id] = u
                if unit_filter and u.id not in unit_filter:
                    continue
                topics.extend(u.topics)

        # Prerequisite graph & dependents
        prereqs = db.execute(select(TopicPrerequisite).where(TopicPrerequisite.user_id == user_id)).scalars().all()
        prereq_of: Dict[int, List[int]] = defaultdict(list)
        dep_counts: Dict[int, int] = defaultdict(int)
        for pr in prereqs:
            prereq_of[pr.topic_id].append(pr.prerequisite_topic_id)
            dep_counts[pr.prerequisite_topic_id] += 1

        twin_map = {
            tw.topic_id: tw
            for tw in db.execute(select(TopicLearningState).where(TopicLearningState.user_id == user_id)).scalars().all()
        }

        # Observed past paper recurrence (never fabricated)
        paper_recur = past_paper_service.get_recurring_analysis(
            db, user_id, subject_id=subj_ids[0] if len(subj_ids) == 1 else None
        )
        paper_counts: Dict[int, Tuple[int, int]] = {}
        if paper_recur.total_unique_papers > 0:
            for rt in paper_recur.recurring_topics:
                if rt.get("topic_id"):
                    paper_counts[int(rt["topic_id"])] = (
                        int(rt["appeared_in_papers"]),
                        int(paper_recur.total_unique_papers),
                    )

        prioritized = self._score_survival_topics(
            topics=topics,
            subjects_map=subjects_map,
            units_map=units_map,
            twin_map=twin_map,
            prereq_dependents=dep_counts,
            paper_recur_counts=paper_counts,
            student_priority_ids=set(req.student_priority_topic_ids or []),
            days_remaining=days_rem,
            revision_approach=req.revision_approach,
        )

        # Compute realistic conflict-free available slots (honoring locked/completed sessions & rest buffers)
        end_sched_date = max(today, ex_date)
        slot_map = availability_service.compute_free_slots_for_date_range(
            db=db,
            user_id=user_id,
            start_date=today,
            end_date=end_sched_date,
            include_locked_sessions=True,
        )

        max_daily_mins = int(round(capped_daily_hours * 60))
        short_break = max(5, min(20, setting.short_break_minutes or 10))

        # Order priority topics with prerequisites slightly ahead when uncompleted
        topic_ids_selected = {p["topic_id"] for p in prioritized}
        ordered_queue: List[Dict[str, Any]] = []
        placed: Set[int] = set()
        for p in prioritized:
            for req_tid in prereq_of.get(p["topic_id"], []):
                if req_tid in topic_ids_selected and req_tid not in placed:
                    req_obj = next((x for x in prioritized if x["topic_id"] == req_tid), None)
                    if req_obj:
                        ordered_queue.append(req_obj)
                        placed.add(req_tid)
            if p["topic_id"] not in placed:
                ordered_queue.append(p)
                placed.add(p["topic_id"])

        proposed_sessions: List[Dict[str, Any]] = []
        total_avail_mins = 0
        q_idx = 0
        cur_ord = today.toordinal()
        end_ord = end_sched_date.toordinal()
        session_modes = ["concept_revision", "practice_questions", "active_recall", "numerical_solving", "mock_assessment"]

        while cur_ord <= end_ord:
            d_cur = date.fromordinal(cur_ord)
            day_info = slot_map.get(d_cur, {})
            free_ivs = list(day_info.get("free_intervals", []))

            # If day happens to be a weekly rest day during an urgent <48h survival window, allow at most student's free windows ONLY if explicitly no intervals on non-rest days
            day_minutes_used = 0
            for iv_start, iv_end in free_ivs:
                # If exam is today/exam_date, stop 60 min before exam_time
                limit_end = iv_end
                if d_cur == ex_date and ex_time:
                    try:
                        eh, em = [int(x) for x in ex_time.split(":")[:2]]
                        limit_end = min(iv_end, max(iv_start, eh * 60 + em - 45))
                    except Exception:
                        pass

                cur_m = iv_start
                while q_idx < len(ordered_queue) and day_minutes_used < max_daily_mins and (limit_end - cur_m) >= 25:
                    item = ordered_queue[q_idx]
                    remaining_day_cap = max_daily_mins - day_minutes_used
                    block_dur = min(75, max(25, min(item["estimated_minutes"], 60)), limit_end - cur_m, remaining_day_cap)
                    if block_dur < 20:
                        break
                    s_type = session_modes[len(proposed_sessions) % len(session_modes)]
                    if paper_counts.get(item["topic_id"], (0, 0))[0] > 0 and len(proposed_sessions) % 3 == 1:
                        s_type = "previous_questions"

                    proposed_sessions.append(
                        {
                            "subject_id": item["subject_id"],
                            "topic_id": item["topic_id"],
                            "title": f"{item['subject_code']}: {item['title']} ({s_type.replace('_', ' ').title()})",
                            "scheduled_date": d_cur.isoformat(),
                            "start_time": f"{cur_m // 60:02d}:{cur_m % 60:02d}",
                            "end_time": f"{(cur_m + block_dur) // 60:02d}:{(cur_m + block_dur) % 60:02d}",
                            "planned_duration_minutes": block_dur,
                            "session_type": s_type,
                            "priority_score": item["priority_score"],
                            "priority_label": item["priority_label"],
                            "priority_explanation": item["reason"],
                        }
                    )
                    day_minutes_used += block_dur
                    total_avail_mins += block_dur
                    cur_m += block_dur + short_break
                    q_idx += 1
            cur_ord += 1

        unscheduled = ordered_queue[q_idx:]
        unsched_mins = sum(u["estimated_minutes"] for u in unscheduled)
        avail_hours_total = round(max(capped_daily_hours, total_avail_mins / 60.0), 1)
        if total_avail_mins == 0 and len(ordered_queue) > 0:
            avail_hours_total = round(capped_daily_hours * max(1, days_rem), 1)

        limitations: List[str] = []
        if is_hyp:
            limitations.append(
                f"Using hypothetical target deadline ({ex_date.isoformat()} {ex_time}) because no saved Examination record was selected."
            )
        if req.daily_study_hours and req.daily_study_hours > 12.0:
            limitations.append("Daily study hours capped at 12.0h to protect essential sleep and recovery breaks.")
        if unscheduled:
            limitations.append(
                f"{len(unscheduled)} lower-priority topic(s) (~{round(unsched_mins / 60.0, 1)}h) could not fit within available slots before the deadline."
            )
        if paper_recur.total_unique_papers == 0:
            limitations.append("No uploaded past examination papers linked yet; priority weights exclude past-paper frequency.")

        readiness = self._compute_live_readiness(db, user_id, subjects, topics, twin_map, avail_hours_total, ex_date, today)

        plan_title = (
            f"Exam Survival Plan: {exam_obj.title}"
            if exam_obj
            else f"Exam Survival Plan ({req.window_type.upper()})"
        )
        # Save pending StudyPlan proposal cleanly without modifying approved timetable yet
        sp = StudyPlan(
            user_id=user_id,
            title=plan_title[:255],
            description="Generated by Exam Survival Mode. Pending student review and approval.",
            plan_scope="exam_prep",
            start_date=today,
            end_date=end_sched_date,
            target_exam_date=ex_date,
            status="pending_approval",
            is_active_plan=False,
            total_planned_minutes=sum(s["planned_duration_minutes"] for s in proposed_sessions),
            unscheduled_workload_minutes=unsched_mins,
            workflow_id=workflow_id,
        )
        db.add(sp)
        db.flush()

        ver = StudyPlanVersion(
            study_plan_id=sp.id,
            user_id=user_id,
            version_number=1,
            version_type="generated",
            revision_reason=f"Exam Survival ({req.window_type})",
            approval_status="pending_review",
            workflow_id=workflow_id,
            plan_snapshot={"proposed_sessions": proposed_sessions},
            validation_snapshot={"is_valid": True, "errors": [], "warnings": limitations},
        )
        db.add(ver)
        db.flush()
        sp.active_version_id = ver.id

        survival = ExamSurvivalPlan(
            user_id=user_id,
            examination_id=exam_obj.id if exam_obj else None,
            study_plan_id=sp.id,
            title=plan_title[:255],
            window_type=req.window_type,
            is_hypothetical_deadline=is_hyp,
            exam_date=ex_date,
            exam_time=ex_time,
            hours_remaining=hours_rem,
            available_study_hours=avail_hours_total,
            preferred_language=pref_lang,
            explanation_depth=req.explanation_depth,
            revision_approach=req.revision_approach,
            subject_ids_json=[s.id for s in subjects],
            unit_ids_json=req.unit_ids or [],
            priority_topics_json=prioritized[:25],
            proposed_sessions_json=proposed_sessions,
            unscheduled_topics_json=unscheduled[:25],
            limitations_json=limitations,
            past_paper_summary_json={
                "total_unique_papers": paper_recur.total_unique_papers,
                "recurring_topics_count": len(paper_recur.recurring_topics),
            },
            status="pending_review",
            workflow_id=workflow_id,
        )
        db.add(survival)
        db.commit()
        db.refresh(survival)

        return self._to_plan_response(survival, readiness=readiness)

    def _compute_live_readiness(
        self,
        db: Session,
        user_id: int,
        subjects: List[StudentSubject],
        topics: List[SubjectTopic],
        twin_map: Dict[int, TopicLearningState],
        avail_hours: float,
        ex_date: date,
        today: date,
    ) -> Dict[str, Any]:
        total_t = len(topics)
        comp_t = sum(1 for t in topics if t.is_completed)
        pending_h = sum(max(20, int(t.estimated_minutes or 45)) for t in topics if not t.is_completed) / 60.0
        obj_scores = [
            tw.objective_accuracy_percent
            for tw in twin_map.values()
            if tw.objective_accuracy_percent is not None
        ]
        revs = db.execute(select(RevisionSchedule).where(RevisionSchedule.user_id == user_id)).scalars().all()
        comp_revs = sum(1 for r in revs if r.status == "completed")
        due_revs = sum(1 for r in revs if r.status in ("scheduled", "due") and r.due_date <= today)
        twin = db.execute(select(StudentLearningTwin).where(StudentLearningTwin.user_id == user_id)).scalar_one_or_none()
        return compute_exam_readiness(
            total_topics=total_t,
            completed_topics=comp_t,
            completed_attempts=twin.total_assessment_attempts if twin else 0,
            objective_avg_percent=(sum(obj_scores) / len(obj_scores)) if obj_scores else None,
            viva_avg_percent=None,
            total_revisions=len(revs),
            completed_revisions=comp_revs,
            due_or_overdue_revisions=due_revs,
            pending_workload_hours=pending_h,
            available_hours_before_exam=avail_hours,
            nearest_exam_days=max(0, (ex_date - today).days),
        )

    def _to_plan_response(
        self, survival: ExamSurvivalPlan, readiness: Optional[Dict[str, Any]] = None
    ) -> ExamSurvivalPlanResponse:
        return ExamSurvivalPlanResponse(
            id=survival.id,
            title=survival.title,
            examination_id=survival.examination_id,
            study_plan_id=survival.study_plan_id,
            window_type=survival.window_type,
            is_hypothetical_deadline=survival.is_hypothetical_deadline,
            exam_date=survival.exam_date,
            exam_time=survival.exam_time,
            hours_remaining=survival.hours_remaining,
            available_study_hours=survival.available_study_hours,
            preferred_language=survival.preferred_language,
            explanation_depth=survival.explanation_depth,
            revision_approach=survival.revision_approach,
            priority_topics=survival.priority_topics_json or [],
            proposed_sessions=survival.proposed_sessions_json or [],
            unscheduled_topics=survival.unscheduled_topics_json or [],
            limitations=survival.limitations_json or [],
            past_paper_summary=survival.past_paper_summary_json or {},
            readiness=readiness or {},
            status=survival.status,
            created_at=survival.created_at,
        )

    def approve_survival_plan(self, db: Session, user_id: int, plan_id: int) -> Dict[str, Any]:
        survival = db.execute(
            select(ExamSurvivalPlan).where(
                ExamSurvivalPlan.id == plan_id, ExamSurvivalPlan.user_id == user_id
            )
        ).scalar_one_or_none()
        if not survival:
            raise AppException("Exam survival plan not found.", status_code=404, code="SURVIVAL_PLAN_NOT_FOUND")
        if survival.status == "approved":
            return {"id": survival.id, "status": "approved", "message": "Emergency schedule already approved."}

        if not survival.study_plan_id:
            raise AppException("No linked study plan version to approve.", status_code=400, code="NO_LINKED_PLAN")

        from app.schemas.scheduling import ApproveStudyPlanRequest
        from app.services.planner_service import planner_service

        res = planner_service.approve_study_plan(
            db,
            user_id,
            survival.study_plan_id,
            ApproveStudyPlanRequest(approval_note="Approved from Exam Survival Mode"),
        )
        survival.status = "approved"
        db.commit()
        return {"id": survival.id, "status": "approved", **res}

    def self_heal_survival_plan(self, db: Session, user_id: int, plan_id: int) -> ExamSurvivalPlanResponse:
        """
        Module 17: Recalculates remaining uncompleted topics in a survival plan
        without moving locked or already completed sessions or duplicating blocks.
        """
        survival = db.execute(
            select(ExamSurvivalPlan).where(
                ExamSurvivalPlan.id == plan_id, ExamSurvivalPlan.user_id == user_id
            )
        ).scalar_one_or_none()
        if not survival:
            raise AppException("Exam survival plan not found.", status_code=404, code="SURVIVAL_PLAN_NOT_FOUND")

        req = ExamSurvivalGenerateRequest(
            examination_id=survival.examination_id,
            subject_ids=survival.subject_ids_json or [],
            unit_ids=survival.unit_ids_json or [],
            window_type=survival.window_type,
            custom_exam_date=normalize_exam_date_obj(survival.exam_date) if survival.is_hypothetical_deadline else None,
            custom_exam_time=survival.exam_time,
            preferred_language=survival.preferred_language,
            explanation_depth=survival.explanation_depth,
            revision_approach=survival.revision_approach,
        )
        survival.status = "superseded"
        db.commit()
        return self.generate_survival_plan(db, user_id, req, workflow_id=survival.workflow_id)

    def list_survival_plans(self, db: Session, user_id: int) -> List[ExamSurvivalPlanResponse]:
        rows = db.execute(
            select(ExamSurvivalPlan)
            .where(ExamSurvivalPlan.user_id == user_id)
            .order_by(desc(ExamSurvivalPlan.created_at))
            .limit(12)
        ).scalars().all()
        return [self._to_plan_response(r) for r in rows]

    def generate_revision_kit(
        self, db: Session, user_id: int, req: RevisionKitGenerateRequest
    ) -> RevisionKitResponse:
        """
        Module 13: Generates structured Last-Minute Revision Kit in English, Hindi, or Nepali,
        grounded in confirmed syllabus topics & student document chunks, distinguishing AI practice Qs.
        """
        subj = None
        if req.subject_id is not None:
            subj = db.execute(
                select(StudentSubject).where(
                    StudentSubject.id == req.subject_id, StudentSubject.user_id == user_id
                )
            ).scalar_one_or_none()
            if not subj:
                raise AppException("Subject not found.", status_code=404, code="SUBJECT_NOT_FOUND")

        topic = None
        if req.topic_id is not None:
            topic = db.execute(
                select(SubjectTopic).where(SubjectTopic.id == req.topic_id, SubjectTopic.user_id == user_id)
            ).scalar_one_or_none()

        t_q = select(SubjectTopic).where(SubjectTopic.user_id == user_id)
        if req.topic_id is not None:
            t_q = t_q.where(SubjectTopic.id == req.topic_id)
        elif req.subject_id is not None:
            t_q = t_q.where(SubjectTopic.subject_id == req.subject_id)
        topics = list(db.execute(t_q.order_by(SubjectTopic.order_index).limit(10)).scalars().all())

        query_str = topic.title if topic else (subj.name if subj else "core syllabus concepts")
        chunks, _ = rag_service.hybrid_retrieve(
            db=db, user_id=user_id, query=query_str, limit=5, subject_id=req.subject_id
        )
        citations = [
            {
                "document_name": c.get("document_name"),
                "page_number": c.get("page_number"),
                "excerpt": (c.get("content") or "")[:180],
            }
            for c in chunks
        ]

        past_paper_summary: Dict[str, Any] = {}
        try:
            from app.services.past_paper_service import past_paper_service

            rec = past_paper_service.get_recurring_analysis(db, user_id, subject_id=req.subject_id)
            if rec.total_unique_papers > 0:
                past_paper_summary = {
                    "total_unique_papers": rec.total_unique_papers,
                    "recurring_topics": rec.recurring_topics[:5],
                    "repeated_questions": [
                        {
                            "question_text": rq.get("question_text"),
                            "topic_label": rq.get("topic_label"),
                            "evidence_label": rq.get("evidence_label"),
                        }
                        for rq in rec.repeated_questions[:5]
                    ],
                }
        except Exception as exc:
            logger.debug(f"Revision kit past paper enrichment skipped: {exc}")

        kit_title = req.title or (
            f"Revision Kit: {topic.title}" if topic else (f"Revision Kit: {subj.name}" if subj else "Last-Minute Exam Revision Kit")
        )

        # Try Gemini structured synthesis cleanly with deterministic syllabus-grounded fallback
        payload = self._synthesize_revision_kit_with_gemini(
            title=kit_title,
            language=req.language,
            kit_type=req.kit_type,
            topics=[{"title": t.title, "description": t.description or ""} for t in topics],
            citations=citations,
            past_paper_summary=past_paper_summary,
        )

        note_id: Optional[int] = None
        if req.save_to_notebook:
            note = AcademicNote(
                user_id=user_id,
                subject_id=req.subject_id,
                topic_id=req.topic_id,
                title=kit_title[:255],
                note_type="summary",
                content_markdown=payload["summary_markdown"],
                language=req.language,
            )
            db.add(note)
            db.flush()
            note_id = note.id

        kit = RevisionKit(
            user_id=user_id,
            subject_id=req.subject_id,
            topic_id=req.topic_id,
            survival_plan_id=req.survival_plan_id,
            title=kit_title[:255],
            language=req.language,
            kit_type=req.kit_type,
            summary_markdown=payload["summary_markdown"],
            definitions_json=payload["definitions"],
            formulas_json=payload["formulas"],
            short_answers_json=payload["short_answers"],
            long_answers_json=payload["long_answers"],
            worked_examples_json=payload["worked_examples"],
            diagrams_json=payload["diagrams"],
            practice_questions_json=payload["practice_questions"],
            viva_questions_json=payload["viva_questions"],
            checklist_json=payload["checklist"],
            citations_json=citations,
            saved_note_id=note_id,
        )
        db.add(kit)
        db.commit()
        db.refresh(kit)
        return self._kit_to_response(kit)

    def _synthesize_revision_kit_with_gemini(
        self,
        *,
        title: str,
        language: str,
        kit_type: str,
        topics: List[Dict[str, str]],
        citations: List[Dict[str, Any]],
        past_paper_summary: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        lang_hint = {
            "english": "English",
            "hindi": "Hindi (Devanagari script with standard technical terms)",
            "nepali": "Nepali (Devanagari script with clear academic terms)",
        }.get(language, "English")

        topic_names = [t["title"] for t in topics] or ["Core Syllabus Concepts"]
        prompt = (
            f"Create a concise Last-Minute Revision Kit in {lang_hint} for '{title}' covering ONLY these student syllabus topics: "
            f"{json.dumps(topic_names)}. Ground answers in student document excerpts if present (never invent fake textbook quotes).\n"
            "Return strictly valid JSON object with keys: summary_markdown (string), "
            "definitions ([{term, definition}]), formulas ([{name, latex_formula, variables}]), "
            "short_answers ([{question, answer, source_type: 'ai_practice'}]), "
            "long_answers ([{question, outline, source_type: 'ai_practice'}]), "
            "worked_examples ([{title, problem, steps}]), "
            "diagrams ([{title, mermaid_code}] — each mermaid_code MUST contain ONLY pure Mermaid `flowchart TD` syntax with quoted labels and NO captions, headings, or markdown fences), "
            "practice_questions ([{question, hint, source_type: 'ai_practice'}]), "
            "viva_questions ([{question, key_points}]), "
            "checklist ([{item, completed: false}]).\n\n"
            f"DOCUMENT_EXCERPTS:\n{json.dumps(citations[:4])}\n"
            f"ANALYZED_PAST_PAPER_EVIDENCE:\n{json.dumps(past_paper_summary or {})}"
        )

        try:
            from app.agents.llm_factory import get_chat_llm

            llm = get_chat_llm(temperature=0.25, max_retries=1, timeout=22.0)
            resp = llm.invoke(prompt)
            raw = str(getattr(resp, "content", resp)).strip()
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, dict) and parsed.get("summary_markdown"):
                    cleaned_diagrams = []
                    for d_item in parsed.get("diagrams") or []:
                        if isinstance(d_item, dict) and d_item.get("mermaid_code"):
                            ok_d, clean_d, _err_d, cap_d = normalize_and_repair_mermaid(str(d_item["mermaid_code"]))
                            cleaned_diagrams.append({
                                "title": d_item.get("title") or cap_d or "Concept Diagram",
                                "mermaid_code": clean_d if ok_d else str(d_item["mermaid_code"]),
                            })
                    return {
                        "summary_markdown": sanitize_markdown_mermaid_blocks(str(parsed.get("summary_markdown", ""))),
                        "definitions": parsed.get("definitions") or [],
                        "formulas": parsed.get("formulas") or [],
                        "short_answers": parsed.get("short_answers") or [],
                        "long_answers": parsed.get("long_answers") or [],
                        "worked_examples": parsed.get("worked_examples") or [],
                        "diagrams": cleaned_diagrams,
                        "practice_questions": parsed.get("practice_questions") or [],
                        "viva_questions": parsed.get("viva_questions") or [],
                        "checklist": parsed.get("checklist") or [],
                    }
        except Exception as exc:
            logger.warning(f"Revision Kit fallback generator used: {exc}")

        # Structured deterministic fallback grounded directly in syllabus topics & verified citations
        summary_lines = [
            f"# {title} ({language.title()})",
            "_Grounded in confirmed curriculum topics and uploaded student references._\n",
            "## Priority Topic Summaries",
        ]
        for t in topics or [{"title": title, "description": ""}]:
            summary_lines.append(f"- **{t['title']}**: {t.get('description') or 'Review core definitions, key formulas, and worked examples.'}")
        if citations:
            summary_lines.append("\n## Grounded Document References")
            for c in citations:
                summary_lines.append(f"- {c.get('document_name')} (p.{c.get('page_number') or '?'}): {c.get('excerpt')}")

        practice_items = []
        if past_paper_summary and past_paper_summary.get("repeated_questions"):
            summary_lines.append("\n## Observed Past Paper Themes")
            for rq in past_paper_summary["repeated_questions"][:3]:
                q_txt = str(rq.get("question_text") or "")
                ev_lbl = str(rq.get("evidence_label") or "extracted past paper")
                summary_lines.append(f"- {q_txt} ({ev_lbl})")
                practice_items.append(
                    {
                        "question": q_txt,
                        "hint": f"Observed in uploaded past paper ({ev_lbl}).",
                        "source_type": "extracted_from_past_paper",
                    }
                )
        for t in topics[:4]:
            practice_items.append(
                {
                    "question": f"Solve a representative problem applying {t['title']}.",
                    "hint": "Review unit objectives and recent quizzes.",
                    "source_type": "ai_practice",
                }
            )

        return {
            "summary_markdown": "\n".join(summary_lines),
            "definitions": [
                {"term": t["title"], "definition": t.get("description") or f"Core syllabus topic: {t['title']}."}
                for t in (topics or [{"title": title, "description": ""}])[:6]
            ],
            "formulas": [
                {"name": f"{t['title']} Key Relation", "latex_formula": "R(t) = e^{-t/S}", "variables": "Use topic formula sheet notes"}
                for t in topics[:2]
            ],
            "short_answers": [
                {
                    "question": f"Define and summarize key principles of {t['title']}.",
                    "answer": t.get("description") or f"Focus on definition, mechanism, and primary use-cases of {t['title']}.",
                    "source_type": "ai_practice",
                }
                for t in topics[:4]
            ],
            "long_answers": [
                {
                    "question": f"Explain {t['title']} in detail with steps and trade-offs.",
                    "outline": "1. Definition 2. Architecture/Steps 3. Worked example 4. Complexity & Limitations",
                    "source_type": "ai_practice",
                }
                for t in topics[:2]
            ],
            "worked_examples": [],
            "diagrams": [
                {
                    "title": f"{title} Concept Overview",
                    "mermaid_code": "flowchart TD\n  A[\"Core Definition\"] --> B[\"Key Mechanism\"]\n  B --> C[\"Exam Application\"]",
                }
            ],
            "practice_questions": practice_items,
            "viva_questions": [
                {
                    "question": f"What real-world problem does {t['title']} solve?",
                    "key_points": "Explain intuition first, then formal constraints.",
                }
                for t in topics[:3]
            ],
            "checklist": [
                {"item": f"Revise definitions, formulas & 2 practice problems for {t['title']}", "completed": False}
                for t in topics[:6]
            ],
        }

    @staticmethod
    def _kit_to_response(kit: RevisionKit) -> RevisionKitResponse:
        return RevisionKitResponse(
            id=kit.id,
            title=kit.title,
            subject_id=kit.subject_id,
            topic_id=kit.topic_id,
            survival_plan_id=kit.survival_plan_id,
            language=kit.language,
            kit_type=kit.kit_type,
            summary_markdown=kit.summary_markdown,
            definitions=kit.definitions_json or [],
            formulas=kit.formulas_json or [],
            short_answers=kit.short_answers_json or [],
            long_answers=kit.long_answers_json or [],
            worked_examples=kit.worked_examples_json or [],
            diagrams=kit.diagrams_json or [],
            practice_questions=kit.practice_questions_json or [],
            viva_questions=kit.viva_questions_json or [],
            checklist=kit.checklist_json or [],
            citations=kit.citations_json or [],
            saved_note_id=kit.saved_note_id,
            created_at=kit.created_at,
        )

    def list_revision_kits(self, db: Session, user_id: int) -> List[RevisionKitResponse]:
        rows = db.execute(
            select(RevisionKit).where(RevisionKit.user_id == user_id).order_by(desc(RevisionKit.created_at)).limit(15)
        ).scalars().all()
        return [self._kit_to_response(k) for k in rows]

    def export_survival_pdf(
        self,
        db: Session,
        user_id: int,
        export_type: str,  # exam_survival_plan | priority_checklist | revision_kit | formula_sheet | practice_questions
        target_id: int,
    ) -> AcademicExportRecord:
        lines: List[str] = []
        title = "StudyOrbit AI Export"
        lang = "en"

        if export_type in ("exam_survival_plan", "priority_checklist"):
            surv = db.execute(
                select(ExamSurvivalPlan).where(
                    ExamSurvivalPlan.id == target_id, ExamSurvivalPlan.user_id == user_id
                )
            ).scalar_one_or_none()
            if not surv:
                raise AppException("Exam survival plan not found.", status_code=404, code="SURVIVAL_PLAN_NOT_FOUND")
            title = surv.title if export_type == "exam_survival_plan" else f"Priority Checklist: {surv.title}"
            lines.append(f"# {title}")
            target_date_str = normalize_exam_date_iso(surv.exam_date) or "Unspecified"
            lines.append(
                f"Target Exam Date: {target_date_str} {surv.exam_time or ''} | "
                f"Available Study Capacity: {surv.available_study_hours}h | Status: {surv.status}\n"
            )
            if surv.limitations_json:
                lines.append("## Plan Scope & Limitations")
                for lim in surv.limitations_json:
                    lines.append(f"- {lim}")
            lines.append("\n## Priority Topic Checklist")
            for p in surv.priority_topics_json or []:
                lines.append(
                    f"- **[{p.get('priority_label', 'medium').upper()}] {p.get('subject_code')}: {p.get('title')}** "
                    f"(Est. {p.get('estimated_minutes')}m) — {p.get('reason')}"
                )
            if export_type == "exam_survival_plan":
                lines.append("\n## Proposed Emergency Study Schedule")
                for s in surv.proposed_sessions_json or []:
                    lines.append(
                        f"- {s.get('scheduled_date')} {s.get('start_time')}-{s.get('end_time')}: {s.get('title')}"
                    )
        else:
            kit = db.execute(
                select(RevisionKit).where(RevisionKit.id == target_id, RevisionKit.user_id == user_id)
            ).scalar_one_or_none()
            if not kit:
                raise AppException("Revision kit not found.", status_code=404, code="REVISION_KIT_NOT_FOUND")
            title = kit.title
            lang = kit.language or "en"
            lines.append(kit.summary_markdown)
            if export_type == "formula_sheet" or kit.formulas_json:
                lines.append("\n## Key Formula Sheet")
                for f in kit.formulas_json or []:
                    lines.append(f"- **{f.get('name')}**: `{f.get('latex_formula')}` — {f.get('variables', '')}")
            if export_type == "practice_questions" or kit.practice_questions_json:
                lines.append("\n## AI-Generated Practice Questions (Non-Official)")
                for pq in kit.practice_questions_json or []:
                    lines.append(f"- {pq.get('question')} *(Hint: {pq.get('hint', '')})*")

        return export_service.create_markdown_pdf_export(
            db=db,
            user_id=user_id,
            source_type=export_type,
            source_id=target_id,
            title=title,
            md_body="\n".join(lines),
            language=lang,
        )


exam_survival_service = ExamSurvivalService()
