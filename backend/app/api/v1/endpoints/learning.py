"""
Phase 7 Learning Studio FastAPI Endpoints for StudyOrbit AI:
- AI Academic Notes Generation & Personal Academic Notebook CRUD
- Intelligent Diagram Generator & Validation
- Flashcard Studio (Decks, Cards, AI Generation, SM-2 Spaced Repetition Reviews)
- Important Practice Questions Generator
- Secure A4 PDF & Markdown Exports & Downloads
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.user import User
from app.schemas.learning import (
    AcademicDiagramRead,
    AcademicExportRead,
    AcademicNoteCreate,
    AcademicNoteRead,
    AcademicNoteUpdate,
    ExportCreateRequest,
    FlashcardCreate,
    FlashcardDeckCreate,
    FlashcardDeckRead,
    FlashcardRead,
    FlashcardReviewRequest,
    FlashcardReviewResponse,
    FlashcardUpdate,
    GenerateDiagramRequest,
    GenerateFlashcardsRequest,
    GenerateNotesRequest,
    GeneratePracticeQuestionsRequest,
    PracticeQuestionSetRead,
    RepairDiagramRequest,
    RepairDiagramResponse,
)
from app.services.export_service import export_service
from app.services.learning_studio_service import learning_studio_service

router = APIRouter()


# ==============================================================================
# Academic Notes & Personal Notebook
# ==============================================================================

@router.post(
    "/notes/generate",
    response_model=AcademicNoteRead,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Generate AI academic notes with coverage tracking",
)
def generate_academic_note(
    payload: GenerateNotesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicNoteRead:
    try:
        note = learning_studio_service.generate_note(db=db, user_id=current_user.id, payload=payload.model_dump())
        return AcademicNoteRead.model_validate(note)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.get("/notes", response_model=List[AcademicNoteRead], summary="List student Academic Notebook entries")
def list_notes(
    subject_id: Optional[int] = Query(None),
    unit_id: Optional[int] = Query(None),
    note_type: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[AcademicNoteRead]:
    rows = learning_studio_service.list_notes(
        db=db, user_id=current_user.id, subject_id=subject_id, unit_id=unit_id, note_type=note_type, q=q
    )
    return [AcademicNoteRead.model_validate(r) for r in rows]


@router.post("/notes", response_model=AcademicNoteRead, status_code=status.HTTP_201_CREATED, summary="Save custom or tutor-derived note to Notebook")
def create_note(
    payload: AcademicNoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicNoteRead:
    note = learning_studio_service.create_note(db=db, user_id=current_user.id, data=payload.model_dump())
    return AcademicNoteRead.model_validate(note)


@router.patch("/notes/{note_id}", response_model=AcademicNoteRead, summary="Update or pin an Academic Note")
def update_note(
    note_id: int,
    payload: AcademicNoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicNoteRead:
    try:
        note = learning_studio_service.update_note(
            db=db, user_id=current_user.id, note_id=note_id, updates=payload.model_dump(exclude_unset=True)
        )
        return AcademicNoteRead.model_validate(note)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.post("/notes/{note_id}/duplicate", response_model=AcademicNoteRead, status_code=status.HTTP_201_CREATED, summary="Duplicate an Academic Note")
def duplicate_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicNoteRead:
    try:
        copy = learning_studio_service.duplicate_note(db=db, user_id=current_user.id, note_id=note_id)
        return AcademicNoteRead.model_validate(copy)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an Academic Note")
def delete_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        learning_studio_service.delete_note(db=db, user_id=current_user.id, note_id=note_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


# ==============================================================================
# Academic Diagrams
# ==============================================================================

@router.post(
    "/diagrams/generate",
    response_model=AcademicDiagramRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Generate and validate Mermaid academic diagram",
)
def generate_diagram(
    payload: GenerateDiagramRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicDiagramRead:
    try:
        diag = learning_studio_service.generate_diagram(db=db, user_id=current_user.id, payload=payload.model_dump())
        return AcademicDiagramRead.model_validate(diag)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.post(
    "/diagrams/repair",
    response_model=RepairDiagramResponse,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Deterministically repair or regenerate a malformed Mermaid diagram",
)
def repair_or_regenerate_diagram(
    payload: RepairDiagramRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepairDiagramResponse:
    try:
        res = learning_studio_service.repair_or_regenerate_diagram(
            db=db, user_id=current_user.id, payload=payload.model_dump()
        )
        return RepairDiagramResponse(**res)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.get("/diagrams", response_model=List[AcademicDiagramRead], summary="List saved academic diagrams")
def list_diagrams(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[AcademicDiagramRead]:
    rows = learning_studio_service.list_diagrams(db=db, user_id=current_user.id)
    return [AcademicDiagramRead.model_validate(r) for r in rows]


@router.delete("/diagrams/{diagram_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete saved academic diagram")
def delete_diagram(
    diagram_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        learning_studio_service.delete_diagram(db=db, user_id=current_user.id, diagram_id=diagram_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


# ==============================================================================
# Flashcards & Spaced Repetition Reviews
# ==============================================================================

@router.get("/flashcards/decks", response_model=List[FlashcardDeckRead], summary="List flashcard decks with due counts")
def list_flashcard_decks(
    subject_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[FlashcardDeckRead]:
    decks = learning_studio_service.list_decks(db=db, user_id=current_user.id, subject_id=subject_id)
    return [FlashcardDeckRead.model_validate(d) for d in decks]


@router.post("/flashcards/decks", response_model=FlashcardDeckRead, status_code=status.HTTP_201_CREATED, summary="Create a flashcard deck")
def create_flashcard_deck(
    payload: FlashcardDeckCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FlashcardDeckRead:
    deck = learning_studio_service.create_deck(db=db, user_id=current_user.id, data=payload.model_dump())
    return FlashcardDeckRead.model_validate(deck)


@router.delete("/flashcards/decks/{deck_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a flashcard deck")
def delete_flashcard_deck(
    deck_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        learning_studio_service.delete_deck(db=db, user_id=current_user.id, deck_id=deck_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.post(
    "/flashcards/generate",
    response_model=FlashcardDeckRead,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="AI-generate deduplicated flashcards from unit/note/doc/chat",
)
def generate_flashcards(
    payload: GenerateFlashcardsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FlashcardDeckRead:
    try:
        deck = learning_studio_service.generate_flashcards(db=db, user_id=current_user.id, payload=payload.model_dump())
        return FlashcardDeckRead.model_validate(deck)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.post("/flashcards/cards", response_model=FlashcardRead, status_code=status.HTTP_201_CREATED, summary="Manually add a flashcard to a deck")
def create_flashcard(
    payload: FlashcardCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FlashcardRead:
    try:
        card = learning_studio_service.create_card(db=db, user_id=current_user.id, data=payload.model_dump())
        return FlashcardRead.model_validate(card)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.patch("/flashcards/cards/{card_id}", response_model=FlashcardRead, summary="Edit a flashcard")
def update_flashcard(
    card_id: int,
    payload: FlashcardUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FlashcardRead:
    try:
        card = learning_studio_service.update_card(
            db=db, user_id=current_user.id, card_id=card_id, updates=payload.model_dump(exclude_unset=True)
        )
        return FlashcardRead.model_validate(card)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.delete("/flashcards/cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a flashcard")
def delete_flashcard(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        learning_studio_service.delete_card(db=db, user_id=current_user.id, card_id=card_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.post("/flashcards/cards/{card_id}/review", response_model=FlashcardReviewResponse, summary="Submit SM-2 flashcard recall rating")
def review_flashcard(
    card_id: int,
    payload: FlashcardReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FlashcardReviewResponse:
    try:
        res = learning_studio_service.review_flashcard(
            db=db, user_id=current_user.id, card_id=card_id, rating=payload.rating
        )
        return FlashcardReviewResponse(
            flashcard=FlashcardRead.model_validate(res["flashcard"]),
            rating=res["rating"],
            previous_interval_days=res["previous_interval_days"],
            new_interval_days=res["new_interval_days"],
            next_review_date=res["next_review_date"],
        )
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


# ==============================================================================
# Important Practice Questions
# ==============================================================================

@router.post(
    "/practice-questions/generate",
    response_model=PracticeQuestionSetRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Generate categorized important practice questions",
)
def generate_practice_questions(
    payload: GeneratePracticeQuestionsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PracticeQuestionSetRead:
    try:
        pset = learning_studio_service.generate_practice_questions(
            db=db, user_id=current_user.id, payload=payload.model_dump()
        )
        return PracticeQuestionSetRead.model_validate(pset)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.get("/practice-questions", response_model=List[PracticeQuestionSetRead], summary="List saved practice question sets")
def list_practice_question_sets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[PracticeQuestionSetRead]:
    rows = learning_studio_service.list_practice_sets(db=db, user_id=current_user.id)
    return [PracticeQuestionSetRead.model_validate(r) for r in rows]


@router.delete("/practice-questions/{set_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete practice question set")
def delete_practice_question_set(
    set_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        learning_studio_service.delete_practice_set(db=db, user_id=current_user.id, set_id=set_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


# ==============================================================================
# Secure Document Exports (PDF / Markdown)
# ==============================================================================

@router.post("/exports", response_model=AcademicExportRead, status_code=status.HTTP_201_CREATED, summary="Generate downloadable A4 PDF or Markdown study export")
def create_academic_export(
    payload: ExportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicExportRead:
    try:
        rec = export_service.create_export(
            db=db,
            user_id=current_user.id,
            source_type=payload.source_type,
            source_id=payload.source_id,
            export_format=payload.export_format,
        )
        return AcademicExportRead.model_validate(rec)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.get("/exports/{export_id}/download", summary="Download student-owned PDF or Markdown export")
def download_academic_export(
    export_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    try:
        rec, file_path = export_service.get_owned_export_file(
            db=db, user_id=current_user.id, export_id=export_id
        )
        media = "application/pdf" if rec.export_format == "pdf" else "text/markdown; charset=utf-8"
        return FileResponse(path=str(file_path), filename=rec.filename, media_type=media)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)
