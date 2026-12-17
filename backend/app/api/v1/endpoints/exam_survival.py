"""
FastAPI Endpoints for StudyOrbit AI Phase 10:
- Exam Survival Mode configuration, emergency plan generation, approval & self-healing
- Last-Minute Revision Kits (EN/HI/NE + Academic Notebook integration)
- Previous Exam Paper & Recurring Question Analysis
- Advanced Focus Mode & Academic Productivity workspace
- Branded A4 PDF report exports with strict student ownership
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.phase10 import (
    AdvancedFocusSessionResponse,
    AdvancedFocusStartRequest,
    AdvancedFocusUpdateRequest,
    AnalyzePastPaperRequest,
    ExamSurvivalGenerateRequest,
    ExamSurvivalPlanResponse,
    PastPaperAnalysisResponse,
    RecurringQuestionAnalysisResponse,
    RevisionKitGenerateRequest,
    RevisionKitResponse,
)
from app.services.exam_survival_service import exam_survival_service
from app.services.export_service import export_service
from app.services.focus_mode_service import focus_mode_service
from app.services.past_paper_service import past_paper_service

router = APIRouter(tags=["Phase 10: Exam Survival, Past Papers & Advanced Focus Mode"])


# ==============================================================================
# Exam Survival Mode & Revision Kits
# ==============================================================================

@router.get("/exam-survival/config", summary="Get student defaults, saved examinations, subjects & past papers")
def get_exam_survival_config(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return exam_survival_service.get_configuration_defaults(db, current_user.id)


@router.get("/exam-survival/plans", response_model=List[ExamSurvivalPlanResponse], summary="List saved Exam Survival plans")
def list_exam_survival_plans(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return exam_survival_service.list_survival_plans(db, current_user.id)


@router.post(
    "/exam-survival/plans",
    response_model=ExamSurvivalPlanResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Generate realistic Exam Survival emergency study plan",
)
def generate_exam_survival_plan(
    req: ExamSurvivalGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return exam_survival_service.generate_survival_plan(db, current_user.id, req)


@router.post("/exam-survival/plans/{plan_id}/approve", summary="Approve proposed Exam Survival schedule into Study Planner")
def approve_exam_survival_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return exam_survival_service.approve_survival_plan(db, current_user.id, plan_id)


@router.post("/exam-survival/plans/{plan_id}/self-heal", response_model=ExamSurvivalPlanResponse, summary="Self-heal & recalculate Exam Survival plan preserving completed/locked sessions")
def self_heal_exam_survival_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return exam_survival_service.self_heal_survival_plan(db, current_user.id, plan_id)


@router.get("/exam-survival/revision-kits", response_model=List[RevisionKitResponse], summary="List generated Last-Minute Revision Kits")
def list_revision_kits(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return exam_survival_service.list_revision_kits(db, current_user.id)


@router.post(
    "/exam-survival/revision-kits",
    response_model=RevisionKitResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Generate Last-Minute Revision Kit (EN/HI/NE)",
)
def generate_revision_kit(
    req: RevisionKitGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return exam_survival_service.generate_revision_kit(db, current_user.id, req)


@router.post("/exam-survival/export/pdf", status_code=status.HTTP_201_CREATED, summary="Export Exam Survival plan, checklist, revision kit, formulas, or past paper report as PDF")
def export_survival_pdf(
    export_type: str = Query(
        "exam_survival_plan",
        pattern="^(exam_survival_plan|priority_checklist|revision_kit|formula_sheet|practice_questions)$",
    ),
    target_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = exam_survival_service.export_survival_pdf(db, current_user.id, export_type=export_type, target_id=target_id)
    return {
        "export_id": rec.id,
        "filename": rec.filename,
        "file_size_bytes": rec.file_size_bytes,
        "download_url": f"/api/v1/exam-survival/exports/{rec.id}/download",
    }


@router.get("/exam-survival/exports/{export_id}/download", summary="Download student-owned Exam Survival PDF report")
def download_survival_pdf(
    export_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec, path = export_service.get_owned_export_file(db, current_user.id, export_id)
    return FileResponse(path=str(path), filename=rec.filename, media_type="application/pdf")


# ==============================================================================
# Previous Exam Paper & Recurring Question Analysis
# ==============================================================================

@router.post(
    "/past-papers/analyze",
    response_model=PastPaperAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Extract and analyze an uploaded previous examination paper",
)
def analyze_past_paper(
    req: AnalyzePastPaperRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return past_paper_service.analyze_paper(db, current_user.id, req)


@router.get("/past-papers", response_model=List[PastPaperAnalysisResponse], summary="List analyzed previous examination papers")
def list_past_paper_analyses(
    subject_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return past_paper_service.list_analyses(db, current_user.id, subject_id=subject_id)


@router.get("/past-papers/recurring", response_model=RecurringQuestionAnalysisResponse, summary="Analyze recurring topics, marks & repeated questions across unique papers")
def get_recurring_past_questions(
    subject_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return past_paper_service.get_recurring_analysis(db, current_user.id, subject_id=subject_id)


@router.post("/past-papers/export/pdf", status_code=status.HTTP_201_CREATED, summary="Export Previous Paper Analysis A4 PDF report")
def export_past_papers_pdf(
    subject_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = past_paper_service.export_past_paper_report_pdf(db, current_user.id, subject_id=subject_id)
    return {
        "export_id": rec.id,
        "filename": rec.filename,
        "file_size_bytes": rec.file_size_bytes,
        "download_url": f"/api/v1/exam-survival/exports/{rec.id}/download",
    }


# ==============================================================================
# Advanced Focus Mode & Academic Productivity
# ==============================================================================

@router.post("/focus-mode/sessions/start", response_model=AdvancedFocusSessionResponse, status_code=status.HTTP_201_CREATED, summary="Start timestamp-grounded Advanced Focus session")
def start_advanced_focus(
    req: AdvancedFocusStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return focus_mode_service.start_session(db, current_user.id, req)


@router.post("/focus-mode/sessions/{timer_log_id}/update", response_model=AdvancedFocusSessionResponse, summary="Pause, resume, update notes/reflection, or complete focus session")
def update_advanced_focus(
    timer_log_id: int,
    req: AdvancedFocusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return focus_mode_service.update_session(db, current_user.id, timer_log_id, req)


@router.get("/focus-mode/workspace", summary="Retrieve focus history and unified daily productivity workspace")
def get_focus_workspace(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return focus_mode_service.get_history_and_productivity(db, current_user.id)
