"""
Self-Healing Study Scheduling Service for StudyOrbit AI Phase 6.

Automatically detects overdue/missed sessions using student timezone wall-clock,
identifies sessions invalidated by availability or examination changes, computes
conflict-free replacement slots while preserving completed and locked sessions,
validates the revised timetable deterministically, and manages student approval
or low-impact opt-in application inside atomic PostgreSQL transactions.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.plan_validator_agent import plan_validator_agent
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.scheduling import (
    Examination,
    Notification,
    PlanValidationResult,
    ReschedulingProposal,
    StudyPlanVersion,
    StudySession,
    StudySessionActivity,
)
from app.models.study_plan import StudyPlan
from app.schemas.scheduling import minutes_to_hhmm, parse_hhmm_to_minutes
from app.services.availability_service import availability_service
from app.services.prioritization_service import prioritization_service

logger = get_logger("studyorbit.services.self_healing")


class SelfHealingService:
    """Handles missed session detection, self-healing proposal synthesis, and atomic approval."""

    def detect_missed_sessions(self, db: Session, user_id: int) -> List[StudySession]:
        """
        Inspects active scheduled/in_progress sessions against the student's current
        local date and time. Transitions overdue unfinished sessions to 'missed'.
        """
        setting = availability_service.get_or_create_settings(db, user_id)
        now_local = availability_service.get_student_now(setting)
        today_local = now_local.date()
        now_mins = now_local.hour * 60 + now_local.minute

        candidates = list(
            db.execute(
                select(StudySession).where(
                    StudySession.user_id == user_id,
                    StudySession.status.in_(["scheduled", "in_progress"]),
                    StudySession.scheduled_date <= today_local,
                )
            )
            .scalars()
            .all()
        )

        newly_missed: List[StudySession] = []
        for s in candidates:
            end_mins = parse_hhmm_to_minutes(s.end_time)
            is_overdue = (s.scheduled_date < today_local) or (
                s.scheduled_date == today_local and end_mins <= now_mins
            )
            if is_overdue:
                s.status = "missed"
                db.add(
                    StudySessionActivity(
                        session_id=s.id,
                        user_id=user_id,
                        event_type="missed",
                        recorded_minutes=s.actual_duration_minutes,
                        details={
                            "detected_at_local": now_local.isoformat(),
                            "scheduled_date": s.scheduled_date.isoformat(),
                            "scheduled_window": f"{s.start_time}-{s.end_time}",
                        },
                    )
                )
                newly_missed.append(s)

        if newly_missed:
            db.commit()
            for m in newly_missed:
                db.refresh(m)
        return newly_missed

    def find_sessions_conflicting_with_availability(
        self, db: Session, user_id: int
    ) -> List[StudySession]:
        """
        Finds future unlocked scheduled sessions that conflict with updated availability,
        rest days, holidays, or commitments. Completed & locked sessions are NEVER touched.
        """
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)
        future_unlocked = list(
            db.execute(
                select(StudySession).where(
                    StudySession.user_id == user_id,
                    StudySession.status == "scheduled",
                    StudySession.is_locked.is_(False),
                    StudySession.scheduled_date >= today,
                )
            )
            .scalars()
            .all()
        )
        if not future_unlocked:
            return []

        max_d = max(s.scheduled_date for s in future_unlocked)
        slot_map = availability_service.compute_free_slots_for_date_range(
            db=db,
            user_id=user_id,
            start_date=today,
            end_date=max_d,
            include_locked_sessions=False,
        )

        conflicted: List[StudySession] = []
        for s in future_unlocked:
            day_info = slot_map.get(s.scheduled_date, {})
            free_ivs = day_info.get("free_intervals", [])
            s_min = parse_hhmm_to_minutes(s.start_time)
            e_min = parse_hhmm_to_minutes(s.end_time)
            if not any(s_min >= iv[0] and e_min <= iv[1] for iv in free_ivs):
                conflicted.append(s)
        return conflicted

    def generate_rescheduling_proposal(
        self,
        db: Session,
        user_id: int,
        trigger_reason: str = "manual_request",
        affected_session_ids: Optional[List[int]] = None,
        horizon_days: int = 14,
    ) -> ReschedulingProposal:
        """
        Constructs a deterministic self-healing rescheduling proposal:
        1. Detects newly missed sessions first.
        2. Collects target incomplete/missed/conflicted sessions (never completed or locked).
        3. Prevents duplicate rescheduling if a session was already moved cleanly.
        4. Finds valid future free slots respecting breaks, daily limits, exams & prerequisites.
        5. Runs deterministic validator on the resulting schedule.
        6. Stores proposal for student approval (or auto-applies only if low-impact opt-in is enabled).
        """
        self.detect_missed_sessions(db, user_id)
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)

        # Check already-replaced missed session IDs to prevent duplicate rescheduling
        existing_replacements = {
            r[0]
            for r in db.execute(
                select(StudySession.rescheduled_from_session_id).where(
                    StudySession.user_id == user_id,
                    StudySession.rescheduled_from_session_id.is_not(None),
                    StudySession.status.in_(["scheduled", "in_progress", "completed"]),
                )
            ).all()
        }

        if affected_session_ids:
            targets = list(
                db.execute(
                    select(StudySession).where(
                        StudySession.user_id == user_id,
                        StudySession.id.in_(affected_session_ids),
                    )
                )
                .scalars()
                .all()
            )
            # Filter out completed or locked sessions — never move completed or locked sessions!
            targets = [
                t for t in targets
                if t.status not in ("completed", "rescheduled", "cancelled")
                and not t.is_locked
                and t.id not in existing_replacements
            ]
        else:
            missed = list(
                db.execute(
                    select(StudySession).where(
                        StudySession.user_id == user_id,
                        StudySession.status == "missed",
                    )
                )
                .scalars()
                .all()
            )
            missed = [m for m in missed if m.id not in existing_replacements]
            conflicted = self.find_sessions_conflicting_with_availability(db, user_id)

            by_id = {m.id: m for m in missed}
            for c in conflicted:
                if c.id not in existing_replacements:
                    by_id[c.id] = c
            targets = list(by_id.values())

        if not targets:
            raise AppException(
                message="No missed, overdue, or availability-conflicted unlocked sessions require rescheduling.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="NO_RESCHEDULE_NEEDED",
            )

        # Expire older pending proposals that overlap same target sessions
        old_pending = db.execute(
            select(ReschedulingProposal).where(
                ReschedulingProposal.user_id == user_id,
                ReschedulingProposal.status == "pending",
            )
        ).scalars().all()
        target_id_set = {t.id for t in targets}
        for op_prop in old_pending:
            if set(op_prop.affected_session_ids or []).intersection(target_id_set):
                op_prop.status = "expired"
                op_prop.resolved_at = datetime.now(timezone.utc)

        # Sort targets by priority_score descending, then original date
        targets.sort(key=lambda s: (-float(s.priority_score), s.scheduled_date, s.start_time))

        range_start = today
        range_end = today + timedelta(days=horizon_days)

        # Compute free slots excluding the target future unlocked sessions being moved
        slot_map = availability_service.compute_free_slots_for_date_range(
            db=db,
            user_id=user_id,
            start_date=range_start,
            end_date=range_end,
            include_locked_sessions=True,
            exclude_session_ids=[t.id for t in targets],
        )

        days = sorted(slot_map.keys())
        free_ivs: Dict[date, List[List[int]]] = {
            d: [[iv[0], iv[1]] for iv in slot_map[d]["free_intervals"]]
            for d in days
        }
        rem_cap: Dict[date, int] = {d: int(slot_map[d]["max_minutes"]) for d in days}
        short_break = int(setting.short_break_minutes)

        # Exam deadlines for subject cap
        exams = db.execute(
            select(Examination).where(Examination.user_id == user_id, Examination.is_completed.is_(False))
        ).scalars().all()
        earliest_exam_by_subj: Dict[int, date] = {}
        for ex in exams:
            if ex.exam_date:
                prev = earliest_exam_by_subj.get(ex.subject_id)
                if prev is None or ex.exam_date < prev:
                    earliest_exam_by_subj[ex.subject_id] = ex.exam_date

        proposed_changes: List[Dict[str, Any]] = []
        unscheduled_workload: List[Dict[str, Any]] = []
        simulated_new_sessions: List[Dict[str, Any]] = []

        for t in targets:
            needed_mins = max(15, int(t.planned_duration_minutes - t.actual_duration_minutes))
            deadline = earliest_exam_by_subj.get(t.subject_id) if t.subject_id else None
            placed = False

            for d in days:
                if deadline and d > deadline:
                    break
                if rem_cap[d] < min(needed_mins, 20):
                    continue
                alloc_mins = min(needed_mins, rem_cap[d])
                ivs = free_ivs[d]
                for idx, iv in enumerate(ivs):
                    if iv[1] - iv[0] >= alloc_mins:
                        s_min = iv[0]
                        e_min = s_min + alloc_mins
                        new_ivs = []
                        if iv[1] - (e_min + short_break) >= 15:
                            new_ivs.append([e_min + short_break, iv[1]])
                        free_ivs[d] = ivs[:idx] + new_ivs + ivs[idx + 1:]
                        rem_cap[d] -= alloc_mins

                        new_s_str = minutes_to_hhmm(s_min)
                        new_e_str = minutes_to_hhmm(e_min)
                        reason_text = (
                            f"Recovered from missed session on {t.scheduled_date}"
                            if t.status == "missed"
                            else f"Moved from conflicted slot on {t.scheduled_date}"
                        )
                        proposed_changes.append({
                            "action": "reschedule",
                            "original_session_id": t.id,
                            "title": t.title,
                            "subject_id": t.subject_id,
                            "topic_id": t.topic_id,
                            "original_date": t.scheduled_date.isoformat(),
                            "original_time": f"{t.start_time}-{t.end_time}",
                            "new_date": d.isoformat(),
                            "new_start_time": new_s_str,
                            "new_end_time": new_e_str,
                            "duration_minutes": alloc_mins,
                            "reason": reason_text,
                        })
                        simulated_new_sessions.append({
                            "subject_id": t.subject_id,
                            "topic_id": t.topic_id,
                            "title": t.title,
                            "scheduled_date": d.isoformat(),
                            "start_time": new_s_str,
                            "end_time": new_e_str,
                            "session_type": t.session_type,
                        })
                        placed = True
                        break
                if placed:
                    break

            if not placed:
                unscheduled_workload.append({
                    "original_session_id": t.id,
                    "title": t.title,
                    "planned_duration_minutes": needed_mins,
                    "reason": (
                        f"No free availability slot before exam deadline ({deadline})"
                        if deadline
                        else f"No conflict-free slot available within next {horizon_days} days"
                    ),
                })

        # Validate the simulated replacement sessions deterministically
        validation_summary = plan_validator_agent.validate_phase6_timetable(
            db=db,
            user_id=user_id,
            sessions=simulated_new_sessions,
            unscheduled_workload=unscheduled_workload,
            exclude_existing_session_ids=[t.id for t in targets],
        )

        # Classify impact level
        if len(proposed_changes) <= 2 and not unscheduled_workload and validation_summary["is_valid"]:
            impact_level = "low"
        elif unscheduled_workload or len(proposed_changes) > 4:
            impact_level = "high"
        else:
            impact_level = "medium"

        explanation_parts = [
            f"Self-Healing Engine analyzed {len(targets)} affected session(s) due to '{trigger_reason.replace('_', ' ')}'.",
            f"Found conflict-free replacement slots for {len(proposed_changes)} session(s) while preserving all completed and locked sessions.",
        ]
        if unscheduled_workload:
            explanation_parts.append(
                f"Conflict Notice: {len(unscheduled_workload)} session(s) could not be fitted without exceeding daily study capacity or exam deadlines."
            )

        active_plan = db.execute(
            select(StudyPlan).where(
                StudyPlan.user_id == user_id,
                StudyPlan.is_active_plan.is_(True),
            )
        ).scalars().first()

        proposal = ReschedulingProposal(
            user_id=user_id,
            study_plan_id=active_plan.id if active_plan else None,
            trigger_reason=trigger_reason,
            affected_session_ids=[t.id for t in targets],
            proposed_changes=proposed_changes,
            unscheduled_workload=unscheduled_workload,
            validation_summary=validation_summary,
            explanation=" ".join(explanation_parts),
            impact_level=impact_level,
            status="pending",
        )
        db.add(proposal)
        db.commit()
        db.refresh(proposal)

        # Optional student-enabled automatic application ONLY for low-impact valid proposals
        if (
            setting.auto_apply_low_impact_reschedules
            and impact_level == "low"
            and validation_summary.get("is_valid", False)
            and len(proposed_changes) > 0
        ):
            return self.approve_proposal(db, user_id, proposal.id)

        return proposal

    def approve_proposal(self, db: Session, user_id: int, proposal_id: int) -> ReschedulingProposal:
        """
        Applies a validated rescheduling proposal inside an atomic transaction,
        creating a new StudyPlanVersion while strictly preserving completed & locked sessions.
        """
        proposal = db.execute(
            select(ReschedulingProposal).where(
                ReschedulingProposal.id == proposal_id,
                ReschedulingProposal.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not proposal:
            raise AppException(
                message="Rescheduling proposal not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="PROPOSAL_NOT_FOUND",
            )
        if proposal.status != "pending":
            raise AppException(
                message=f"Proposal has already been resolved (status={proposal.status}).",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PROPOSAL_ALREADY_RESOLVED",
            )
        if not proposal.proposed_changes:
            raise AppException(
                message="Proposal contains no executable replacement slots due to capacity conflicts.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="NO_FEASIBLE_REPLACEMENTS",
            )
        if not proposal.validation_summary.get("is_valid", False):
            raise AppException(
                message="Cannot apply invalid rescheduling proposal.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_PROPOSAL",
            )

        now_utc = datetime.now(timezone.utc)
        created_version_id: Optional[int] = None

        # Execute atomically inside transaction
        for ch in proposal.proposed_changes:
            orig_id = ch["original_session_id"]
            orig = db.execute(
                select(StudySession).where(
                    StudySession.id == orig_id,
                    StudySession.user_id == user_id,
                )
            ).scalar_one_or_none()
            if not orig or orig.status == "completed" or orig.is_locked:
                continue

            # Guard against duplicate replacements
            dup = db.execute(
                select(StudySession).where(
                    StudySession.user_id == user_id,
                    StudySession.rescheduled_from_session_id == orig.id,
                    StudySession.status.in_(["scheduled", "in_progress", "completed"]),
                )
            ).scalar_one_or_none()
            if dup:
                continue

            orig.status = "rescheduled"
            new_date_obj = date.fromisoformat(ch["new_date"])
            new_sess = StudySession(
                user_id=user_id,
                study_plan_id=orig.study_plan_id,
                version_id=orig.version_id,
                subject_id=orig.subject_id,
                unit_id=orig.unit_id,
                topic_id=orig.topic_id,
                title=orig.title,
                learning_objective=orig.learning_objective,
                scheduled_date=new_date_obj,
                start_time=ch["new_start_time"],
                end_time=ch["new_end_time"],
                planned_duration_minutes=ch["duration_minutes"],
                actual_duration_minutes=0,
                session_type=orig.session_type,
                priority_score=orig.priority_score,
                priority_label=orig.priority_label,
                priority_explanation=f"Self-healed: {ch.get('reason', 'Rescheduled')}",
                priority_source_breakdown=orig.priority_source_breakdown,
                status="scheduled",
                is_locked=False,
                is_agent_generated=True,
                notes=orig.notes,
                rescheduled_from_session_id=orig.id,
            )
            db.add(new_sess)
            db.flush()

            db.add(
                StudySessionActivity(
                    session_id=orig.id,
                    user_id=user_id,
                    event_type="rescheduled",
                    recorded_minutes=orig.actual_duration_minutes,
                    details={
                        "proposal_id": proposal.id,
                        "replacement_session_id": new_sess.id,
                        "new_date": ch["new_date"],
                        "new_window": f"{ch['new_start_time']}-{ch['new_end_time']}",
                    },
                )
            )

        # Create revised version snapshot if linked to a study plan
        if proposal.study_plan_id:
            plan = db.get(StudyPlan, proposal.study_plan_id)
            if plan:
                latest_v = db.execute(
                    select(StudyPlanVersion)
                    .where(StudyPlanVersion.study_plan_id == plan.id)
                    .order_by(StudyPlanVersion.version_number.desc())
                ).scalars().first()
                next_ver_num = (latest_v.version_number + 1) if latest_v else 1
                revised_ver = StudyPlanVersion(
                    study_plan_id=plan.id,
                    user_id=user_id,
                    version_number=next_ver_num,
                    version_type="revised",
                    revision_reason=f"Self-Healing Reschedule ({proposal.trigger_reason}): {proposal.explanation}",
                    approval_status="approved",
                    approved_at=now_utc,
                    previous_version_id=latest_v.id if latest_v else None,
                    plan_snapshot={"proposed_changes": proposal.proposed_changes},
                    validation_snapshot=proposal.validation_summary,
                    changed_sessions_summary=proposal.proposed_changes,
                )
                db.add(revised_ver)
                db.flush()
                plan.active_version_id = revised_ver.id
                created_version_id = revised_ver.id

        proposal.status = "approved"
        proposal.applied_version_id = created_version_id
        proposal.resolved_at = now_utc

        db.commit()
        db.refresh(proposal)
        return proposal

    def reject_proposal(self, db: Session, user_id: int, proposal_id: int) -> ReschedulingProposal:
        proposal = db.execute(
            select(ReschedulingProposal).where(
                ReschedulingProposal.id == proposal_id,
                ReschedulingProposal.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not proposal:
            raise AppException(
                message="Rescheduling proposal not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="PROPOSAL_NOT_FOUND",
            )
        if proposal.status != "pending":
            raise AppException(
                message="Proposal has already been resolved.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PROPOSAL_ALREADY_RESOLVED",
            )
        proposal.status = "rejected"
        proposal.resolved_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(proposal)
        return proposal


self_healing_service = SelfHealingService()
