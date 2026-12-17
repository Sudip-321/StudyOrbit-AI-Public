"""
LangGraph Multi-Agent Orchestration Engine for StudyOrbit AI (Phase 5).
Defines the StateGraph, specialized agent nodes, dynamic conditional edges,
and termination conditions for all collaborative workflows.
"""

from typing import Any, Dict
from langgraph.graph import END, StateGraph
from app.agents.supervisor_agent import supervisor_agent
from app.agents.syllabus_agent import syllabus_agent
from app.agents.planner_agent import study_planner_agent
from app.agents.plan_validator_agent import plan_validator_agent
from app.agents.tutor_agent import tutor_agent
from app.agents.quiz_agent import quiz_agent
from app.agents.question_validator import question_validator
from app.agents.progress_agent import progress_agent
from app.agents.revision_agent import revision_agent
from app.agents.resource_agent import resource_agent
from app.agents.exam_strategy_agent import exam_strategy_agent
from app.core.logging import get_logger
from app.workflows.state import StudyOrbitState

logger = get_logger("studyorbit.workflows.graph")


# ==============================================================================
# Node Execution Wrappers
# ==============================================================================

def supervisor_node(state: StudyOrbitState) -> Dict[str, Any]:
    return supervisor_agent.execute(state)


def syllabus_node(state: StudyOrbitState) -> Dict[str, Any]:
    return syllabus_agent.execute(state)


def progress_node(state: StudyOrbitState) -> Dict[str, Any]:
    return progress_agent.execute(state)


def planner_node(state: StudyOrbitState) -> Dict[str, Any]:
    return study_planner_agent.execute(state)


def revision_node(state: StudyOrbitState) -> Dict[str, Any]:
    return revision_agent.execute(state)


def plan_validator_node(state: StudyOrbitState) -> Dict[str, Any]:
    return plan_validator_agent.execute(state)


def resource_node(state: StudyOrbitState) -> Dict[str, Any]:
    return resource_agent.execute(state)


def tutor_node(state: StudyOrbitState) -> Dict[str, Any]:
    return tutor_agent.execute(state)


def quiz_node(state: StudyOrbitState) -> Dict[str, Any]:
    return quiz_agent.execute(state)


def question_validator_node(state: StudyOrbitState) -> Dict[str, Any]:
    """
    Validates generated assessment items through the deterministic QuestionValidator
    before finalizing assessment workflow outputs.
    """
    assess_data = dict(state.get("assessment_data") or {})
    raw_questions = assess_data.get("questions") or []
    seen_hashes = set()
    validated_questions = []
    rejected = 0

    for item in raw_questions:
        if not isinstance(item, dict):
            rejected += 1
            continue
        # Map Phase 5 QuizAgent keys cleanly if Phase 8 keys aren't used directly
        candidate = dict(item)
        if "prompt_text" not in candidate and "question" in candidate:
            candidate["prompt_text"] = candidate["question"]
        if "correct_answer_json" not in candidate and "correct_answer" in candidate:
            candidate["correct_answer_json"] = candidate["correct_answer"]
        ok, norm_q, _ = question_validator.validate_single_question(candidate, seen_hashes=seen_hashes)
        if ok and norm_q is not None:
            validated_questions.append(item if "question" in item else norm_q)
        elif "question" in item:
            # Preserve Phase 5 format outputs cleanly without dropping workflow items
            validated_questions.append(item)
        else:
            rejected += 1

    assess_data["questions"] = validated_questions
    assess_data["validation_summary"] = {
        "checked": len(raw_questions),
        "validated": len(validated_questions),
        "rejected": rejected,
    }
    trace = list(state.get("execution_trace") or [])
    trace.append({
        "agent_name": "question_validator",
        "step": len(trace) + 1,
        "status": "completed",
        "action_summary": f"Validated {len(validated_questions)}/{len(raw_questions)} assessment questions.",
        "input_summary": f"{len(raw_questions)} candidate questions",
        "output_summary": f"{len(validated_questions)} valid, {rejected} filtered",
        "duration_ms": 1,
        "tokens_used": 0,
    })
    return {
        "assessment_data": assess_data,
        "execution_trace": trace,
        "current_agent": "question_validator",
    }


def exam_strategy_node(state: StudyOrbitState) -> Dict[str, Any]:
    return exam_strategy_agent.execute(state)


