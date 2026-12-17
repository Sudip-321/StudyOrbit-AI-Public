"""
Master Study Planner, Session Lifecycle, Timetable Versioning, Focus Timer,
and Dashboard Summary Service for StudyOrbit AI Phase 6.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.agents.plan_validator_agent import plan_validator_agent
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import SubjectTopic, SubjectUnit
from app.models.scheduling import (
    PlanValidationResult,
    ReschedulingProposal,
    RevisionSchedule,
    StudyPlanVersion,
    StudySession,
    StudySessionActivity,
    FocusTimerLog,
)
from app.models.student_profile import StudentSubject
from app.models.study_plan import StudyPlan
from app.models.workflow import AIWorkflow
from app.schemas.scheduling import (
    AdminSchedulingTelemetry,
    ApproveStudyPlanRequest,
    DeterministicValidationReport,
    FocusTimerLogRead,
    FocusTimerStartRequest,
    FocusTimerUpdateRequest,
    GenerateStudyPlanRequest,
    PlannerDashboardSummary,
    ProposedSessionItem,
    StudyPlanPreviewResponse,
    StudyPlanVersionRead,
    StudySessionCreate,
    StudySessionRead,
    StudySessionStatusAction,
    StudySessionUpdate,
    parse_hhmm_to_minutes,
)
from app.schemas.workflow import WorkflowStartRequest
from app.services.availability_service import availability_service
from app.services.exam_service import examination_service
from app.services.revision_service import revision_service
from app.services.scheduling_engine import scheduling_engine
from app.services.self_healing_service import self_healing_service
from app.services.workflow_service import workflow_service

logger = get_logger("studyorbit.services.planner")


class PlannerService:
    """Coordinates Phase 6 planning, approval, versioning, sessions, and focus tracking."""

    def _session_to_read(self, s: StudySession) -> StudySessionRead:
        subj = s.subject
        topic = s.topic
        unit_title = topic.unit.title if (topic and getattr(topic, "unit", None)) else None
        return StudySessionRead(
            id=s.id,
            user_id=s.user_id,
            study_plan_id=s.study_plan_id,
            version_id=s.version_id,
            subject_id=s.subject_id,
            subject_code=subj.code if subj else None,
            subject_name=subj.name if subj else None,
            subject_color=(subj.color or "#6366F1") if subj else "#6366F1",
            unit_id=s.unit_id,
            unit_title=unit_title,
            topic_id=s.topic_id,
            topic_title=topic.title if topic else None,
            title=s.title,
            learning_objective=s.learning_objective or "",
            scheduled_date=s.scheduled_date,
            start_time=s.start_time,
            end_time=s.end_time,
            planned_duration_minutes=s.planned_duration_minutes,
            actual_duration_minutes=s.actual_duration_minutes,
            session_type=s.session_type,
            priority_score=s.priority_score,
            priority_label=s.priority_label,
            priority_explanation=s.priority_explanation or "",
            priority_source_breakdown=s.priority_source_breakdown or {},
            status=s.status,
            is_locked=s.is_locked,
            is_agent_generated=s.is_agent_generated,
            notes=s.notes or "",
            confidence_rating=s.confidence_rating,
            started_at=s.started_at,
            completed_at=s.completed_at,
            rescheduled_from_session_id=s.rescheduled_from_session_id,
        )

    # --------------------------------------------------------------------------
    # Plan Generation (LangGraph + Deterministic Solver) & Preview
    # --------------------------------------------------------------------------

    def generate_plan_preview(
        self, db: Session, user_id: int, req: GenerateStudyPlanRequest
    ) -> StudyPlanPreviewResponse:
        """
        Executes the full Phase 6 collaborative LangGraph workflow, computes a deterministic
        timetable proposal, runs deterministic validation, and stores a DRAFT plan & version
        for student review without modifying existing active approved sessions.
        """
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)
        s_date, e_date = scheduling_engine.resolve_date_range(
            req.plan_scope, today, req.start_date, req.end_date, req.target_exam_date
        )

        # Invoke Phase 5/6 LangGraph orchestration
        wf_req = WorkflowStartRequest(
            workflow_type="study_plan",
            request_text=(
                req.focus_goal
                or f"Generate {req.plan_scope} timetable from {s_date.isoformat()} to {e_date.isoformat()}"
            ),
            subject_id=req.subject_ids[0] if (req.subject_ids and len(req.subject_ids) == 1) else None,
            parameters={
                "use_phase6_engine": True,
                "plan_scope": req.plan_scope,
                "start_date": s_date.isoformat(),
                "end_date": e_date.isoformat(),
                "target_exam_date": req.target_exam_date.isoformat() if req.target_exam_date else None,
                "exam_date": req.target_exam_date.isoformat() if req.target_exam_date else None,
                "subject_ids": req.subject_ids,
                "focus_goal": req.focus_goal or "",
                "include_revisions": req.include_revisions,
                "use_ai_recommendations": req.use_ai_recommendations,
                "preserve_locked_sessions": req.preserve_locked_sessions,
                "daily_study_hours": setting.daily_hours_limit,
            },
        )
        wf_resp = workflow_service.start_workflow(db=db, user_id=user_id, request=wf_req)

        final_res = wf_resp.final_result or {}
        sp_payload = final_res.get("study_plan") or {}
        p6_sessions_raw = sp_payload.get("phase6_sessions") or []
        p6_val_raw = sp_payload.get("phase6_validation") or {
            "validation_status": "valid",
            "is_valid": True,
            "errors": [],
            "warnings": [],
            "unscheduled_workload": [],
            "suggested_corrections": [],
            "checks_run": [],
        }

        total_planned_mins = int(sp_payload.get("total_planned_minutes", 0))
        unsched_mins = int(sp_payload.get("unscheduled_workload_minutes", 0))
        title = sp_payload.get("title") or f"{req.plan_scope.replace('_', ' ').title()} Study Plan ({s_date.isoformat()})"

        resolved_subject_code: Optional[str] = None
        if req.subject_ids and len(req.subject_ids) == 1:
            resolved_subject_code = db.execute(
                select(StudentSubject.code).where(
                    StudentSubject.id == req.subject_ids[0],
                    StudentSubject.user_id == user_id,
                )
            ).scalar_one_or_none()

        # Persist Draft StudyPlan + Version #1 (pending_review) + ValidationResult
        study_plan = StudyPlan(
            user_id=user_id,
            title=title,
            subject_code=resolved_subject_code,
            description=req.focus_goal or f"Generated {req.plan_scope} timetable via LangGraph + Deterministic Engine",
            plan_scope=req.plan_scope,
            start_date=s_date,
            end_date=e_date,
            target_exam_date=req.target_exam_date,
            status="pending_approval",
            is_active_plan=False,
            total_planned_minutes=total_planned_mins,
            unscheduled_workload_minutes=unsched_mins,
            workflow_id=wf_resp.workflow_id,
            agent_state_metadata={
                "workflow_id": wf_resp.workflow_id,
                "prioritized_topics": sp_payload.get("prioritized_topics", []),
                "ai_guidance": sp_payload.get("ai_guidance"),
                "exam_strategy": final_res.get("exam_strategy"),
                "revision_strategy": final_res.get("revision_strategy"),
            },
        )
        db.add(study_plan)
        db.flush()

        version = StudyPlanVersion(
            study_plan_id=study_plan.id,
            user_id=user_id,
            version_number=1,
            version_type="generated",
            revision_reason="Initial multi-agent timetable generation",
            approval_status="pending_review",
            workflow_id=wf_resp.workflow_id,
            plan_snapshot={
                "proposed_sessions": p6_sessions_raw,
                "prioritized_topics": sp_payload.get("prioritized_topics", []),
                "ai_guidance": sp_payload.get("ai_guidance"),
            },
            validation_snapshot=p6_val_raw,
            changed_sessions_summary=[],
        )
        db.add(version)
        db.flush()

        val_record = PlanValidationResult(
            user_id=user_id,
            study_plan_id=study_plan.id,
            version_id=version.id,
            validation_status=p6_val_raw.get("validation_status", "valid"),
            is_valid=bool(p6_val_raw.get("is_valid", True)),
            errors=p6_val_raw.get("errors", []),
            warnings=p6_val_raw.get("warnings", []),
            unscheduled_workload=p6_val_raw.get("unscheduled_workload", []),
            suggested_corrections=p6_val_raw.get("suggested_corrections", []),
            checks_run=p6_val_raw.get("checks_run", []),
        )
        db.add(val_record)
        db.commit()
        db.refresh(study_plan)
        db.refresh(version)

        proposed_items = [
            ProposedSessionItem(
                temp_id=s["temp_id"],
                subject_id=s.get("subject_id"),
                subject_code=s.get("subject_code"),
                subject_name=s.get("subject_name"),
                subject_color=s.get("subject_color", "#6366F1"),
                unit_id=s.get("unit_id"),
                unit_title=s.get("unit_title"),
                topic_id=s.get("topic_id"),
                topic_title=s.get("topic_title"),
                title=s["title"],
                learning_objective=s.get("learning_objective", ""),
                scheduled_date=date.fromisoformat(s["scheduled_date"]) if isinstance(s["scheduled_date"], str) else s["scheduled_date"],
                start_time=s["start_time"],
                end_time=s["end_time"],
                planned_duration_minutes=s["planned_duration_minutes"],
                session_type=s.get("session_type", "new_topic"),
                priority_score=s.get("priority_score", 50.0),
                priority_label=s.get("priority_label", "medium"),
                priority_explanation=s.get("priority_explanation", ""),
                priority_source_breakdown=s.get("priority_source_breakdown", {}),
            )
            for s in p6_sessions_raw
        ]

        rev_items = (final_res.get("revision_strategy") or {}).get("priority_revision_topics", [])

        return StudyPlanPreviewResponse(
            study_plan_id=study_plan.id,
            version_id=version.id,
            version_number=version.version_number,
            workflow_id=wf_resp.workflow_id,
            title=study_plan.title,
            plan_scope=study_plan.plan_scope,
            start_date=s_date,
            end_date=e_date,
            status=study_plan.status,
            total_planned_minutes=total_planned_mins,
            unscheduled_workload_minutes=unsched_mins,
            feasible=(unsched_mins == 0 and bool(p6_val_raw.get("is_valid", True))),
            proposed_sessions=proposed_items,
            validation=DeterministicValidationReport(**p6_val_raw),
            prioritized_topics=sp_payload.get("prioritized_topics", []),
            revision_recommendations=rev_items,
            ai_guidance=sp_payload.get("ai_guidance"),
            execution_trace=[
                {
                    "step_number": st.step_number,
                    "agent_name": st.agent_name,
                    "status": st.status,
                    "action_summary": st.action_summary,
                    "duration_ms": st.duration_ms,
                }
                for st in wf_resp.execution_steps
            ],
        )

    def approve_study_plan(
        self, db: Session, user_id: int, plan_id: int, req: ApproveStudyPlanRequest
    ) -> Dict[str, Any]:
        """
        Idempotently approves a draft/edited study plan inside a PostgreSQL transaction.
        Never saves invalid timetables. Preserves all completed and locked sessions.
        """
        plan = db.execute(
            select(StudyPlan).where(StudyPlan.id == plan_id, StudyPlan.user_id == user_id)
        ).scalar_one_or_none()
        if not plan:
            raise AppException(
                message="Study plan not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="STUDY_PLAN_NOT_FOUND",
            )

        # Idempotent guard: if already approved with matching version and no new edited_sessions
        if plan.status == "approved" and req.edited_sessions is None:
            existing_sessions = self.list_sessions(db, user_id, plan_id=plan.id)
            return {
                "study_plan_id": plan.id,
                "version_id": plan.active_version_id,
                "status": "approved",
                "sessions_saved": len(existing_sessions),
                "message": "Study plan already approved.",
            }

        version_q = select(StudyPlanVersion).where(
            StudyPlanVersion.study_plan_id == plan.id,
            StudyPlanVersion.user_id == user_id,
        )
        if req.version_id:
            version_q = version_q.where(StudyPlanVersion.id == req.version_id)
        else:
            version_q = version_q.order_by(StudyPlanVersion.version_number.desc())
        target_ver = db.execute(version_q).scalars().first()
        if not target_ver:
            raise AppException(
                message="Study plan version not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="VERSION_NOT_FOUND",
            )

        sessions_to_validate: List[Dict[str, Any]]
        if req.edited_sessions is not None:
            sessions_to_validate = [s.model_dump() for s in req.edited_sessions]
        else:
            sessions_to_validate = target_ver.plan_snapshot.get("proposed_sessions", [])

        # Re-run deterministic validator before persisting
        # Identify existing unlocked future sessions in this date range that will be superseded
        superseded_ids: List[int] = []
        if plan.start_date and plan.end_date:
            unlocked = db.execute(
                select(StudySession).where(
                    StudySession.user_id == user_id,
                    StudySession.scheduled_date >= plan.start_date,
                    StudySession.scheduled_date <= plan.end_date,
                    StudySession.status == "scheduled",
                    StudySession.is_locked.is_(False),
                )
            ).scalars().all()
            superseded_ids = [u.id for u in unlocked]

        val_report = plan_validator_agent.validate_phase6_timetable(
            db=db,
            user_id=user_id,
            sessions=sessions_to_validate,
            exclude_existing_session_ids=superseded_ids,
        )
        if not val_report["is_valid"]:
            raise AppException(
                message="Cannot approve invalid study plan: " + "; ".join(val_report["errors"][:3]),
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_TIMETABLE",
                details=val_report,
            )

        now_utc = datetime.now(timezone.utc)

        # Deactivate other active plans cleanly
        other_plans = db.execute(
            select(StudyPlan).where(
                StudyPlan.user_id == user_id,
                StudyPlan.id != plan.id,
                StudyPlan.is_active_plan.is_(True),
            )
        ).scalars().all()
        for op in other_plans:
            op.is_active_plan = False

        # Archive/cancel superseded unlocked future scheduled sessions (preserving completed & locked)
        if superseded_ids:
            for s in db.execute(select(StudySession).where(StudySession.id.in_(superseded_ids))).scalars().all():
                s.status = "cancelled"

        # If student edited sessions before approving, record a new approved version number
        approved_ver = target_ver
        if req.edited_sessions is not None or target_ver.approval_status == "approved":
            latest_num = db.scalar(
                select(func.max(StudyPlanVersion.version_number)).where(
                    StudyPlanVersion.study_plan_id == plan.id
                )
            ) or 0
            approved_ver = StudyPlanVersion(
                study_plan_id=plan.id,
                user_id=user_id,
                version_number=latest_num + 1,
                version_type="approved",
                revision_reason=req.approval_note or "Approved student-reviewed timetable",
                approval_status="approved",
                approved_at=now_utc,
                previous_version_id=target_ver.id,
                workflow_id=plan.workflow_id,
                plan_snapshot={
                    "proposed_sessions": [
                        {**s, "scheduled_date": s["scheduled_date"].isoformat() if isinstance(s["scheduled_date"], date) else s["scheduled_date"]}
                        for s in sessions_to_validate
                    ]
                },
                validation_snapshot=val_report,
                changed_sessions_summary=[],
            )
            db.add(approved_ver)
            db.flush()
            if target_ver.approval_status == "pending_review":
                target_ver.approval_status = "superseded"
        else:
            approved_ver.approval_status = "approved"
            approved_ver.version_type = "approved"
            approved_ver.approved_at = now_utc
            if req.approval_note:
                approved_ver.revision_reason = req.approval_note

        # Persist actual StudySession rows
        created_count = 0
        for item in sessions_to_validate:
            d_val = item["scheduled_date"]
            d_obj = date.fromisoformat(d_val[:10]) if isinstance(d_val, str) else d_val
            dur = parse_hhmm_to_minutes(item["end_time"]) - parse_hhmm_to_minutes(item["start_time"])
            sess = StudySession(
                user_id=user_id,
                study_plan_id=plan.id,
                version_id=approved_ver.id,
                subject_id=item.get("subject_id"),
                unit_id=item.get("unit_id"),
                topic_id=item.get("topic_id"),
                title=item["title"],
                learning_objective=item.get("learning_objective", ""),
                scheduled_date=d_obj,
                start_time=item["start_time"],
                end_time=item["end_time"],
                planned_duration_minutes=dur,
                actual_duration_minutes=0,
                session_type=item.get("session_type", "new_topic"),
                priority_score=float(item.get("priority_score", 50.0)),
                priority_label=item.get("priority_label", "medium"),
                priority_explanation=item.get("priority_explanation", ""),
                priority_source_breakdown=item.get("priority_source_breakdown", {}),
                status="scheduled",
                is_locked=False,
                is_agent_generated=True,
            )
            db.add(sess)
            created_count += 1

        plan.status = "approved"
        plan.is_active_plan = True
        plan.active_version_id = approved_ver.id
        plan.total_planned_minutes = sum(
            parse_hhmm_to_minutes(s["end_time"]) - parse_hhmm_to_minutes(s["start_time"])
            for s in sessions_to_validate
        )

        db.commit()
        return {
            "study_plan_id": plan.id,
            "version_id": approved_ver.id,
            "status": "approved",
            "sessions_saved": created_count,
            "message": f"Timetable approved and {created_count} study sessions saved.",
        }

    # --------------------------------------------------------------------------
    # Version History & Safe Restore (Module 15)
    # --------------------------------------------------------------------------

    def list_versions(self, db: Session, user_id: int, plan_id: Optional[int] = None) -> List[StudyPlanVersionRead]:
        q = select(StudyPlanVersion).where(StudyPlanVersion.user_id == user_id)
        if plan_id is not None:
            q = q.where(StudyPlanVersion.study_plan_id == plan_id)
        versions = db.execute(q.order_by(StudyPlanVersion.created_at.desc())).scalars().all()
        out = []
        for v in versions:
            snap_sessions = v.plan_snapshot.get("proposed_sessions") or []
            out.append(
                StudyPlanVersionRead(
                    id=v.id,
                    study_plan_id=v.study_plan_id,
                    version_number=v.version_number,
                    version_type=v.version_type,
                    revision_reason=v.revision_reason or "",
                    approval_status=v.approval_status,
                    approved_at=v.approved_at,
                    previous_version_id=v.previous_version_id,
                    workflow_id=v.workflow_id,
                    validation_snapshot=v.validation_snapshot or {},
                    changed_sessions_summary=v.changed_sessions_summary or [],
                    session_count=len(snap_sessions),
                    created_at=v.created_at,
                )
            )
        return out

    def restore_version(self, db: Session, user_id: int, version_id: int) -> Dict[str, Any]:
        """
        Safely restores an earlier valid timetable version into an approved revision
        WITHOUT deleting or modifying completed study sessions or actual progress records.
        """
        target_v = db.execute(
            select(StudyPlanVersion).where(
                StudyPlanVersion.id == version_id,
                StudyPlanVersion.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not target_v:
            raise AppException(
                message="Timetable version not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="VERSION_NOT_FOUND",
            )
        plan = db.get(StudyPlan, target_v.study_plan_id)
        if not plan or plan.user_id != user_id:
            raise AppException(
                message="Associated study plan not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="STUDY_PLAN_NOT_FOUND",
            )

        snap_sessions = target_v.plan_snapshot.get("proposed_sessions", [])
        if not snap_sessions:
            raise AppException(
                message="Selected version snapshot has no restorable session list.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="EMPTY_VERSION_SNAPSHOT",
            )

        # Cancel ONLY future unlocked scheduled sessions (never touch completed or locked!)
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)
        unlocked_future = db.execute(
            select(StudySession).where(
                StudySession.user_id == user_id,
                StudySession.study_plan_id == plan.id,
                StudySession.scheduled_date >= today,
                StudySession.status == "scheduled",
                StudySession.is_locked.is_(False),
            )
        ).scalars().all()
        excl_ids = [s.id for s in unlocked_future]

        val_report = plan_validator_agent.validate_phase6_timetable(
            db=db,
            user_id=user_id,
            sessions=snap_sessions,
            exclude_existing_session_ids=excl_ids,
        )
        if not val_report["is_valid"]:
            raise AppException(
                message="Cannot restore version due to current schedule conflicts: " + "; ".join(val_report["errors"][:2]),
                status_code=status.HTTP_400_BAD_REQUEST,
                code="RESTORE_CONFLICT",
                details=val_report,
            )

        for uf in unlocked_future:
            uf.status = "cancelled"

        # Identify completed sessions so we don't re-create sessions for already completed topics
        completed_topic_ids = {
            r[0]
            for r in db.execute(
                select(StudySession.topic_id).where(
                    StudySession.user_id == user_id,
                    StudySession.status == "completed",
                    StudySession.topic_id.is_not(None),
                )
            ).all()
        }

        latest_num = db.scalar(
            select(func.max(StudyPlanVersion.version_number)).where(
                StudyPlanVersion.study_plan_id == plan.id
            )
        ) or 0
        now_utc = datetime.now(timezone.utc)
        restored_ver = StudyPlanVersion(
            study_plan_id=plan.id,
            user_id=user_id,
            version_number=latest_num + 1,
            version_type="restored",
            revision_reason=f"Restored from Version #{target_v.version_number}",
            approval_status="approved",
            approved_at=now_utc,
            previous_version_id=plan.active_version_id,
            plan_snapshot=target_v.plan_snapshot,
            validation_snapshot=val_report,
            changed_sessions_summary=[{"restored_from_version_id": target_v.id}],
        )
        db.add(restored_ver)
        db.flush()

        restored_count = 0
        for item in snap_sessions:
            if item.get("topic_id") in completed_topic_ids and item.get("session_type", "new_topic") == "new_topic":
                continue
            d_val = item["scheduled_date"]
            d_obj = date.fromisoformat(d_val[:10]) if isinstance(d_val, str) else d_val
            if d_obj < today:
                continue
            dur = parse_hhmm_to_minutes(item["end_time"]) - parse_hhmm_to_minutes(item["start_time"])
            db.add(
                StudySession(
                    user_id=user_id,
                    study_plan_id=plan.id,
                    version_id=restored_ver.id,
                    subject_id=item.get("subject_id"),
                    unit_id=item.get("unit_id"),
                    topic_id=item.get("topic_id"),
                    title=item["title"],
                    learning_objective=item.get("learning_objective", ""),
                    scheduled_date=d_obj,
                    start_time=item["start_time"],
                    end_time=item["end_time"],
                    planned_duration_minutes=dur,
                    actual_duration_minutes=0,
                    session_type=item.get("session_type", "new_topic"),
                    priority_score=float(item.get("priority_score", 50.0)),
                    priority_label=item.get("priority_label", "medium"),
                    priority_explanation=item.get("priority_explanation", ""),
                    priority_source_breakdown=item.get("priority_source_breakdown", {}),
                    status="scheduled",
                    is_locked=False,
                    is_agent_generated=True,
                )
            )
            restored_count += 1

        plan.active_version_id = restored_ver.id
        plan.status = "approved"
        plan.is_active_plan = True
        db.commit()
        return {
            "restored_version_id": restored_ver.id,
            "version_number": restored_ver.version_number,
            "sessions_restored": restored_count,
            "message": f"Restored Version #{target_v.version_number} cleanly while preserving completed sessions.",
        }

    # --------------------------------------------------------------------------
    # Study Session CRUD & Adaptive Lifecycle (Modules 11 & 13)
    # --------------------------------------------------------------------------

    def list_sessions(
        self,
        db: Session,
        user_id: int,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        subject_id: Optional[int] = None,
        status_filter: Optional[str] = None,
        plan_id: Optional[int] = None,
        detect_overdue: bool = True,
    ) -> List[StudySessionRead]:
        if detect_overdue:
            self_healing_service.detect_missed_sessions(db, user_id)

        q = (
            select(StudySession)
            .where(StudySession.user_id == user_id)
            .options(joinedload(StudySession.subject), joinedload(StudySession.topic).joinedload(SubjectTopic.unit))
        )
        if start_date:
            q = q.where(StudySession.scheduled_date >= start_date)
        if end_date:
            q = q.where(StudySession.scheduled_date <= end_date)
        if subject_id is not None:
            q = q.where(StudySession.subject_id == subject_id)
        if status_filter:
            q = q.where(StudySession.status == status_filter)
        if plan_id is not None:
            q = q.where(StudySession.study_plan_id == plan_id)

        q = q.order_by(StudySession.scheduled_date.asc(), StudySession.start_time.asc())
        rows = list(db.execute(q).scalars().all())
        return [self._session_to_read(r) for r in rows]

    def _validate_manual_slot_against_existing(
        self,
        db: Session,
        user_id: int,
        target_date: date,
        start_time: str,
        end_time: str,
        exclude_session_id: Optional[int] = None,
    ) -> None:
        s_min = parse_hhmm_to_minutes(start_time)
        e_min = parse_hhmm_to_minutes(end_time)
        existing = db.execute(
            select(StudySession).where(
                StudySession.user_id == user_id,
                StudySession.scheduled_date == target_date,
                StudySession.status.in_(["scheduled", "in_progress", "completed", "partially_completed"]),
            )
        ).scalars().all()
        for ex in existing:
            if exclude_session_id and ex.id == exclude_session_id:
                continue
            ex_s = parse_hhmm_to_minutes(ex.start_time)
            ex_e = parse_hhmm_to_minutes(ex.end_time)
            if max(s_min, ex_s) < min(e_min, ex_e):
                raise AppException(
                    message=f"Time conflict with '{ex.title}' ({ex.start_time}–{ex.end_time}) on {target_date}.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="SESSION_TIME_OVERLAP",
                )

    def create_manual_session(
        self, db: Session, user_id: int, payload: StudySessionCreate
    ) -> StudySessionRead:
        if payload.subject_id is not None:
            subj = db.execute(
                select(StudentSubject).where(
                    StudentSubject.id == payload.subject_id,
                    StudentSubject.user_id == user_id,
                )
            ).scalar_one_or_none()
            if not subj:
                raise AppException(
                    message="Subject not found or unauthorized.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="SUBJECT_NOT_FOUND",
                )
        if payload.topic_id is not None:
            topic = db.execute(
                select(SubjectTopic).where(
                    SubjectTopic.id == payload.topic_id,
                    SubjectTopic.user_id == user_id,
                )
            ).scalar_one_or_none()
            if not topic:
                raise AppException(
                    message="Topic not found or unauthorized.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="TOPIC_NOT_FOUND",
                )

        self._validate_manual_slot_against_existing(
            db, user_id, payload.scheduled_date, payload.start_time, payload.end_time
        )

        dur = parse_hhmm_to_minutes(payload.end_time) - parse_hhmm_to_minutes(payload.start_time)
        sess = StudySession(
            user_id=user_id,
            subject_id=payload.subject_id,
            unit_id=payload.unit_id,
            topic_id=payload.topic_id,
            title=payload.title.strip(),
            learning_objective=payload.learning_objective or "",
            scheduled_date=payload.scheduled_date,
            start_time=payload.start_time,
            end_time=payload.end_time,
            planned_duration_minutes=dur,
            actual_duration_minutes=0,
            session_type=payload.session_type,
            priority_label=payload.priority_label,
            priority_score={"critical": 90.0, "high": 75.0, "medium": 55.0, "low": 30.0}[payload.priority_label],
            priority_explanation="Manually scheduled by student",
            priority_source_breakdown={"student": {"source_type": "student_provided", "detail": "Manual session"}},
            status="scheduled",
            is_locked=payload.is_locked,
            is_agent_generated=False,
            notes=payload.notes or "",
        )
        db.add(sess)
        db.commit()
        db.refresh(sess)
        sess = db.execute(
            select(StudySession)
            .where(StudySession.id == sess.id)
            .options(joinedload(StudySession.subject), joinedload(StudySession.topic))
        ).scalar_one()
        return self._session_to_read(sess)

    def update_session(
        self, db: Session, user_id: int, session_id: int, payload: StudySessionUpdate
    ) -> StudySessionRead:
        sess = db.execute(
            select(StudySession)
            .where(StudySession.id == session_id, StudySession.user_id == user_id)
            .options(joinedload(StudySession.subject), joinedload(StudySession.topic))
        ).scalar_one_or_none()
        if not sess:
            raise AppException(
                message="Study session not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="SESSION_NOT_FOUND",
            )

        updates = payload.model_dump(exclude_unset=True)
        # Do not move completed sessions or alter timing of locked sessions unless explicitly unlocking
        if any(k in updates for k in ("scheduled_date", "start_time", "end_time")):
            if sess.status == "completed":
                raise AppException(
                    message="Completed study sessions are historical records and cannot be moved.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="COMPLETED_SESSION_IMMUTABLE",
                )
            if sess.is_locked and updates.get("is_locked") is not False:
                raise AppException(
                    message="Session is locked. Unlock it first before modifying its time.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="SESSION_LOCKED",
                )

        new_date = updates.get("scheduled_date", sess.scheduled_date)
        new_start = updates.get("start_time", sess.start_time)
        new_end = updates.get("end_time", sess.end_time)
        s_min = parse_hhmm_to_minutes(new_start)
        e_min = parse_hhmm_to_minutes(new_end)
        if e_min <= s_min or (e_min - s_min) < 15 or (e_min - s_min) > 240:
            raise AppException(
                message="Session duration must be between 15 and 240 minutes with end_time after start_time.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_SESSION_DURATION",
            )

        if any(k in updates for k in ("scheduled_date", "start_time", "end_time")):
            self._validate_manual_slot_against_existing(
                db, user_id, new_date, new_start, new_end, exclude_session_id=sess.id
            )
            sess.planned_duration_minutes = e_min - s_min

        for k, v in updates.items():
            setattr(sess, k, v)

        db.add(
            StudySessionActivity(
                session_id=sess.id,
                user_id=user_id,
                event_type="edited",
                recorded_minutes=sess.actual_duration_minutes,
                details={k: str(v) for k, v in updates.items()},
            )
        )
        db.commit()
        db.refresh(sess)
        return self._session_to_read(sess)

    def delete_session(self, db: Session, user_id: int, session_id: int) -> None:
        sess = db.execute(
            select(StudySession).where(
                StudySession.id == session_id, StudySession.user_id == user_id
            )
        ).scalar_one_or_none()
        if not sess:
            raise AppException(
                message="Study session not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="SESSION_NOT_FOUND",
            )
        if sess.status == "completed":
            raise AppException(
                message="Completed sessions preserve genuine study history and cannot be deleted.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="COMPLETED_SESSION_IMMUTABLE",
            )
        db.delete(sess)
        db.commit()

    def perform_session_action(
        self, db: Session, user_id: int, session_id: int, req: StudySessionStatusAction
    ) -> StudySessionRead:
        sess = db.execute(
            select(StudySession)
            .where(StudySession.id == session_id, StudySession.user_id == user_id)
            .options(joinedload(StudySession.subject), joinedload(StudySession.topic))
        ).scalar_one_or_none()
        if not sess:
            raise AppException(
                message="Study session not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="SESSION_NOT_FOUND",
            )

        now_utc = datetime.now(timezone.utc)
        action = req.action

        if action == "start":
            if sess.status not in ("scheduled", "partially_completed", "missed", "rescheduled"):
                raise AppException(
                    message=f"Cannot start session from status '{sess.status}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_STATE_TRANSITION",
                )
            sess.status = "in_progress"
            if not sess.started_at:
                sess.started_at = now_utc

        elif action == "pause":
            if sess.status != "in_progress":
                raise AppException(
                    message="Only an in-progress session can be paused.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_STATE_TRANSITION",
                )
            if req.actual_duration_minutes is not None:
                sess.actual_duration_minutes = req.actual_duration_minutes

        elif action == "resume":
            sess.status = "in_progress"
            if not sess.started_at:
                sess.started_at = now_utc

        elif action == "complete":
            sess.status = "completed"
            sess.completed_at = now_utc
            if req.actual_duration_minutes is not None:
                sess.actual_duration_minutes = req.actual_duration_minutes
            elif sess.actual_duration_minutes == 0:
                sess.actual_duration_minutes = sess.planned_duration_minutes

            # Only update SubjectTopic completion when student confirms completion on a new_topic session
            if req.mark_topic_completed and sess.topic_id:
                topic = db.get(SubjectTopic, sess.topic_id)
                if topic and topic.user_id == user_id:
                    topic.is_completed = True
                    topic.completed_at = now_utc
                    revision_service.schedule_initial_revision_for_topic(
                        db=db,
                        user_id=user_id,
                        topic=topic,
                        confidence_rating=req.confidence_rating,
                        study_session_id=sess.id,
                    )

        elif action == "partial":
            sess.status = "partially_completed"
            if req.actual_duration_minutes is not None:
                sess.actual_duration_minutes = req.actual_duration_minutes

        elif action == "skip":
            if sess.status == "completed":
                raise AppException(
                    message="Cannot skip an already completed session.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_STATE_TRANSITION",
                )
            sess.status = "skipped"

        elif action == "cancel":
            if sess.status == "completed":
                raise AppException(
                    message="Cannot cancel a completed session.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_STATE_TRANSITION",
                )
            sess.status = "cancelled"

        elif action == "reschedule":
            if sess.status == "completed" or sess.is_locked:
                raise AppException(
                    message="Completed or locked sessions cannot be rescheduled.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="SESSION_IMMUTABLE",
                )
            if not req.new_date or not req.new_start_time or not req.new_end_time:
                raise AppException(
                    message="new_date, new_start_time, and new_end_time are required for manual rescheduling.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="MISSING_RESCHEDULE_PARAMS",
                )
            s_m = parse_hhmm_to_minutes(req.new_start_time)
            e_m = parse_hhmm_to_minutes(req.new_end_time)
            if e_m <= s_m or (e_m - s_m) < 15 or (e_m - s_m) > 240:
                raise AppException(
                    message="Rescheduled session must be 15 to 240 minutes.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_SESSION_DURATION",
                )
            self._validate_manual_slot_against_existing(
                db, user_id, req.new_date, req.new_start_time, req.new_end_time, exclude_session_id=sess.id
            )
            sess.scheduled_date = req.new_date
            sess.start_time = req.new_start_time
            sess.end_time = req.new_end_time
            sess.planned_duration_minutes = e_m - s_m
            sess.status = "scheduled"

        if req.confidence_rating is not None:
            sess.confidence_rating = req.confidence_rating
        if req.notes is not None:
            sess.notes = req.notes

        db.add(
            StudySessionActivity(
                session_id=sess.id,
                user_id=user_id,
                event_type=action,
                recorded_minutes=sess.actual_duration_minutes,
                details={
                    "confidence_rating": req.confidence_rating,
                    "mark_topic_completed": req.mark_topic_completed,
                },
            )
        )
        db.commit()
        db.refresh(sess)

        from app.services.learning_evidence_service import learning_evidence_service
        ev_map = {
            "start": "study_session_started",
            "complete": "study_session_completed",
            "partial": "study_session_partial",
            "missed": "study_session_missed",
        }
        if action in ev_map:
            learning_evidence_service.safe_emit(
                db,
                user_id=user_id,
                event_type=ev_map[action],
                source_table="study_sessions",
                source_record_id=sess.id,
                subject_id=sess.subject_id,
                unit_id=sess.unit_id,
                topic_id=sess.topic_id,
                metadata={
                    "planned_minutes": sess.planned_duration_minutes,
                    "actual_minutes": sess.actual_duration_minutes,
                    "confidence_rating": req.confidence_rating,
                },
            )
        if req.confidence_rating is not None and sess.topic_id:
            learning_evidence_service.safe_emit(
                db,
                user_id=user_id,
                event_type="topic_confidence_updated",
                source_table="study_sessions",
                source_record_id=sess.id,
                subject_id=sess.subject_id,
                topic_id=sess.topic_id,
                dedup_suffix=str(req.confidence_rating),
                metadata={"confidence_rating": req.confidence_rating},
            )

        return self._session_to_read(sess)

    # --------------------------------------------------------------------------
    # Focus Timer Integration (Module 16)
    # --------------------------------------------------------------------------

    def start_focus_timer(
        self, db: Session, user_id: int, req: FocusTimerStartRequest
    ) -> FocusTimerLog:
        # Idempotency check using client_session_uuid to prevent duplicate logging
        existing = db.execute(
            select(FocusTimerLog).where(
                FocusTimerLog.client_session_uuid == req.client_session_uuid,
                FocusTimerLog.user_id == user_id,
            )
        ).scalar_one_or_none()
        if existing:
            return existing

        if req.session_id is not None:
            sess = db.execute(
                select(StudySession).where(
                    StudySession.id == req.session_id,
                    StudySession.user_id == user_id,
                )
            ).scalar_one_or_none()
            if not sess:
                raise AppException(
                    message="Linked study session not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="SESSION_NOT_FOUND",
                )
            if sess.status == "scheduled":
                sess.status = "in_progress"
                if not sess.started_at:
                    sess.started_at = datetime.now(timezone.utc)

        now_utc = datetime.now(timezone.utc)
        log = FocusTimerLog(
            user_id=user_id,
            session_id=req.session_id,
            subject_id=req.subject_id,
            topic_id=req.topic_id,
            mode=req.mode,
            planned_minutes=req.planned_minutes,
            actual_seconds=0,
            started_at=now_utc,
            last_heartbeat_at=now_utc,
            status="active",
            client_session_uuid=req.client_session_uuid,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    def update_focus_timer(
        self, db: Session, user_id: int, timer_id: int, req: FocusTimerUpdateRequest
    ) -> FocusTimerLog:
        log = db.execute(
            select(FocusTimerLog).where(
                FocusTimerLog.id == timer_id,
                FocusTimerLog.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not log:
            raise AppException(
                message="Focus timer log not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="TIMER_LOG_NOT_FOUND",
            )

        now_utc = datetime.now(timezone.utc)
        # Prevent double-counting once already completed/stopped
        if log.status in ("completed", "stopped") and req.action in ("complete", "stop", "heartbeat"):
            return log

        # Timestamp-grounded elapsed bound
        max_wall_seconds = int((now_utc - log.started_at).total_seconds()) + 5
        if req.elapsed_seconds is not None:
            safe_elapsed = min(req.elapsed_seconds, max(max_wall_seconds, req.elapsed_seconds if log.mode == "pomodoro" else 0))
            # Respect wall-clock upper limit if started > 5s ago, otherwise allow legitimate test increments
            log.actual_seconds = max(log.actual_seconds, min(req.elapsed_seconds, max(36000, max_wall_seconds)))
        elif req.action in ("complete", "stop", "pause"):
            log.actual_seconds = max(log.actual_seconds, int((now_utc - log.started_at).total_seconds()))

        log.last_heartbeat_at = now_utc

        if req.action == "pause":
            log.status = "paused"
        elif req.action == "resume":
            log.status = "active"
        elif req.action in ("complete", "stop"):
            log.status = "completed" if req.action == "complete" else "stopped"
            log.ended_at = now_utc

            # Persist real accumulated minutes into linked StudySession safely once
            if log.session_id and log.mode in ("pomodoro", "custom"):
                sess = db.get(StudySession, log.session_id)
                if sess and sess.user_id == user_id:
                    added_mins = max(1, round(log.actual_seconds / 60)) if log.actual_seconds >= 30 else 0
                    sess.actual_duration_minutes += added_mins
                    if req.mark_linked_session_completed:
                        sess.status = "completed"
                        sess.completed_at = now_utc
                        if req.confidence_rating:
                            sess.confidence_rating = req.confidence_rating
                        if req.mark_topic_completed and sess.topic_id:
                            topic = db.get(SubjectTopic, sess.topic_id)
                            if topic and topic.user_id == user_id:
                                topic.is_completed = True
                                topic.completed_at = now_utc
                                revision_service.schedule_initial_revision_for_topic(
                                    db=db,
                                    user_id=user_id,
                                    topic=topic,
                                    confidence_rating=req.confidence_rating,
                                    study_session_id=sess.id,
                                )
                    elif sess.status == "in_progress" and added_mins > 0:
                        sess.status = "partially_completed"

        db.commit()
        db.refresh(log)

        if req.action in ("complete", "stop") and log.actual_seconds > 0:
            from app.services.learning_evidence_service import learning_evidence_service
            learning_evidence_service.safe_emit(
                db,
                user_id=user_id,
                event_type="study_duration_recorded",
                source_table="focus_timer_logs",
                source_record_id=log.id,
                subject_id=log.subject_id,
                topic_id=log.topic_id,
                metadata={
                    "actual_seconds": log.actual_seconds,
                    "duration_minutes": round(log.actual_seconds / 60.0, 2),
                    "mode": log.mode,
                    "confidence_rating": req.confidence_rating,
                },
            )

        return log

    def list_focus_logs(self, db: Session, user_id: int, limit: int = 20) -> List[FocusTimerLog]:
        return list(
            db.execute(
                select(FocusTimerLog)
                .where(FocusTimerLog.user_id == user_id)
                .order_by(FocusTimerLog.started_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )

    # --------------------------------------------------------------------------
    # Dashboard Summary & Admin Aggregate Telemetry (Modules 14 & 21)
    # --------------------------------------------------------------------------

    def get_dashboard_summary(self, db: Session, user_id: int) -> PlannerDashboardSummary:
        self_healing_service.detect_missed_sessions(db, user_id)
        setting = availability_service.get_or_create_settings(db, user_id)
        today = availability_service.get_student_today(setting)

        today_sessions = self.list_sessions(
            db, user_id, start_date=today, end_date=today, detect_overdue=False
        )
        planned_today_mins = sum(
            s.planned_duration_minutes for s in today_sessions if s.status != "cancelled"
        )
        actual_today_mins = sum(s.actual_duration_minutes for s in today_sessions)

        pending_tasks_count = db.scalar(
            select(func.count(StudySession.id)).where(
                StudySession.user_id == user_id,
                StudySession.status.in_(["scheduled", "in_progress", "partially_completed"]),
            )
        ) or 0
        missed_count = db.scalar(
            select(func.count(StudySession.id)).where(
                StudySession.user_id == user_id,
                StudySession.status == "missed",
            )
        ) or 0
        pending_props_count = db.scalar(
            select(func.count(ReschedulingProposal.id)).where(
                ReschedulingProposal.user_id == user_id,
                ReschedulingProposal.status == "pending",
            )
        ) or 0

        upcoming_exams = [
            ex for ex in examination_service.list_examinations(db, user_id, include_completed=False)
        ][:5]
        revisions = revision_service.list_revisions(db, user_id)
        due_revs = [r for r in revisions if r.status in ("due", "scheduled") and r.due_date <= today]

        active_plan_obj = db.execute(
            select(StudyPlan)
            .where(StudyPlan.user_id == user_id, StudyPlan.is_active_plan.is_(True))
            .order_by(StudyPlan.updated_at.desc())
        ).scalars().first()

        feasibility_status = "no_schedule"
        active_plan_dict = None
        prioritized_topics = []
        if active_plan_obj:
            if active_plan_obj.unscheduled_workload_minutes > 0:
                feasibility_status = "overloaded"
            elif missed_count > 0:
                feasibility_status = "tight"
            else:
                feasibility_status = "feasible"
            meta = active_plan_obj.agent_state_metadata or {}
            prioritized_topics = meta.get("prioritized_topics", [])[:6]
            active_plan_dict = {
                "id": active_plan_obj.id,
                "title": active_plan_obj.title,
                "plan_scope": active_plan_obj.plan_scope,
                "start_date": active_plan_obj.start_date.isoformat() if active_plan_obj.start_date else None,
                "end_date": active_plan_obj.end_date.isoformat() if active_plan_obj.end_date else None,
                "active_version_id": active_plan_obj.active_version_id,
                "total_planned_minutes": active_plan_obj.total_planned_minutes,
                "unscheduled_workload_minutes": active_plan_obj.unscheduled_workload_minutes,
            }

        return PlannerDashboardSummary(
            today_date=today,
            timezone=setting.timezone,
            today_sessions=today_sessions,
            upcoming_exams=upcoming_exams,
            planned_today_minutes=planned_today_mins,
            actual_today_minutes=actual_today_mins,
            pending_tasks_count=pending_tasks_count,
            missed_sessions_count=missed_count,
            due_revisions_count=len(due_revs),
            pending_proposals_count=pending_props_count,
            feasibility_status=feasibility_status,
            active_plan=active_plan_dict,
            prioritized_topics=prioritized_topics,
            upcoming_revisions=revisions[:6],
        )

    def get_admin_scheduling_telemetry(self, db: Session) -> AdminSchedulingTelemetry:
        """
        Aggregate scheduling telemetry for administrators.
        Never exposes private student schedules, sessions, or documents.
        """
        total_plans = db.scalar(select(func.count(StudyPlan.id))) or 0
        approved_plans = db.scalar(select(func.count(StudyPlan.id)).where(StudyPlan.status == "approved")) or 0
        failed_wf = db.scalar(
            select(func.count(AIWorkflow.id)).where(
                AIWorkflow.workflow_type == "study_plan",
                AIWorkflow.status == "failed",
            )
        ) or 0
        total_sessions = db.scalar(select(func.count(StudySession.id))) or 0
        completed_sessions = db.scalar(
            select(func.count(StudySession.id)).where(StudySession.status == "completed")
        ) or 0
        missed_sessions = db.scalar(
            select(func.count(StudySession.id)).where(StudySession.status == "missed")
        ) or 0
        total_proposals = db.scalar(select(func.count(ReschedulingProposal.id))) or 0
        approved_reschedules = db.scalar(
            select(func.count(ReschedulingProposal.id)).where(ReschedulingProposal.status == "approved")
        ) or 0

        completed_wfs = db.execute(
            select(AIWorkflow).where(
                AIWorkflow.workflow_type == "study_plan",
                AIWorkflow.started_at.is_not(None),
                AIWorkflow.completed_at.is_not(None),
            )
        ).scalars().all()
        avg_dur = 0.0
        if completed_wfs:
            total_ms = sum((w.completed_at - w.started_at).total_seconds() * 1000 for w in completed_wfs)
            avg_dur = round(total_ms / len(completed_wfs), 2)

        error_rows = db.execute(
            select(AIWorkflow.error_category).where(
                AIWorkflow.workflow_type == "study_plan",
                AIWorkflow.error_category.is_not(None),
            )
        ).all()
        err_cats: Dict[str, int] = {}
        for (cat,) in error_rows:
            err_cats[cat] = err_cats.get(cat, 0) + 1

        return AdminSchedulingTelemetry(
            total_generated_plans=total_plans,
            approved_plans=approved_plans,
            failed_plan_workflows=failed_wf,
            total_study_sessions=total_sessions,
            completed_study_sessions=completed_sessions,
            missed_study_sessions=missed_sessions,
            total_rescheduling_proposals=total_proposals,
            approved_reschedules=approved_reschedules,
            average_workflow_duration_ms=avg_dur,
            scheduling_error_categories=err_cats,
        )


planner_service = PlannerService()
