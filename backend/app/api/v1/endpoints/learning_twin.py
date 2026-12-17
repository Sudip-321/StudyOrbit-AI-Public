"""
FastAPI Endpoints for StudyOrbit AI Phase 9:
Digital Learning Twin, Advanced Learning Analytics, Memory Retention Modeling,
What-If Academic Workload Simulation, Recommendations & Learning Report Exports.

Enforces strict authenticated student ownership (never accepts client-supplied student_id).
"""

from datetime import date
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.learning import AcademicExportRecord
from app.models.learning_twin import AcademicLearningEvent, LearningSnapshot, WhatIfSimulation
from app.models.user import User
from app.schemas.learning_twin import (
    LearningAnalyticsResponse,
    LearningEventRead,
    LearningSnapshotRead,
    StudentLearningTwinResponse,
    SubjectLearningProfileRead,
    TopicLearningStateRead,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)
from app.services.learning_twin_service import learning_twin_service

router = APIRouter(prefix="/learning-twin", tags=["Phase 9: Digital Learning Twin & Analytics"])


@router.get("", response_model=StudentLearningTwinResponse, summary="Retrieve student's Digital Learning Twin")
def get_learning_twin(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return learning_twin_service.recompute_twin(db, current_user.id, trigger_event="twin_view")


@router.post("/recompute", response_model=StudentLearningTwinResponse, summary="Sync events and recompute Learning Twin")
def recompute_learning_twin(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return learning_twin_service.recompute_twin(db, current_user.id, trigger_event="manual_recompute")


@router.get("/subjects", response_model=List[SubjectLearningProfileRead], summary="List subject learning profiles")
def list_subject_profiles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    twin = learning_twin_service.recompute_twin(db, current_user.id, trigger_event="subjects_view")
    return twin.subject_profiles


@router.get("/subjects/{subject_id}", response_model=SubjectLearningProfileRead, summary="Get single subject learning profile")
def get_subject_profile(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    twin = learning_twin_service.recompute_twin(db, current_user.id, trigger_event="subject_detail")
    match = next((s for s in twin.subject_profiles if s.subject_id == subject_id), None)
    if not match:
        raise AppException("Subject learning profile not found.", status_code=404, code="SUBJECT_NOT_FOUND")
    return match


@router.get("/topics/{topic_id}", response_model=TopicLearningStateRead, summary="Get granular topic learning state & evidence")
def get_topic_learning_state(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    twin = learning_twin_service.recompute_twin(db, current_user.id, trigger_event="topic_detail")
    match = next((t for t in twin.topic_states if t.topic_id == topic_id), None)
    if not match:
        raise AppException("Topic learning state not found.", status_code=404, code="TOPIC_NOT_FOUND")
    return match


@router.get("/events", response_model=List[LearningEventRead], summary="List student's observed academic learning events")
def list_learning_events(
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.execute(
            select(AcademicLearningEvent)
            .where(AcademicLearningEvent.user_id == current_user.id)
            .order_by(desc(AcademicLearningEvent.occurred_at))
            .offset(offset)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        LearningEventRead(
            id=r.id,
            event_type=r.event_type,
            source_table=r.source_table,
            source_record_id=r.source_record_id,
            subject_id=r.subject_id,
            topic_id=r.topic_id,
            occurred_at=r.occurred_at,
            metadata_json=r.metadata_json or {},
        )
        for r in rows
    ]


@router.get("/analytics", response_model=LearningAnalyticsResponse, summary="Retrieve date-filtered Learning Analytics & chart series")
def get_learning_analytics(
    range_key: str = Query("30d", pattern="^(today|7d|30d|term|custom)$"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return learning_twin_service.get_analytics(
        db=db,
        user_id=current_user.id,
        range_key=range_key,
        start_date_param=start_date,
        end_date_param=end_date,
    )


@router.get("/snapshots", response_model=List[LearningSnapshotRead], summary="List historical Learning Twin snapshots")
def list_learning_snapshots(
    limit: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.execute(
            select(LearningSnapshot)
            .where(LearningSnapshot.user_id == current_user.id)
            .order_by(desc(LearningSnapshot.snapshot_at))
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        LearningSnapshotRead(
            id=sn.id,
            trigger_event=sn.trigger_event,
            snapshot_at=sn.snapshot_at,
            total_study_minutes=sn.total_study_minutes,
            topics_completed=sn.topics_completed,
            total_topics=sn.total_topics,
            objective_accuracy_percent=sn.objective_accuracy_percent,
            readiness_indicator=sn.readiness_indicator,
            due_revisions_count=sn.due_revisions_count,
            state_delta=sn.state_delta_json or {},
        )
        for sn in rows
    ]


@router.post("/recommendations/{rec_id}/action", summary="Act on a Learning Twin recommendation (dismiss, complete, suggest_session)")
def act_on_recommendation(
    rec_id: int,
    action: str = Query(..., pattern="^(dismiss|complete|suggest_session)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return learning_twin_service.act_on_recommendation(db, current_user.id, rec_id, action)


@router.post("/what-if", response_model=WhatIfSimulationResponse, status_code=status.HTTP_201_CREATED, summary="Run hypothetical capacity What-If simulation")
def run_what_if_simulation(
    req: WhatIfSimulationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return learning_twin_service.run_what_if_simulation(db, current_user.id, req)


@router.get("/what-if/history", response_model=List[WhatIfSimulationResponse], summary="List student's saved What-If simulations")
def list_what_if_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.execute(
            select(WhatIfSimulation)
            .where(WhatIfSimulation.user_id == current_user.id)
            .order_by(desc(WhatIfSimulation.created_at))
            .limit(10)
        )
        .scalars()
        .all()
    )
    return [
        WhatIfSimulationResponse(
            id=r.id,
            label=r.label,
            is_applied=r.is_applied,
            input_parameters=r.input_parameters_json or {},
            projected_outcome=r.projected_outcome_json or {},
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/what-if/{sim_id}/apply", response_model=WhatIfSimulationResponse, summary="Explicitly approve and apply daily availability hours from simulation")
def apply_what_if_simulation(
    sim_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return learning_twin_service.apply_what_if_simulation(db, current_user.id, sim_id)


@router.post("/narrative", summary="Generate privacy-gated Gemini academic coaching summary")
def generate_ai_narrative(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return learning_twin_service.generate_ai_narrative(db, current_user.id)


@router.post("/export/pdf", status_code=status.HTTP_201_CREATED, summary="Export student's A4 PDF Learning Twin report")
def export_learning_twin_pdf(
    report_type: str = Query("comprehensive", pattern="^(comprehensive|subject|assessment|revision|readiness)$"),
    range_key: str = Query("30d", pattern="^(today|7d|30d|term)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = learning_twin_service.export_learning_twin_pdf(
        db=db, user_id=current_user.id, report_type=report_type, range_key=range_key
    )
    return {
        "export_id": rec.id,
        "filename": rec.filename,
        "file_size_bytes": rec.file_size_bytes,
        "download_url": f"/api/v1/learning-twin/exports/{rec.id}/download",
    }


@router.get("/exports/{export_id}/download", summary="Download student-owned Learning Twin PDF report")
def download_learning_twin_pdf(
    export_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.execute(
        select(AcademicExportRecord).where(
            AcademicExportRecord.id == export_id, AcademicExportRecord.user_id == current_user.id
        )
    ).scalar_one_or_none()
    if not rec or not rec.stored_path:
        raise AppException("Export report not found.", status_code=404, code="EXPORT_NOT_FOUND")
    file_path = Path(rec.stored_path).resolve()
    if not file_path.is_file():
        raise AppException("Export file missing on storage.", status_code=404, code="EXPORT_FILE_MISSING")
    return FileResponse(path=str(file_path), filename=rec.filename, media_type="application/pdf")
