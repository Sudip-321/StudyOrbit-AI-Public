"""
Workflow Orchestration Service for StudyOrbit AI (Phase 5).
Manages workflow state, database persistence, agent step execution tracking,
checkpoints, cancellation, retry, agent card status telemetry, and admin metrics.
"""

import uuid
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func, desc
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.workflow import (
    AIWorkflow,
    AgentExecutionRecord,
    WorkflowCheckpoint,
    AIUsageEvent,
)
from app.schemas.workflow import (
    WorkflowStartRequest,
    WorkflowStatusResponse,
    AgentExecutionStepRead,
    AgentCardStatus,
    InteractiveGraphResponse,
    InteractiveGraphNode,
    InteractiveGraphEdge,
    GraphNodePosition,
    AdminAIMonitoringTelemetry,
    AdminAgentExecutionStat,
)
from app.workflows.graph import compiled_workflow_graph
from app.workflows.state import StudyOrbitState

logger = get_logger("studyorbit.services.workflow")

AGENT_METADATA = [
    {
        "agent_id": "supervisor",
        "name": "Supervisor Agent",
        "role_title": "Workflow Orchestrator",
        "responsibility": "Classifies student intent, validates dynamic routing, and coordinates specialized agents.",
        "icon_name": "Cpu",
    },
    {
        "agent_id": "syllabus",
        "name": "Syllabus Agent",
        "role_title": "Academic Curriculum Grounding",
        "responsibility": "Retrieves confirmed curricula, chapters, topics, prerequisites, and marks weightage.",
        "icon_name": "BookOpen",
    },
    {
        "agent_id": "progress",
        "name": "Progress Analyzer Agent",
        "role_title": "Mastery & Diagnostics",
        "responsibility": "Inspects PostgreSQL completion records to identify strong and weak study areas.",
        "icon_name": "TrendingUp",
    },
    {
        "agent_id": "planner",
        "name": "Study Planner Agent",
        "role_title": "Adaptive Scheduling",
        "responsibility": "Generates personalized daily and weekly study routines respecting capacity constraints.",
        "icon_name": "Calendar",
    },
    {
        "agent_id": "revision",
        "name": "Revision Agent",
        "role_title": "Spaced Repetition & Recall",
        "responsibility": "Formulates Day 1 to Day 30 retention intervals and active recall prompts.",
        "icon_name": "RotateCw",
    },
    {
        "agent_id": "plan_validator",
        "name": "Plan Validator Agent",
        "role_title": "Feasibility & Constraint Gatekeeper",
        "responsibility": "Deterministically verifies overlap prevention, daily hour limits, and prerequisite ordering.",
        "icon_name": "CheckCircle2",
    },
    {
        "agent_id": "resource",
        "name": "Resource Recommendation Agent",
        "role_title": "Document RAG Engine",
        "responsibility": "Retrieves student-owned document chunks using PostgreSQL Full-Text Search.",
        "icon_name": "FileText",
    },
    {
        "agent_id": "tutor",
        "name": "AI Personal Tutor Agent",
        "role_title": "Multilingual Academic Mentor",
        "responsibility": "Provides document-grounded explanations in English, Hindi, and Nepali across multiple formats.",
        "icon_name": "GraduationCap",
    },
    {
        "agent_id": "quiz",
        "name": "Quiz Generator Agent",
        "role_title": "Assessment Engine",
        "responsibility": "Creates MCQs, True/False, and short-answer items with protected answer keys.",
        "icon_name": "HelpCircle",
    },
    {
        "agent_id": "exam_strategy",
        "name": "Exam Strategy Agent",
        "role_title": "High-Yield Tactics",
        "responsibility": "Formulates deadline-driven revision phases and workload feasibility advisories.",
        "icon_name": "Target",
    },
]