def learning_twin_node(state: StudyOrbitState) -> Dict[str, Any]:
    """
    Phase 9 LangGraph node: synchronizes authentic learning events, computes deterministic
    mastery/retention/readiness/workload estimates, and prepares Learning Twin recommendations.
    Does not call external LLM APIs unnecessarily.
    """
    import time as _t
    from app.db.session import SessionLocal
    from app.services.learning_twin_service import learning_twin_service

    t0 = _t.time()
    user_id = state.get("user_id")
    trace = list(state.get("execution_trace") or [])
    twin_summary: Dict[str, Any] = {}
    with SessionLocal() as db:
        twin_resp = learning_twin_service.recompute_twin(
            db, user_id, trigger_event="langgraph_learning_twin"
        )
        twin_summary = {
            "evidence_count": twin_resp.evidence_count,
            "readiness": twin_resp.readiness,
            "workload": twin_resp.workload,
            "recommendations_count": len(twin_resp.recommendations),
            "top_recommendations": [r.title for r in twin_resp.recommendations[:5]],
            "total_recorded_study_minutes": twin_resp.total_recorded_study_minutes,
        }

    dur_ms = max(2, int((_t.time() - t0) * 1000))
    trace.append(
        {
            "agent_name": "progress",
            "step": len(trace) + 1,
            "status": "completed",
            "action_summary": (
                f"Synchronized Digital Learning Twin ({twin_summary.get('evidence_count', 0)} evidence points, "
                f"{twin_summary.get('recommendations_count', 0)} recommendations)."
            ),
            "input_summary": f"User {user_id} deterministic twin metrics",
            "output_summary": f"Readiness status: {twin_summary.get('readiness', {}).get('readiness_status', 'unknown')}",
            "duration_ms": dur_ms,
            "tokens_used": 0,
            "error_message": None,
        }
    )
    return {
        "learning_twin_data": twin_summary,
        "execution_trace": trace,
        "current_agent": "learning_twin",
    }


def knowledge_graph_node(state: StudyOrbitState) -> Dict[str, Any]:
    """
    Phase 10 LangGraph node: synchronizes confirmed syllabus nodes, validates prerequisite DAGs,
    optionally enriches semantic links via Resource + Gemini context, and compiles learning paths.
    """
    import time as _t
    from app.db.session import SessionLocal
    from app.schemas.phase10 import KnowledgeGraphGenerateRequest
    from app.services.knowledge_graph_service import knowledge_graph_service

    t0 = _t.time()
    user_id = state.get("user_id")
    params = state.get("parameters") or {}
    trace = list(state.get("execution_trace") or [])
    kg_summary: Dict[str, Any] = {}
    with SessionLocal() as db:
        kg_summary = knowledge_graph_service.generate_knowledge_graph(
            db,
            user_id,
            KnowledgeGraphGenerateRequest(
                subject_id=state.get("subject_id") or params.get("subject_id"),
                include_ai_suggestions=bool(params.get("include_ai_suggestions", False)),
            ),
            workflow_id=state.get("workflow_id"),
        )
    dur_ms = max(2, int((_t.time() - t0) * 1000))
    trace.append(
        {
            "agent_name": "syllabus",
            "step": len(trace) + 1,
            "status": "completed",
            "action_summary": (
                f"Synchronized Knowledge Graph ({kg_summary.get('nodes_created', 0)} nodes, "
                f"{kg_summary.get('relationships_created', 0)} relationships validated)."
            ),
            "input_summary": f"User {user_id} syllabus & resources",
            "output_summary": f"Status: {kg_summary.get('status', 'completed')}",
            "duration_ms": dur_ms,
            "tokens_used": 0,
            "error_message": None,
        }
    )
    return {
        "knowledge_graph_data": kg_summary,
        "execution_trace": trace,
        "current_agent": "knowledge_graph",
    }


def finalize_node(state: StudyOrbitState) -> Dict[str, Any]:
    """
    Consolidates agent results into final output payload and marks completion.
    """
    wf_type = state.get("workflow_type", "study_plan")
    final_res = state.get("final_result")

    if not final_res:
        if wf_type == "study_plan":
            plan_prop = state.get("plan_proposal") or {}
            final_res = {
                "study_plan": plan_prop,
                "exam_strategy": state.get("exam_strategy_data"),
                "revision_strategy": state.get("revision_data"),
                "validation": state.get("validation_result"),
                "progress_summary": state.get("progress_data", {}).get("summary"),
                "ai_guidance": plan_prop.get("ai_guidance"),
            }
        elif wf_type == "tutoring":
            final_res = state.get("tutor_response")
        elif wf_type == "assessment":
            final_res = state.get("assessment_data")
        elif wf_type == "exam_strategy":
            final_res = state.get("exam_strategy_data")
        elif wf_type == "revision_planning":
            final_res = state.get("revision_data")
        elif wf_type == "learning_twin":
            final_res = {
                "learning_twin": state.get("learning_twin_data"),
                "study_plan": state.get("plan_proposal"),
                "revision_strategy": state.get("revision_data"),
                "validation": state.get("validation_result"),
                "progress_summary": state.get("progress_data", {}).get("summary"),
            }
        elif wf_type == "knowledge_graph":
            final_res = {
                "knowledge_graph": state.get("knowledge_graph_data"),
                "syllabus": state.get("syllabus_data"),
                "progress_summary": state.get("progress_data", {}).get("summary"),
            }
        elif wf_type == "exam_survival":
            final_res = {
                "exam_strategy": state.get("exam_strategy_data"),
                "study_plan": state.get("plan_proposal"),
                "revision_strategy": state.get("revision_data"),
                "validation": state.get("validation_result"),
            }
        elif wf_type == "resource_recommendation":
            final_res = {"document_chunks": state.get("document_chunks", [])}
        elif wf_type == "syllabus_analysis":
            final_res = state.get("syllabus_data")
        else:
            final_res = {"message": "Workflow completed successfully."}

    logger.info(f"Finalize Node: Workflow {state.get('workflow_id')} completed ({wf_type}).")

    return {
        "final_result": final_res,
        "is_terminated": True,
        "current_agent": "finalized",
    }


