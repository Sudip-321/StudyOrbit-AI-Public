"""
Academic Document Management & AI Syllabus Processing Endpoints for StudyOrbit AI Phase 4.
Provides multi-format document ingestion, semantic search, AI syllabus extraction,
interactive review, and conversion into confirmed Subject records.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppException
from app.agents.syllabus_analyzer import syllabus_analyzer
from app.api.deps import check_rate_limit, get_current_user
from app.db.session import get_db
from app.models.academic import (
    DocumentChunk,
    SubjectTopic,
    SubjectUnit,
    SyllabusExtractionJob,
    UploadedDocument,
)
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.user import User
from app.schemas.learning import (
    DocumentIndexResponse,
    DocumentPagePreviewResponse,
    RetrievalChunkResult,
    RetrievalSearchResponse,
)
from app.schemas.syllabus import (
    DocumentChunkRead,
    DocumentRead,
    ExtractedSyllabus,
    SubjectRead,
    SyllabusReviewPayload,
)
from app.services.document_service import MAX_FILE_SIZE_BYTES, document_service
from app.services.rag_service import check_pgvector_installed, rag_service
from app.api.v1.endpoints.subjects import _build_subject_read

router = APIRouter(prefix="/documents", tags=["Academic Documents & AI Syllabus"])


@router.post(
    "/upload",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Upload an academic document (PDF, DOCX, TXT) up to configured limit",
)
async def upload_document(
    file: UploadFile = File(...),
    subject_id: Optional[int] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentRead:
    from app.services.admin_settings_service import admin_settings_service

    # Read file content safely
    content = await file.read()
    filename = file.filename or "document"

    platform_cfg = admin_settings_service.get_or_create_platform_settings(db)
    configured_max_mb = int(getattr(platform_cfg, "max_upload_file_size_mb", 20) or 20)
    configured_max_bytes = configured_max_mb * 1024 * 1024
    allowed_exts = list(getattr(platform_cfg, "allowed_upload_extensions", None) or ["pdf", "docx", "txt"])

    if len(content) > configured_max_bytes:
        raise AppException(
            f"File exceeds maximum allowed size of {configured_max_mb} MB.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Ingest document
    try:
        doc = document_service.ingest_document(
            db=db,
            user_id=current_user.id,
            content=content,
            original_filename=filename,
            subject_id=subject_id,
            max_file_size_bytes=configured_max_bytes,
            allowed_extensions=allowed_exts,
        )
        return DocumentRead.model_validate(doc)
    except AppException:
        raise
    except Exception as e:
        raise AppException(str(e), status_code=status.HTTP_400_BAD_REQUEST)


@router.get("", response_model=List[DocumentRead], summary="List all documents uploaded by student")
def list_documents(
    subject_id: Optional[int] = Query(None),
    file_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[DocumentRead]:
    query = select(UploadedDocument).where(UploadedDocument.user_id == current_user.id)

    if subject_id:
        query = query.where(UploadedDocument.subject_id == subject_id)
    if file_type:
        query = query.where(UploadedDocument.file_type == file_type.lower())
    if status_filter:
        query = query.where(UploadedDocument.status == status_filter.lower())

    query = query.order_by(desc(UploadedDocument.created_at))
    documents = db.execute(query).scalars().all()

    return [DocumentRead.model_validate(d) for d in documents]


@router.get("/search", response_model=List[DocumentChunkRead], summary="PostgreSQL FTS semantic search across documents")
def search_documents(
    q: str = Query(..., min_length=2, description="Search term or phrase"),
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[DocumentChunkRead]:
    chunks = document_service.search_chunks(
        db=db,
        user_id=current_user.id,
        query=q,
        limit=limit,
    )
    return [
        DocumentChunkRead(
            id=c["chunk_id"],
            document_id=c["document_id"],
            document_name=c["document_name"],
            subject_id=c["subject_id"],
            page_number=c["page_number"],
            section_title=c["section_title"],
            content=c["content"],
            rank=c["rank"],
        )
        for c in chunks
    ]


@router.get(
    "/hybrid-search",
    response_model=RetrievalSearchResponse,
    summary="Hybrid FTS + Gemini Embedding Cosine + RRF search across student documents",
)
def hybrid_search_documents(
    q: str = Query(..., min_length=2, description="Search query"),
    limit: int = Query(6, ge=1, le=30),
    subject_id: Optional[int] = Query(None),
    unit_id: Optional[int] = Query(None),
    document_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RetrievalSearchResponse:
    results, method = rag_service.hybrid_retrieve(
        db=db,
        user_id=current_user.id,
        query=q,
        limit=limit,
        subject_id=subject_id,
        unit_id=unit_id,
        document_id=document_id,
    )
    return RetrievalSearchResponse(
        query=q,
        retrieval_method=method,
        pgvector_available=check_pgvector_installed(db),
        results=[RetrievalChunkResult(**r) for r in results],
    )


@router.get("/{document_id}", response_model=DocumentRead, summary="Get document details by ID")
def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentRead:
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id,
            UploadedDocument.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    return DocumentRead.model_validate(doc)


@router.post(
    "/{document_id}/index",
    response_model=DocumentIndexResponse,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Index or re-index document chunks with Gemini embeddings for Hybrid RAG",
)
def index_document(
    document_id: int,
    force_reindex: bool = Query(False, description="Rebuild chunks and regenerate embeddings"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentIndexResponse:
    try:
        res = rag_service.index_document(
            db=db,
            user_id=current_user.id,
            document_id=document_id,
            force_reindex=force_reindex,
        )
        return DocumentIndexResponse(**res)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.get(
    "/{document_id}/preview",
    response_model=DocumentPagePreviewResponse,
    summary="Preview extracted document text by page number alongside indexed chunks",
)
def preview_document_page(
    document_id: int,
    page: int = Query(1, ge=1, description="1-based page number to preview"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentPagePreviewResponse:
    try:
        res = rag_service.get_document_page_preview(
            db=db,
            user_id=current_user.id,
            document_id=document_id,
            page_number=page,
        )
        return DocumentPagePreviewResponse(**res)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.get("/{document_id}/download", summary="Download the stored document file")
def download_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id,
            UploadedDocument.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    safe_path = document_service.resolve_safe_file_path(doc.file_path)
    if not safe_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File on storage not found.")

    return FileResponse(
        path=str(safe_path),
        filename=doc.filename,
        media_type=doc.mime_type,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete document")
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id,
            UploadedDocument.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    # Remove physical file if exists (path-traversal verified)
    if doc.file_path:
        try:
            safe_path = document_service.resolve_safe_file_path(doc.file_path)
            if safe_path.exists():
                safe_path.unlink()
        except (AppException, OSError):
            pass

    db.delete(doc)
    db.commit()
    rag_service.invalidate_user_cache(current_user.id)


@router.post(
    "/{document_id}/analyze-syllabus",
    response_model=ExtractedSyllabus,
    dependencies=[Depends(check_rate_limit(max_requests=10, window_seconds=60, key_scope="user"))],
    summary="Trigger AI Syllabus Analyzer Agent on document text",
)
def analyze_syllabus(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExtractedSyllabus:
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id,
            UploadedDocument.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if not doc.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document contains no extractable text. Scanned or empty documents require OCR.",
        )

    # Get student profile preference for model
    profile = db.execute(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    ).scalar_one_or_none()
    preferred_model = profile.gemini_model if profile else None

    # Create extraction job record
    job = SyllabusExtractionJob(
        user_id=current_user.id,
        document_id=doc.id,
        subject_id=doc.subject_id,
        status="processing",
        ai_provider="gemini",
        ai_model=preferred_model or settings.GEMINI_MODEL,
    )
    db.add(job)
    doc.status = "analyzing_syllabus"
    db.commit()
    db.refresh(job)

    # Run analysis
    try:
        extracted = syllabus_analyzer.analyze(
            document_text=doc.extracted_text,
            filename=doc.filename,
            user_preference_model=preferred_model,
        )

        job.status = "review_ready"
        job.structured_data = extracted.model_dump()
        doc.status = "awaiting_review"

        db.commit()
        return extracted

    except AppException:
        job.status = "failed"
        doc.status = "failed"
        db.commit()
        raise
    except Exception:
        job.status = "failed"
        job.error_message = "Syllabus extraction encountered an internal error."
        doc.status = "failed"
        doc.error_message = "Syllabus extraction encountered an internal error."
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Syllabus analysis failed due to an internal processing error. Please retry.",
        )


@router.get(
    "/{document_id}/syllabus-review",
    response_model=ExtractedSyllabus,
    summary="Get extracted syllabus ready for client review",
)
def get_syllabus_for_review(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExtractedSyllabus:
    job = (
        db.execute(
            select(SyllabusExtractionJob)
            .where(
                SyllabusExtractionJob.document_id == document_id,
                SyllabusExtractionJob.user_id == current_user.id,
                SyllabusExtractionJob.status.in_(["review_ready", "completed"]),
            )
            .order_by(desc(SyllabusExtractionJob.created_at))
        )
        .scalars()
        .first()
    )

    if not job or not job.structured_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No reviewed syllabus extraction available for this document. Run analysis first.",
        )

    return ExtractedSyllabus.model_validate(job.structured_data)


@router.post(
    "/{document_id}/syllabus-confirm",
    response_model=SubjectRead,
    summary="Confirm reviewed syllabus into confirmed Subject, Units, and Topics",
)
def confirm_syllabus(
    document_id: int,
    payload: SyllabusReviewPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubjectRead:
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id,
            UploadedDocument.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    profile = db.execute(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    ).scalar_one_or_none()

    # Determine target subject
    subject: Optional[StudentSubject] = None
    if payload.subject_id:
        subject = db.execute(
            select(StudentSubject).where(
                StudentSubject.id == payload.subject_id,
                StudentSubject.user_id == current_user.id,
            )
        ).scalar_one_or_none()

    if not subject:
        # Check if subject with code exists
        subject = db.execute(
            select(StudentSubject).where(
                StudentSubject.user_id == current_user.id,
                StudentSubject.code == payload.code.strip().upper(),
            )
        ).scalar_one_or_none()

    if not subject:
        # Create brand-new subject
        subject = StudentSubject(
            user_id=current_user.id,
            profile_id=profile.id if profile else None,
            code=payload.code.strip().upper(),
            name=payload.name.strip(),
            credits=payload.credits,
            exam_date=payload.exam_date,
            target_grade=payload.target_grade,
            priority=payload.priority,
            difficulty=payload.difficulty,
            color=payload.color or "#6366F1",
            description=payload.description or "",
            syllabus_status="analyzed",
        )
        db.add(subject)
        db.flush()
    else:
        # Update existing subject metadata
        subject.name = payload.name.strip()
        subject.credits = payload.credits
        if payload.exam_date:
            subject.exam_date = payload.exam_date
        subject.priority = payload.priority
        subject.difficulty = payload.difficulty
        if payload.color:
            subject.color = payload.color
        if payload.description:
            subject.description = payload.description
        subject.syllabus_status = "analyzed"

    # Associate document with subject
    doc.subject_id = subject.id
    doc.status = "syllabus_saved"

    # Mark active extraction jobs for this document as completed
    extraction_jobs = db.execute(
        select(SyllabusExtractionJob).where(
            SyllabusExtractionJob.document_id == doc.id,
            SyllabusExtractionJob.user_id == current_user.id,
        )
    ).scalars().all()
    for ej in extraction_jobs:
        ej.status = "completed"

    # Remove existing units and topics for this subject to replace with confirmed structure
    existing_units = db.execute(
        select(SubjectUnit).where(SubjectUnit.subject_id == subject.id)
    ).scalars().all()
    for u in existing_units:
        db.delete(u)
    db.flush()

    # Create new units and topics from reviewed payload
    for unit_idx, unit_data in enumerate(payload.units):
        unit_record = SubjectUnit(
            subject_id=subject.id,
            user_id=current_user.id,
            unit_number=unit_data.unit_number or (unit_idx + 1),
            title=unit_data.title.strip(),
            description=unit_data.description or "",
            estimated_hours=unit_data.estimated_hours,
            order_index=unit_idx,
        )
        db.add(unit_record)
        db.flush()

        for topic_idx, topic_data in enumerate(unit_data.topics):
            topic_record = SubjectTopic(
                unit_id=unit_record.id,
                subject_id=subject.id,
                user_id=current_user.id,
                title=topic_data.title.strip(),
                description=topic_data.description or "",
                is_completed=False,
                estimated_minutes=topic_data.estimated_minutes,
                difficulty=topic_data.difficulty,
                order_index=topic_idx,
                learning_objectives=topic_data.learning_objectives or [],
                marks_weightage=topic_data.marks_weightage,
                source_page_ref=topic_data.source_page_ref or "",
            )
            db.add(topic_record)

    # Update extraction jobs
    jobs = db.execute(
        select(SyllabusExtractionJob).where(
            SyllabusExtractionJob.document_id == doc.id,
            SyllabusExtractionJob.user_id == current_user.id,
        )
    ).scalars().all()
    for j in jobs:
        j.reviewed_by_user = True
        j.applied_to_subject = True
        j.subject_id = subject.id
        j.status = "completed"

    db.commit()

    # Load complete subject with relationships
    subject = db.execute(
        select(StudentSubject)
        .where(StudentSubject.id == subject.id)
        .options(selectinload(StudentSubject.units).selectinload(SubjectUnit.topics))
    ).scalar_one()

    return _build_subject_read(subject)