class WorkflowService:
    """
    Coordinates multi-agent workflow executions and telemetry persistence.
    """

    def start_workflow(self, db: Session, user_id: int, request: WorkflowStartRequest) -> WorkflowStatusResponse:
        workflow_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        # 1. Create initial AIWorkflow record in DB
        wf_record = AIWorkflow(
            id=workflow_id,
            user_id=user_id,
            workflow_type=request.workflow_type,
            status="running",
            request_payload={
                "request_text": request.request_text,
                "subject_id": request.subject_id,
                "topic_id": request.topic_id,
                "parameters": request.parameters,
            },
            summary="Workflow initialized and execution started.",
            started_at=now,
        )
        db.add(wf_record)
        db.commit()

        # 2. Build initial State
        initial_state: StudyOrbitState = {
            "workflow_id": workflow_id,
            "user_id": user_id,
            "workflow_type": request.workflow_type,
            "request_text": request.request_text,
            "subject_id": request.subject_id,
            "topic_id": request.topic_id,
            "parameters": request.parameters,
            "academic_profile": {},
            "syllabus_data": {},
            "progress_data": {},
            "document_chunks": [],
            "plan_proposal": {},
            "validation_result": {
                "is_valid": True,
                "errors": [],
                "warnings": [],
                "retry_count": 0,
                "max_retries": 2,
                "feedback": None,
            },
            "tutor_response": {},
            "assessment_data": {},
            "revision_data": {},
            "exam_strategy_data": {},
            "current_agent": "supervisor",
            "next_agent": "",
            "execution_trace": [],
            "total_tokens": 0,
            "estimated_cost_usd": 0.0,
            "error": None,
            "is_terminated": False,
            "final_result": {},
        }

        # 3. Execute compiled LangGraph workflow
        try:
            final_state = compiled_workflow_graph.invoke(initial_state)

            # Persist execution steps to DB
            trace = final_state.get("execution_trace", [])
            for step_data in trace:
                record = AgentExecutionRecord(
                    workflow_id=workflow_id,
                    user_id=user_id,
                    agent_name=step_data.get("agent_name", "unknown"),
                    step_number=step_data.get("step", 1),
                    status=step_data.get("status", "completed"),
                    input_summary=step_data.get("input_summary", ""),
                    output_summary=step_data.get("output_summary", ""),
                    action_summary=step_data.get("action_summary", ""),
                    duration_ms=step_data.get("duration_ms", 0),
                    tokens_used=step_data.get("tokens_used", 0),
                    error_message=step_data.get("error_message"),
                )
                db.add(record)

            # Checkpoint at graph boundary
            checkpoint = WorkflowCheckpoint(
                workflow_id=workflow_id,
                step_name="finalize",
                state_snapshot={
                    "workflow_type": final_state.get("workflow_type"),
                    "trace_length": len(trace),
                    "summary": f"Completed with {len(trace)} agent execution steps.",
                },
            )
            db.add(checkpoint)

            # Update workflow record
            completed_now = datetime.now(timezone.utc)
            wf_record.status = "completed"
            wf_record.completed_at = completed_now
            wf_record.final_result = final_state.get("final_result")
            wf_record.summary = (
                f"Multi-Agent Workflow '{final_state.get('workflow_type')}' successfully completed "
                f"via {len(trace)} collaborative agent steps."
            )
            db.commit()
            db.refresh(wf_record)

            return self._build_status_response(wf_record)

        except Exception as exc:
            logger.error(f"Workflow {workflow_id} failed: {exc}", exc_info=True)
            wf_record.status = "failed"
            wf_record.error_category = exc.__class__.__name__
            wf_record.error_message = str(exc)
            wf_record.completed_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(wf_record)
            return self._build_status_response(wf_record)

    def get_workflow_status(self, db: Session, user_id: int, workflow_id: str) -> Optional[WorkflowStatusResponse]:
        wf = db.query(AIWorkflow).filter(
            AIWorkflow.id == workflow_id, AIWorkflow.user_id == user_id
        ).first()
        if not wf:
            return None
        return self._build_status_response(wf)

    def list_user_workflows(
        self, db: Session, user_id: int, skip: int = 0, limit: int = 20
    ) -> List[WorkflowStatusResponse]:
        workflows = (
            db.query(AIWorkflow)
            .filter(AIWorkflow.user_id == user_id)
            .order_by(desc(AIWorkflow.created_at))
            .offset(skip)
            .limit(limit)
            .all()
        )
        return [self._build_status_response(w) for w in workflows]

    def cancel_workflow(self, db: Session, user_id: int, workflow_id: str) -> Optional[WorkflowStatusResponse]:
        wf = db.query(AIWorkflow).filter(
            AIWorkflow.id == workflow_id, AIWorkflow.user_id == user_id
        ).first()
        if not wf:
            return None
        if wf.status in ("running", "pending"):
            wf.status = "cancelled"
            wf.completed_at = datetime.now(timezone.utc)
            wf.summary = "Workflow was cancelled by the student."
            db.commit()
            db.refresh(wf)
        return self._build_status_response(wf)

    def retry_workflow(self, db: Session, user_id: int, workflow_id: str) -> Optional[WorkflowStatusResponse]:
        old_wf = db.query(AIWorkflow).filter(
            AIWorkflow.id == workflow_id, AIWorkflow.user_id == user_id
        ).first()
        if not old_wf:
            return None

        # Create new request using old workflow payload
        req_payload = old_wf.request_payload or {}
        req = WorkflowStartRequest(
            workflow_type=old_wf.workflow_type,
            request_text=req_payload.get("request_text", "Retry workflow"),
            subject_id=req_payload.get("subject_id"),
            topic_id=req_payload.get("topic_id"),
            parameters=req_payload.get("parameters", {}),
        )
        new_res = self.start_workflow(db=db, user_id=user_id, request=req)
        return new_res

    def _is_non_sensitive_demo(self, wf: Optional[AIWorkflow]) -> bool:
        if not wf:
            return False
        payload = getattr(wf, "request_payload", None) or {}
        return bool(payload.get("is_admin_demo") or wf.workflow_type == "admin_demo")

    def get_agent_card_statuses(
        self, db: Session, user_id: Optional[int] = None, redact_private: bool = False
    ) -> List[AgentCardStatus]:
        """
        Retrieves real-time status and telemetry for all 10 agents.
        Feeds Live AI Agent Command Center with genuine DB records,
        clearly separating current worker status ('idle'/'running') from last_execution_status.
        When user_id is None (Admin system-wide view) and redact_private is True,
        non-demo student query summaries are sanitized.
        """
        meta_by_id = {m["agent_id"]: m for m in AGENT_METADATA}
        cards = []
        for meta in AGENT_METADATA:
            agent_id = meta["agent_id"]

            record_q = db.query(AgentExecutionRecord).filter(
                AgentExecutionRecord.agent_name == agent_id
            )
            count_q = db.query(func.count(AgentExecutionRecord.id)).filter(
                AgentExecutionRecord.agent_name == agent_id
            )
            if user_id is not None:
                record_q = record_q.filter(AgentExecutionRecord.user_id == user_id)
                count_q = count_q.filter(AgentExecutionRecord.user_id == user_id)

            last_record = record_q.order_by(desc(AgentExecutionRecord.started_at), desc(AgentExecutionRecord.id)).first()
            total_execs = count_q.scalar() or 0

            if last_record:
                current_status = "running" if last_record.status == "running" else "idle"
                last_exec_status = last_record.status or "completed"
                last_active = last_record.completed_at or last_record.started_at
                last_duration = last_record.duration_ms or 0
                current_wf = last_record.workflow_id

                is_demo = False
                if redact_private and last_record.workflow_id:
                    wf = db.query(AIWorkflow).filter(AIWorkflow.id == last_record.workflow_id).first()
                    is_demo = self._is_non_sensitive_demo(wf)

                if redact_private and not is_demo:
                    action_summary = f"{meta['role_title']} completed anonymized platform step."
                else:
                    action_summary = last_record.action_summary or meta["responsibility"]
            else:
                current_status = "idle"
                last_exec_status = "never_run"
                last_active = None
                last_duration = 0
                action_summary = "Ready for instructions."
                current_wf = None

            cards.append(
                AgentCardStatus(
                    agent_id=agent_id,
                    name=meta["name"],
                    role_title=meta["role_title"],
                    responsibility=meta["responsibility"],
                    icon_name=meta["icon_name"],
                    status=current_status,
                    last_execution_status=last_exec_status,
                    current_workflow_id=current_wf,
                    last_active_at=last_active,
                    last_duration_ms=last_duration,
                    action_summary=action_summary,
                    total_executions=total_execs,
                )
            )

        return cards

    def list_admin_workflows(
        self, db: Session, skip: int = 0, limit: int = 30
    ) -> List[WorkflowStatusResponse]:
        """Lists system-wide workflows for Admin Command Center with student PII redacted."""
        workflows = (
            db.query(AIWorkflow)
            .order_by(desc(AIWorkflow.created_at))
            .offset(skip)
            .limit(limit)
            .all()
        )
        return [
            self._build_status_response(w, redact_private=not self._is_non_sensitive_demo(w))
            for w in workflows
        ]

    def get_admin_interactive_graph(
        self, db: Session, workflow_id: Optional[str] = None
    ) -> InteractiveGraphResponse:
        """Admin-scoped graph topology and execution trace with student PII redacted."""
        if not workflow_id:
            return self.get_interactive_graph(db=db, user_id=None, workflow_id=None, redact_private=True)
        wf = db.query(AIWorkflow).filter(AIWorkflow.id == workflow_id).first()
        if not wf:
            return self.get_interactive_graph(db=db, user_id=None, workflow_id=None, redact_private=True)
        return self.get_interactive_graph(
            db=db,
            user_id=None,
            workflow_id=workflow_id,
            redact_private=not self._is_non_sensitive_demo(wf),
        )

    def start_admin_demo_workflow(
        self, db: Session, admin_user_id: int, request: WorkflowStartRequest
    ) -> WorkflowStatusResponse:
        """Executes a curated non-sensitive project demonstration workflow via LangGraph."""
        params = dict(request.parameters or {})
        params["is_admin_demo"] = True
        demo_request = WorkflowStartRequest(
            workflow_type=request.workflow_type,
            request_text=request.request_text,
            subject_id=request.subject_id,
            topic_id=request.topic_id,
            parameters=params,
        )
        res = self.start_workflow(db=db, user_id=admin_user_id, request=demo_request)
        wf = db.query(AIWorkflow).filter(AIWorkflow.id == res.workflow_id).first()
        if wf:
            payload = dict(wf.request_payload or {})
            payload["is_admin_demo"] = True
            wf.request_payload = payload
            db.commit()
            db.refresh(wf)
            return self._build_status_response(wf, redact_private=False)
        return res

    def retry_admin_workflow(
        self, db: Session, admin_user_id: int, workflow_id: str
    ) -> Optional[WorkflowStatusResponse]:
        """Retries a workflow from Admin Command Center while preserving privacy redaction for student runs."""
        old_wf = db.query(AIWorkflow).filter(AIWorkflow.id == workflow_id).first()
        if not old_wf:
            return None
        if not self._is_non_sensitive_demo(old_wf):
            safe_req = WorkflowStartRequest(
                workflow_type=old_wf.workflow_type if old_wf.workflow_type in ("study_plan", "tutor", "quiz", "assessment", "revision", "exam_strategy") else "study_plan",
                request_text=f"System verification replay for {old_wf.workflow_type} pipeline.",
                parameters={"is_admin_demo": True, "replayed_from": workflow_id},
            )
            return self.start_admin_demo_workflow(db=db, admin_user_id=admin_user_id, request=safe_req)
        return self.start_admin_demo_workflow(
            db=db,
            admin_user_id=admin_user_id,
            request=WorkflowStartRequest(
                workflow_type=old_wf.workflow_type,
                request_text=(old_wf.request_payload or {}).get("request_text", "Demo replay"),
                parameters=old_wf.request_payload or {},
            ),
        )

    def get_interactive_graph(
        self,
        db: Session,
        user_id: Optional[int] = None,
        workflow_id: Optional[str] = None,
        redact_private: bool = False,
    ) -> InteractiveGraphResponse:
        """
        Generates spacious, non-overlapping visual graph nodes and edges for visualization.
        """
        trace_steps = []
        wf_type = "study_plan"
        wf_status = "idle"
        meta_by_id = {m["agent_id"]: m for m in AGENT_METADATA}

        if workflow_id:
            wf_q = db.query(AIWorkflow).filter(AIWorkflow.id == workflow_id)
            if user_id is not None:
                wf_q = wf_q.filter(AIWorkflow.user_id == user_id)
            wf = wf_q.first()
            if wf:
                wf_type = wf.workflow_type
                wf_status = wf.status
                is_demo = self._is_non_sensitive_demo(wf)
                records = (
                    db.query(AgentExecutionRecord)
                    .filter(AgentExecutionRecord.workflow_id == workflow_id)
                    .order_by(AgentExecutionRecord.step_number)
                    .all()
                )
                for r in records:
                    safe_summary = (
                        f"{meta_by_id.get(r.agent_name, {}).get('role_title', r.agent_name)} executed anonymized step."
                        if (redact_private and not is_demo)
                        else (r.action_summary or "")
                    )
                    trace_steps.append(
                        {
                            "agent_name": r.agent_name,
                            "status": r.status,
                            "action_summary": safe_summary,
                            "duration_ms": r.duration_ms,
                            "step": r.step_number,
                        }
                    )

        completed_agents = {s["agent_name"]: s for s in trace_steps if s["status"] == "completed"}

        # Spacious 2D layout coordinates (node width = 230px, min 70px horizontal & 60px vertical clearance)
        layout_positions = {
            "supervisor": {"x": 490, "y": 40},
            "syllabus": {"x": 40, "y": 200},
            "resource": {"x": 940, "y": 200},
            "progress": {"x": 40, "y": 370},
            "exam_strategy": {"x": 640, "y": 370},
            "planner": {"x": 40, "y": 540},
            "revision": {"x": 340, "y": 540},
            "quiz": {"x": 640, "y": 540},
            "tutor": {"x": 940, "y": 540},
            "plan_validator": {"x": 190, "y": 710},
            "finalize": {"x": 490, "y": 870},
        }

        nodes = []
        for meta in AGENT_METADATA:
            a_id = meta["agent_id"]
            pos = layout_positions.get(a_id, {"x": 350, "y": 300})
            is_done = a_id in completed_agents
            step_info = completed_agents.get(a_id, {})

            nodes.append(
                InteractiveGraphNode(
                    id=a_id,
                    label=meta["name"],
                    agent_name=a_id,
                    status="completed" if is_done else "idle",
                    icon=meta["icon_name"],
                    action_summary=step_info.get("action_summary", meta["responsibility"]),
                    duration_ms=step_info.get("duration_ms", 0),
                    position=GraphNodePosition(x=pos["x"], y=pos["y"]),
                )
            )

        # Append finalize node
        finalize_pos = layout_positions["finalize"]
        nodes.append(
            InteractiveGraphNode(
                id="finalize",
                label="Finalized Result",
                agent_name="finalize",
                status="completed" if wf_status == "completed" else "idle",
                icon="Flag",
                action_summary="Consolidates validated agent outputs into student payload.",
                duration_ms=5,
                position=GraphNodePosition(x=finalize_pos["x"], y=finalize_pos["y"]),
            )
        )

        # Directional edges connecting nodes
        edges = [
            InteractiveGraphEdge(id="e-sup-syl", source="supervisor", target="syllabus", label="Curriculum", is_active=True),
            InteractiveGraphEdge(id="e-sup-res", source="supervisor", target="resource", label="Document Search", is_active=True),
            InteractiveGraphEdge(id="e-syl-prog", source="syllabus", target="progress", label="Topics", is_active=True),
            InteractiveGraphEdge(id="e-prog-plan", source="progress", target="planner", label="Gaps", is_active=True),
            InteractiveGraphEdge(id="e-plan-rev", source="planner", target="revision", label="Schedule", is_active=True),
            InteractiveGraphEdge(id="e-rev-val", source="revision", target="plan_validator", label="Verify", is_active=True),
            InteractiveGraphEdge(id="e-val-plan", source="plan_validator", target="planner", label="Retry Loop", is_conditional=True),
            InteractiveGraphEdge(id="e-val-fin", source="plan_validator", target="finalize", label="Approved", is_active=True),
            InteractiveGraphEdge(id="e-res-tut", source="resource", target="tutor", label="Chunks", is_active=True),
            InteractiveGraphEdge(id="e-tut-fin", source="tutor", target="finalize", label="Explanation", is_active=True),
            InteractiveGraphEdge(id="e-prog-quiz", source="progress", target="quiz", label="Weak Topics", is_active=True),
            InteractiveGraphEdge(id="e-quiz-fin", source="quiz", target="finalize", label="Assessment", is_active=True),
            InteractiveGraphEdge(id="e-syl-exam", source="syllabus", target="exam_strategy", label="Weightage", is_active=True),
            InteractiveGraphEdge(id="e-exam-fin", source="exam_strategy", target="finalize", label="Strategy", is_active=True),
        ]

        return InteractiveGraphResponse(
            workflow_id=workflow_id or "live",
            workflow_type=wf_type,
            status=wf_status,
            nodes=nodes,
            edges=edges,
            current_agent="finalize" if wf_status == "completed" else "supervisor",
            execution_trace=trace_steps,
        )

    def get_admin_telemetry(self, db: Session) -> AdminAIMonitoringTelemetry:
        """
        Calculates aggregate statistics for Admin AI Monitoring.
        Strictly aggregated, zero privacy leakage of student prompts or documents.
        """
        from app.core.config import get_settings
        settings = get_settings()

        total_wf = db.query(func.count(AIWorkflow.id)).scalar() or 0
        success_wf = db.query(func.count(AIWorkflow.id)).filter(AIWorkflow.status == "completed").scalar() or 0
        failed_wf = db.query(func.count(AIWorkflow.id)).filter(AIWorkflow.status == "failed").scalar() or 0
        running_wf = db.query(func.count(AIWorkflow.id)).filter(AIWorkflow.status == "running").scalar() or 0
        cancelled_wf = db.query(func.count(AIWorkflow.id)).filter(AIWorkflow.status == "cancelled").scalar() or 0

        total_tokens = db.query(func.sum(AIWorkflow.total_tokens)).scalar() or 0
        total_cost = db.query(func.sum(AIWorkflow.estimated_cost_usd)).scalar() or 0.0

        # Agent breakdown
        agent_stats = []
        for meta in AGENT_METADATA:
            a_name = meta["agent_id"]
            tot = db.query(func.count(AgentExecutionRecord.id)).filter(AgentExecutionRecord.agent_name == a_name).scalar() or 0
            succ = db.query(func.count(AgentExecutionRecord.id)).filter(AgentExecutionRecord.agent_name == a_name, AgentExecutionRecord.status == "completed").scalar() or 0
            fail = db.query(func.count(AgentExecutionRecord.id)).filter(AgentExecutionRecord.agent_name == a_name, AgentExecutionRecord.status == "failed").scalar() or 0
            avg_dur = db.query(func.avg(AgentExecutionRecord.duration_ms)).filter(AgentExecutionRecord.agent_name == a_name).scalar() or 0.0
            tok = db.query(func.sum(AgentExecutionRecord.tokens_used)).filter(AgentExecutionRecord.agent_name == a_name).scalar() or 0

            agent_stats.append(
                AdminAgentExecutionStat(
                    agent_name=meta["name"],
                    total_executions=tot,
                    successful_executions=succ,
                    failed_executions=fail,
                    avg_duration_ms=round(float(avg_dur), 1),
                    total_tokens=tok,
                )
            )

        # Recent error categories
        err_query = (
            db.query(AIWorkflow.error_category, func.count(AIWorkflow.id))
            .filter(AIWorkflow.error_category.isnot(None))
            .group_by(AIWorkflow.error_category)
            .all()
        )
        recent_errors = {cat: count for cat, count in err_query if cat}

        return AdminAIMonitoringTelemetry(
            total_workflows=total_wf,
            successful_workflows=success_wf,
            failed_workflows=failed_wf,
            running_workflows=running_wf,
            cancelled_workflows=cancelled_wf,
            total_tokens_consumed=total_tokens,
            estimated_total_cost_usd=round(float(total_cost), 4),
            ai_provider=settings.AI_PROVIDER,
            ai_model=settings.GEMINI_MODEL,
            provider_connectivity="healthy" if settings.GEMINI_API_KEY else "offline",
            agent_telemetry=agent_stats,
            recent_error_categories=recent_errors,
        )

    def _build_status_response(
        self, wf: AIWorkflow, redact_private: bool = False
    ) -> WorkflowStatusResponse:
        meta_by_id = {m["agent_id"]: m for m in AGENT_METADATA}
        steps = []
        steps_duration_sum = 0
        for r in getattr(wf, "execution_records", []):
            dur = max(0, r.duration_ms or 0)
            steps_duration_sum += dur
            safe_summary = (
                f"{meta_by_id.get(r.agent_name, {}).get('role_title', r.agent_name)} completed anonymized step."
                if redact_private
                else r.action_summary
            )
            steps.append(
                AgentExecutionStepRead(
                    step_number=r.step_number,
                    agent_name=r.agent_name,
                    status=r.status,
                    action_summary=safe_summary,
                    duration_ms=dur,
                    tokens_used=r.tokens_used,
                    error_message=r.error_message,
                    started_at=r.started_at,
                    completed_at=r.completed_at,
                )
            )

        wall_ms = 0
        if wf.started_at and wf.completed_at:
            s_at = wf.started_at if wf.started_at.tzinfo else wf.started_at.replace(tzinfo=timezone.utc)
            c_at = wf.completed_at if wf.completed_at.tzinfo else wf.completed_at.replace(tzinfo=timezone.utc)
            wall_ms = max(0, int((c_at - s_at).total_seconds() * 1000))

        total_duration_ms = wall_ms if wall_ms > 0 else (steps_duration_sum if steps_duration_sum > 0 else None)

        summary_text = (
            f"Anonymized {wf.workflow_type} workflow ({len(steps)} steps) — student content hidden."
            if redact_private
            else wf.summary
        )

        return WorkflowStatusResponse(
            workflow_id=wf.id,
            user_id=0 if redact_private else wf.user_id,
            workflow_type=wf.workflow_type,
            status=wf.status,
            summary=summary_text,
            total_tokens=wf.total_tokens,
            estimated_cost_usd=wf.estimated_cost_usd,
            error_category=wf.error_category,
            error_message=wf.error_message,
            retry_count=wf.retry_count,
            created_at=wf.created_at,
            started_at=wf.started_at,
            completed_at=wf.completed_at,
            total_duration_ms=total_duration_ms,
            execution_steps=steps,
            final_result=None if redact_private else wf.final_result,
        )


workflow_service = WorkflowService()
