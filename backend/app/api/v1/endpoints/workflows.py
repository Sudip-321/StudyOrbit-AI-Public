"""
Multi-Agent Workflow Endpoints for StudyOrbit AI (Phase 5).
Provides authenticated routes for initiating, tracking, visualizing, cancelling,
and retrying collaborative LangGraph workflows.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user, require_role
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.workflow import (
    WorkflowStartRequest,
    WorkflowStatusResponse,
    AgentCardStatus,
    InteractiveGraphResponse,
)
from app.services.workflow_service import workflow_service

router = APIRouter(prefix="/workflows", tags=["Multi-Agent AI Workflows"])
settings = get_settings()


@router.post(
    "/start",
    response_model=WorkflowStatusResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=20, window_seconds=60, key_scope="user"))],
    summary="Initiate a collaborative multi-agent AI workflow",
)
def start_workflow(
    request: WorkflowStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Kicks off a collaborative multi-agent workflow (e.g. study_plan, tutoring, assessment).
    Orchestrated with LangGraph and logged to PostgreSQL.
    """
    return workflow_service.start_workflow(db=db, user_id=current_user.id, request=request)


@router.get(
    "",
    response_model=List[WorkflowStatusResponse],
    summary="List past workflows for authenticated student",
)
def list_user_workflows(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return workflow_service.list_user_workflows(db=db, user_id=current_user.id, skip=skip, limit=limit)


@router.get(
    "/agents/status",
    response_model=List[AgentCardStatus],
    summary="Get real-time status cards for all 10 specialized AI agents",
)
def get_agent_statuses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Powers the Live AI Agent Command Center with real execution states from PostgreSQL.
    """
    return workflow_service.get_agent_card_statuses(db=db, user_id=current_user.id)


@router.get(
    "/provider/health",
    summary="Check AI provider connectivity and active model (Admin Only)",
    dependencies=[Depends(require_role(["admin"]))],
)
def check_ai_provider_health(
    current_user: User = Depends(get_current_user),
):
    """
    Returns AI provider status without exposing secrets.
    Strictly protected by Administrator RBAC so internal provider metadata is hidden from students.
    """
    from app.agents.llm_factory import check_ai_provider_connectivity
    return check_ai_provider_connectivity()


@router.get(
    "/{workflow_id}",
    response_model=WorkflowStatusResponse,
    summary="Retrieve workflow execution status and results",
)
def get_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = workflow_service.get_workflow_status(db=db, user_id=current_user.id, workflow_id=workflow_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )
    return res


@router.get(
    "/{workflow_id}/graph",
    response_model=InteractiveGraphResponse,
    summary="Get React Flow graph nodes and edges for workflow visualization",
)
def get_workflow_graph(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return workflow_service.get_interactive_graph(db=db, user_id=current_user.id, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/cancel",
    response_model=WorkflowStatusResponse,
    summary="Cancel a running workflow",
)
def cancel_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = workflow_service.cancel_workflow(db=db, user_id=current_user.id, workflow_id=workflow_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )
    return res


@router.post(
    "/{workflow_id}/retry",
    response_model=WorkflowStatusResponse,
    summary="Retry a failed or completed workflow",
)
def retry_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = workflow_service.retry_workflow(db=db, user_id=current_user.id, workflow_id=workflow_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )
    return res