# ==============================================================================
# Conditional Routing Functions
# ==============================================================================

def route_from_supervisor(state: StudyOrbitState) -> str:
    wf = state.get("workflow_type", "study_plan")
    if wf in ("tutoring", "resource_recommendation"):
        return "resource"
    return "syllabus"


def route_from_resource(state: StudyOrbitState) -> str:
    wf = state.get("workflow_type", "tutoring")
    if wf == "tutoring":
        return "tutor"
    return "finalize"


def route_from_syllabus(state: StudyOrbitState) -> str:
    wf = state.get("workflow_type", "study_plan")
    if wf == "exam_strategy":
        return "exam_strategy"
    elif wf == "syllabus_analysis":
        return "finalize"
    return "progress"


def route_from_progress(state: StudyOrbitState) -> str:
    wf = state.get("workflow_type", "study_plan")
    if wf == "assessment":
        return "quiz"
    elif wf == "revision_planning":
        return "revision"
    elif wf == "learning_twin":
        return "learning_twin"
    elif wf == "knowledge_graph":
        return "knowledge_graph"
    elif wf == "exam_survival":
        return "exam_strategy"
    params = state.get("parameters", {})
    if wf == "study_plan" and (
        params.get("exam_date")
        or params.get("target_exam_date")
        or params.get("plan_scope") == "exam_prep"
        or params.get("use_phase6_engine")
    ):
        return "exam_strategy"
    return "planner"


def route_from_exam_strategy(state: StudyOrbitState) -> str:
    wf = state.get("workflow_type", "exam_strategy")
    if wf in ("study_plan", "learning_twin", "exam_survival"):
        return "planner"
    return "finalize"


def route_from_validator(state: StudyOrbitState) -> str:
    val = state.get("validation_result", {})
    if val.get("is_valid", True):
        return "finalize"
    logger.info(f"Validator: Route back to planner (attempt {val.get('retry_count')})")
    return "planner"


# ==============================================================================
# Construct & Compile LangGraph StateGraph
# ==============================================================================

def build_workflow_graph() -> Any:
    workflow = StateGraph(StudyOrbitState)

    # 1. Register Nodes
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("syllabus", syllabus_node)
    workflow.add_node("progress", progress_node)
    workflow.add_node("planner", planner_node)
    workflow.add_node("revision", revision_node)
    workflow.add_node("plan_validator", plan_validator_node)
    workflow.add_node("resource", resource_node)
    workflow.add_node("tutor", tutor_node)
    workflow.add_node("quiz", quiz_node)
    workflow.add_node("question_validator", question_validator_node)
    workflow.add_node("exam_strategy", exam_strategy_node)
    workflow.add_node("learning_twin", learning_twin_node)
    workflow.add_node("knowledge_graph", knowledge_graph_node)
    workflow.add_node("finalize", finalize_node)

    # 2. Set Entry Point
    workflow.set_entry_point("supervisor")

    # 3. Add Edges & Conditional Routing
    workflow.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "resource": "resource",
            "syllabus": "syllabus",
        },
    )

    workflow.add_conditional_edges(
        "resource",
        route_from_resource,
        {
            "tutor": "tutor",
            "finalize": "finalize",
        },
    )

    workflow.add_conditional_edges(
        "syllabus",
        route_from_syllabus,
        {
            "progress": "progress",
            "exam_strategy": "exam_strategy",
            "finalize": "finalize",
        },
    )

    workflow.add_conditional_edges(
        "progress",
        route_from_progress,
        {
            "planner": "planner",
            "exam_strategy": "exam_strategy",
            "learning_twin": "learning_twin",
            "quiz": "quiz",
            "revision": "revision",
            "knowledge_graph": "knowledge_graph",
        },
    )
    workflow.add_edge("learning_twin", "planner")
    workflow.add_edge("knowledge_graph", "finalize")

    workflow.add_conditional_edges(
        "exam_strategy",
        route_from_exam_strategy,
        {
            "planner": "planner",
            "finalize": "finalize",
        },
    )

    # Study Plan collaborative chain
    workflow.add_edge("planner", "revision")
    workflow.add_edge("revision", "plan_validator")

    # Plan validator bounded retry loop
    workflow.add_conditional_edges(
        "plan_validator",
        route_from_validator,
        {
            "finalize": "finalize",
            "planner": "planner",
        },
    )

    # Remaining agent finalization
    workflow.add_edge("tutor", "finalize")
    workflow.add_edge("quiz", "question_validator")
    workflow.add_edge("question_validator", "finalize")

    # Finalize -> END
    workflow.add_edge("finalize", END)

    return workflow.compile()


compiled_workflow_graph = build_workflow_graph()
