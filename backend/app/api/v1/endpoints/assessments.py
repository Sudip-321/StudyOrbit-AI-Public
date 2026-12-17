"""
Phase 8 FastAPI Endpoints for StudyOrbit AI:
- Intelligent Quiz & Custom Mock Examination Blueprint Generator
- Timed Mock Exam Lifecycle (Server Expiration, Auto-Save, Idempotent Submit, Re-evaluate)
- Answer-Key Protected Assessment Retrieval
- Student-Owned Reusable Question Bank CRUD
- Evidence-Based Weak Topics & Phase 6 Planner Recommendations
- Interactive AI Viva Simulator (Text + Browser Voice Transcripts, Pause/Resume, Final Report)
- Performance Analytics Dashboard & Unicode PDF/Markdown Exports
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.assessment import (
    AssessmentGenerateRequest,
    AssessmentSafeDetailRead,
    AssessmentSummaryRead,
    AttemptAnswerSaveRequest,
    AttemptSubmitRequest,
    QuestionBankCreate,
    QuestionBankRead,
    QuestionBankUpdate,
    ReevaluateQuestionRequest,
    RevisionRecommendationActionRequest,
    RevisionRecommendationRead,
    TopicEvidenceRead,
    VivaAnswerRequest,
    VivaCreateRequest,
    VivaSessionRead,
)
from app.services.assessment_service import assessment_service
from app.services.export_service import export_service
from app.services.viva_service import viva_service

router = APIRouter(tags=["Phase 8: Intelligent Assessments, Mock Exams & AI Viva"])


# ==============================================================================
# Question Bank Endpoints
# ==============================================================================

@router.get("/question-bank", response_model=List[QuestionBankRead], summary="List student-owned question bank")
def list_question_bank(
    subject_id: Optional[int] = Query(None),
    difficulty: Optional[str] = Query(None),
    question_type: Optional[str] = Query(None),
    bookmarked_only: bool = Query(False),
    incorrect_only: bool = Query(False),
    q: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.list_question_bank(
        db=db,
        user_id=current_user.id,
        subject_id=subject_id,
        difficulty=difficulty,
        question_type=question_type,
        bookmarked_only=bookmarked_only,
        incorrect_only=incorrect_only,
        search_q=q,
    )


@router.post("/question-bank", response_model=QuestionBankRead, status_code=status.HTTP_201_CREATED, summary="Create personal question bank item")
def create_bank_question(
    payload: QuestionBankCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.create_bank_question(db=db, user_id=current_user.id, payload=payload)


@router.patch("/question-bank/{item_id}", response_model=QuestionBankRead, summary="Update or bookmark personal question")
def update_bank_question(
    item_id: int,
    payload: QuestionBankUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.update_bank_question(db=db, user_id=current_user.id, item_id=item_id, payload=payload)


@router.delete("/question-bank/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete personal question")
def delete_bank_question(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessment_service.delete_bank_question(db=db, user_id=current_user.id, item_id=item_id)


# ==============================================================================
# Assessment & Custom Mock Examination Generation Endpoints
# ==============================================================================

@router.post(
    "/generate",
    response_model=AssessmentSafeDetailRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=20, window_seconds=300))],
    summary="Generate validated syllabus/document quiz, mock exam, adaptive practice, or practice paper",
)
def generate_assessment(
    payload: AssessmentGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assess = assessment_service.generate_assessment(db=db, user_id=current_user.id, req=payload)
    return {
        "id": assess.id,
        "title": assess.title,
        "description": assess.description,
        "mode": assess.mode,
        "source_mode": assess.source_mode,
        "subject_ids_json": assess.subject_ids_json,
        "language": assess.language,
        "difficulty": assess.difficulty,
        "academic_system": assess.academic_system,
        "total_questions": assess.total_questions,
        "total_marks": assess.total_marks,
        "time_limit_minutes": assess.time_limit_minutes,
        "negative_marking_ratio": assess.negative_marking_ratio,
        "immediate_feedback": assess.immediate_feedback,
        "generation_status": assess.generation_status,
        "generation_notes": assess.generation_notes,
        "created_at": assess.created_at,
        "instructions": assess.instructions,
        "blueprint_json": assess.blueprint_json,
        "sections": assess.sections,
        "questions": [assessment_service._safe_question_dict(q) for q in assess.questions],
    }


@router.get("", response_model=List[AssessmentSummaryRead], summary="List student assessments with filters")
def list_assessments(
    mode: Optional[str] = Query(None),
    subject_id: Optional[int] = Query(None),
    difficulty: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    sort_order: str = Query("newest", pattern="^(newest|oldest)$"),
    include_archived: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.list_assessments(
        db=db,
        user_id=current_user.id,
        mode=mode,
        subject_id=subject_id,
        difficulty=difficulty,
        status_filter=status_filter,
        search_q=q,
        sort_order=sort_order,
        include_archived=include_archived,
    )


@router.post("/{assessment_id}/archive", response_model=AssessmentSummaryRead, summary="Archive or unarchive assessment")
def archive_assessment(
    assessment_id: int,
    archived: bool = Query(True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.set_assessment_archived(
        db=db, user_id=current_user.id, assessment_id=assessment_id, archived=archived
    )


@router.get("/analytics", response_model=Dict[str, Any], summary="Get real PostgreSQL assessment analytics & history")
def get_assessment_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.get_analytics_and_history(db=db, user_id=current_user.id)


@router.get("/topic-evidence", response_model=List[TopicEvidenceRead], summary="List evidence-based topic performance")
def list_topic_evidence(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.list_topic_evidence(db=db, user_id=current_user.id)


@router.get("/revision-recommendations", response_model=List[RevisionRecommendationRead], summary="List assessment weak-topic revision recommendations")
def list_revision_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.list_revision_recommendations(db=db, user_id=current_user.id)


@router.post("/revision-recommendations/{rec_id}/action", response_model=RevisionRecommendationRead, summary="Approve or dismiss revision recommendation into Phase 6 Study Planner")
def act_on_revision_recommendation(
    rec_id: int,
    payload: RevisionRecommendationActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.act_on_revision_recommendation(
        db=db,
        user_id=current_user.id,
        rec_id=rec_id,
        action=payload.action,
        override_date=payload.override_date,
    )


# ==============================================================================
# Interactive AI Viva Simulator Endpoints
# ==============================================================================

@router.post(
    "/viva/sessions",
    response_model=VivaSessionRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=20, window_seconds=300))],
    summary="Start multi-turn Subject or Final-Year Project AI Viva session",
)
def start_viva_session(
    payload: VivaCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.start_viva_session(db=db, user_id=current_user.id, req=payload)


@router.get("/viva/sessions", response_model=List[VivaSessionRead], summary="List student viva sessions")
def list_viva_sessions(
    include_archived: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.list_viva_sessions(db=db, user_id=current_user.id, include_archived=include_archived)


@router.get("/viva/sessions/{session_id}", response_model=VivaSessionRead, summary="Get viva session state & turns")
def get_viva_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.get_owned_viva_session(db=db, user_id=current_user.id, session_id=session_id)


@router.post("/viva/sessions/{session_id}/answer", response_model=VivaSessionRead, summary="Submit oral/written viva answer & get adaptive follow-up")
def submit_viva_answer(
    session_id: int,
    payload: VivaAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.submit_turn_answer(db=db, user_id=current_user.id, session_id=session_id, req=payload)


@router.post("/viva/sessions/{session_id}/pause", response_model=VivaSessionRead, summary="Pause active viva session")
def pause_viva(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.pause_or_resume(db=db, user_id=current_user.id, session_id=session_id, action="pause")


@router.post("/viva/sessions/{session_id}/resume", response_model=VivaSessionRead, summary="Resume paused viva session")
def resume_viva(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.pause_or_resume(db=db, user_id=current_user.id, session_id=session_id, action="resume")


@router.post("/viva/sessions/{session_id}/complete", response_model=VivaSessionRead, summary="End viva early & finalize performance report")
def complete_viva(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.complete_viva_session(db=db, user_id=current_user.id, session_id=session_id)


@router.post("/viva/sessions/{session_id}/cancel", response_model=VivaSessionRead, summary="Cancel active or paused viva session")
def cancel_viva(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.cancel_or_archive_viva(db=db, user_id=current_user.id, session_id=session_id, action="cancel")


@router.post("/viva/sessions/{session_id}/archive", response_model=VivaSessionRead, summary="Archive viva session")
def archive_viva(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return viva_service.cancel_or_archive_viva(db=db, user_id=current_user.id, session_id=session_id, action="archive")


@router.delete("/viva/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete non-completed viva session with confirmation")
def delete_viva(
    session_id: int,
    confirm: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    viva_service.delete_viva_session(db=db, user_id=current_user.id, session_id=session_id, confirm=confirm)


# ==============================================================================
# Attempt Execution, Server Expiration, Auto-Save, Submission & Exports
# ==============================================================================

@router.get("/{assessment_id}", response_model=AssessmentSafeDetailRead, summary="Retrieve safe assessment questions (answer keys hidden)")
def get_assessment_safe(
    assessment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assess = assessment_service.get_owned_assessment(db=db, user_id=current_user.id, assessment_id=assessment_id)
    return {
        "id": assess.id,
        "title": assess.title,
        "description": assess.description,
        "mode": assess.mode,
        "source_mode": assess.source_mode,
        "subject_ids_json": assess.subject_ids_json,
        "language": assess.language,
        "difficulty": assess.difficulty,
        "academic_system": assess.academic_system,
        "total_questions": assess.total_questions,
        "total_marks": assess.total_marks,
        "time_limit_minutes": assess.time_limit_minutes,
        "negative_marking_ratio": assess.negative_marking_ratio,
        "immediate_feedback": assess.immediate_feedback,
        "generation_status": assess.generation_status,
        "generation_notes": assess.generation_notes,
        "created_at": assess.created_at,
        "instructions": assess.instructions,
        "blueprint_json": assess.blueprint_json,
        "sections": assess.sections,
        "questions": [assessment_service._safe_question_dict(q) for q in assess.questions],
    }


@router.post("/{assessment_id}/attempts/start", response_model=Dict[str, Any], summary="Start or resume server-timed attempt")
def start_or_resume_attempt(
    assessment_id: int,
    force_new: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.start_or_resume_attempt(
        db=db, user_id=current_user.id, assessment_id=assessment_id, force_new=force_new
    )


@router.get("/attempts/{attempt_id}", response_model=Dict[str, Any], summary="Resume or view attempt state & remaining server timer")
def get_attempt(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.get_attempt_detail(db=db, user_id=current_user.id, attempt_id=attempt_id)


@router.put("/attempts/{attempt_id}/answer", response_model=Dict[str, Any], summary="Auto-save question answer during attempt")
def save_attempt_answer(
    attempt_id: int,
    payload: AttemptAnswerSaveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.save_attempt_answer(
        db=db, user_id=current_user.id, attempt_id=attempt_id, payload=payload
    )


@router.post("/attempts/{attempt_id}/submit", response_model=Dict[str, Any], summary="Submit attempt idempotently for deterministic + AI rubric scoring")
def submit_attempt(
    attempt_id: int,
    payload: Optional[AttemptSubmitRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.submit_attempt(
        db=db,
        user_id=current_user.id,
        attempt_id=attempt_id,
        idempotency_key=payload.idempotency_key if payload else None,
        trailing_answers=payload.answers if payload else None,
    )


@router.post("/attempts/{attempt_id}/reevaluate", response_model=Dict[str, Any], summary="Re-run AI subjective evaluation for a submitted question")
def reevaluate_subjective(
    attempt_id: int,
    payload: ReevaluateQuestionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return assessment_service.reevaluate_subjective_question(
        db=db, user_id=current_user.id, attempt_id=attempt_id, question_id=payload.question_id
    )


@router.post("/export/{source_type}/{source_id}", response_model=Dict[str, Any], summary="Generate protected PDF or Markdown export for papers/reports/viva")
def export_assessment_artifact(
    source_type: str,
    source_id: int,
    export_format: str = Query("pdf", pattern="^(pdf|md)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = export_service.create_export(
        db=db,
        user_id=current_user.id,
        source_type=source_type,
        source_id=source_id,
        export_format=export_format,
    )
    return {
        "export_id": rec.id,
        "filename": rec.filename,
        "export_format": rec.export_format,
        "file_size_bytes": rec.file_size_bytes,
        "download_url": f"/api/v1/learning/exports/{rec.id}/download",
    }
