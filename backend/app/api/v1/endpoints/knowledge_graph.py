"""
FastAPI Endpoints for StudyOrbit AI Phase 10:
- Academic Knowledge Graph retrieval, generation, search & filters
- Node details & integrated Digital Learning Twin evidence
- Personal concept creation, relationship review/editing & cycle prevention
- Deterministic Intelligent Learning Paths & Study Planner approval integration
- Knowledge Graph / Learning Path A4 PDF exports
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.phase10 import (
    CreatePersonalNodeRequest,
    CreateRelationshipRequest,
    KnowledgeGraphGenerateRequest,
    KnowledgeGraphNodeDetailsResponse,
    KnowledgeGraphNodeRead,
    KnowledgeGraphRelationshipRead,
    KnowledgeGraphResponse,
    LearningPathGenerateRequest,
    LearningPathResponse,
    ReviewRelationshipRequest,
)
from app.services.export_service import export_service
from app.services.knowledge_graph_service import knowledge_graph_service

router = APIRouter(prefix="/knowledge-graph", tags=["Phase 10: Academic Knowledge Graph & Learning Paths"])


@router.get("", response_model=KnowledgeGraphResponse, summary="Retrieve student's Academic Knowledge Graph")
def get_knowledge_graph(
    subject_id: Optional[int] = Query(None),
    unit_id: Optional[int] = Query(None),
    relationship_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    center_node_id: Optional[int] = Query(None),
    max_nodes: int = Query(75, ge=10, le=250),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.get_graph(
        db=db,
        user_id=current_user.id,
        subject_id=subject_id,
        unit_id=unit_id,
        relationship_type=relationship_type,
        search_query=search,
        center_node_id=center_node_id,
        max_nodes=max_nodes,
    )


@router.post(
    "/generate",
    dependencies=[Depends(check_rate_limit(max_requests=12, window_seconds=60, key_scope="user"))],
    summary="Synchronize confirmed syllabus and optionally suggest AI relationships",
)
def generate_knowledge_graph(
    req: KnowledgeGraphGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.generate_knowledge_graph(db, current_user.id, req)


@router.get("/nodes/{node_id}", response_model=KnowledgeGraphNodeDetailsResponse, summary="Get detailed node context, evidence, and documents")
def get_node_details(
    node_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.get_node_details(db, current_user.id, node_id)


@router.post("/nodes", response_model=KnowledgeGraphNodeRead, status_code=status.HTTP_201_CREATED, summary="Create personal concept or formula node")
def create_personal_node(
    req: CreatePersonalNodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.create_personal_node(db, current_user.id, req)


@router.post("/relationships", response_model=KnowledgeGraphRelationshipRead, status_code=status.HTTP_201_CREATED, summary="Create validated personal relationship between graph nodes")
def create_relationship(
    req: CreateRelationshipRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.create_relationship(db, current_user.id, req)


@router.post("/relationships/{rel_id}/review", response_model=KnowledgeGraphRelationshipRead, summary="Approve or reject an AI-suggested relationship")
def review_relationship(
    rel_id: int,
    req: ReviewRelationshipRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.review_relationship(db, current_user.id, rel_id, req)


@router.delete("/relationships/{rel_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete personal or AI-suggested relationship (syllabus edges protected)")
def delete_relationship(
    rel_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    knowledge_graph_service.delete_relationship(db, current_user.id, rel_id)


@router.post("/learning-paths/generate", response_model=LearningPathResponse, status_code=status.HTTP_201_CREATED, summary="Generate topologically ordered Intelligent Learning Path")
def generate_learning_path(
    req: LearningPathGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.generate_learning_path(db, current_user.id, req)


@router.post("/learning-paths/{path_id}/suggest-to-planner", summary="Queue Learning Path as Study Planner approval proposal")
def suggest_learning_path_to_planner(
    path_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return knowledge_graph_service.suggest_learning_path_to_planner(db, current_user.id, path_id)


@router.post("/export/pdf", status_code=status.HTTP_201_CREATED, summary="Export Knowledge Graph concept map or Learning Path as A4 PDF")
def export_knowledge_graph_pdf(
    report_type: str = Query("concept_map", pattern="^(concept_map|learning_path)$"),
    path_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = knowledge_graph_service.export_graph_pdf(db, current_user.id, report_type=report_type, path_id=path_id)
    return {
        "export_id": rec.id,
        "filename": rec.filename,
        "file_size_bytes": rec.file_size_bytes,
        "download_url": f"/api/v1/knowledge-graph/exports/{rec.id}/download",
    }


@router.get("/exports/{export_id}/download", summary="Download student-owned Knowledge Graph PDF")
def download_kg_export(
    export_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec, path = export_service.get_owned_export_file(db, current_user.id, export_id)
    return FileResponse(path=str(path), filename=rec.filename, media_type="application/pdf")
