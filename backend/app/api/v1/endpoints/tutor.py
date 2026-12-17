"""
Phase 7 AI Personal Tutor FastAPI Endpoints for StudyOrbit AI:
- Persistent conversation CRUD (create, list/search/filter, detail paginated, pin/archive/update, delete)
- Synchronous & SSE real-time streaming message execution
- Cancellation, retry/regenerate, idempotency protection
- Dedicated Examination Answer Generator (1/2/3/5/7/8/10/15 or custom marks)
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import check_rate_limit, get_current_user
from app.core.exceptions import AppException
from app.db.session import SessionLocal, get_db
from app.models.user import User
from app.schemas.learning import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationRead,
    ConversationUpdate,
    GenerateExamAnswerRequest,
    TutorMessageRead,
    TutorMessageRequest,
    TutorSendResponse,
)
from app.services.tutor_service import mark_request_cancelled, tutor_service

router = APIRouter()


@router.get("/conversations", response_model=List[ConversationRead], summary="List student AI Tutor conversations")
def list_conversations(
    q: Optional[str] = Query(None, description="Search keyword"),
    subject_id: Optional[int] = Query(None),
    include_archived: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConversationRead]:
    convs = tutor_service.list_conversations(
        db=db, user_id=current_user.id, q=q, subject_id=subject_id, include_archived=include_archived
    )
    return [ConversationRead.model_validate(c) for c in convs]


@router.post("/conversations", response_model=ConversationRead, status_code=status.HTTP_201_CREATED, summary="Create a new AI Tutor conversation")
def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationRead:
    conv = tutor_service.create_conversation(db=db, user_id=current_user.id, data=payload.model_dump())
    return ConversationRead.model_validate(conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse, summary="Get conversation history with verified citations")
def get_conversation_detail(
    conversation_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    try:
        detail = tutor_service.get_conversation_detail(
            db=db, user_id=current_user.id, conversation_id=conversation_id, page=page, limit=limit
        )
        return ConversationDetailResponse(
            conversation=ConversationRead.model_validate(detail["conversation"]),
            messages=[TutorMessageRead.model_validate(m) for m in detail["messages"]],
            total_messages=detail["total_messages"],
            page=detail["page"],
            limit=detail["limit"],
        )
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.patch("/conversations/{conversation_id}", response_model=ConversationRead, summary="Rename, pin, archive, or update conversation modes")
def update_conversation(
    conversation_id: int,
    payload: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationRead:
    try:
        conv = tutor_service.update_conversation(
            db=db,
            user_id=current_user.id,
            conversation_id=conversation_id,
            updates=payload.model_dump(exclude_unset=True),
        )
        return ConversationRead.model_validate(conv)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an AI Tutor conversation")
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        tutor_service.delete_conversation(db=db, user_id=current_user.id, conversation_id=conversation_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=TutorSendResponse,
    dependencies=[Depends(check_rate_limit(max_requests=25, window_seconds=60, key_scope="user"))],
    summary="Send message and receive grounded AI Tutor answer",
)
def send_tutor_message(
    conversation_id: int,
    payload: TutorMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TutorSendResponse:
    res = tutor_service.send_message(
        db=db, user_id=current_user.id, conversation_id=conversation_id, payload=payload.model_dump()
    )
    return TutorSendResponse(
        conversation=ConversationRead.model_validate(res["conversation"]),
        user_message=TutorMessageRead.model_validate(res["user_message"]),
        assistant_message=TutorMessageRead.model_validate(res["assistant_message"]),
    )


@router.post(
    "/conversations/{conversation_id}/stream",
    dependencies=[Depends(check_rate_limit(max_requests=25, window_seconds=60, key_scope="user"))],
    summary="Real-time SSE streaming AI Tutor response",
)
def stream_tutor_message(
    conversation_id: int,
    payload: TutorMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    # Verify conversation ownership before starting stream
    try:
        tutor_service.get_owned_conversation(db=db, user_id=current_user.id, conversation_id=conversation_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)

    data_dict = payload.model_dump()
    uid = current_user.id

    def event_generator():
        with SessionLocal() as stream_db:
            for chunk in tutor_service.stream_message_events(
                db=stream_db,
                user_id=uid,
                conversation_id=conversation_id,
                payload=data_dict,
            ):
                yield chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/conversations/{conversation_id}/cancel", summary="Cancel an active streaming AI Tutor request")
def cancel_tutor_stream(
    conversation_id: int,
    request_uuid: str = Query(..., min_length=4, max_length=64),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        tutor_service.get_owned_conversation(db=db, user_id=current_user.id, conversation_id=conversation_id)
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)
    mark_request_cancelled(request_uuid.strip())
    return {"cancelled": True, "conversation_id": conversation_id, "request_uuid": request_uuid.strip()}


@router.post(
    "/conversations/{conversation_id}/regenerate",
    response_model=TutorSendResponse,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Regenerate response to last student message",
)
def regenerate_last_tutor_response(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TutorSendResponse:
    try:
        res = tutor_service.regenerate_last_response(db=db, user_id=current_user.id, conversation_id=conversation_id)
        return TutorSendResponse(
            conversation=ConversationRead.model_validate(res["conversation"]),
            user_message=TutorMessageRead.model_validate(res["user_message"]),
            assistant_message=TutorMessageRead.model_validate(res["assistant_message"]),
        )
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)


@router.post(
    "/conversations/{conversation_id}/retry",
    response_model=TutorSendResponse,
    dependencies=[Depends(check_rate_limit(max_requests=15, window_seconds=60, key_scope="user"))],
    summary="Retry a failed assistant turn without duplicating user prompt",
)
def retry_failed_tutor_response(
    conversation_id: int,
    message_id: Optional[int] = Query(None, description="Specific failed assistant message ID to retry"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TutorSendResponse:
    res = tutor_service.retry_failed_response(
        db=db, user_id=current_user.id, conversation_id=conversation_id, failed_message_id=message_id
    )
    return TutorSendResponse(
        conversation=ConversationRead.model_validate(res["conversation"]),
        user_message=TutorMessageRead.model_validate(res["user_message"]),
        assistant_message=TutorMessageRead.model_validate(res["assistant_message"]),
    )


@router.post(
    "/exam-answer",
    dependencies=[Depends(check_rate_limit(max_requests=20, window_seconds=60, key_scope="user"))],
    summary="Generate marks-aligned university examination answer",
)
def generate_exam_answer(
    payload: GenerateExamAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return tutor_service.generate_exam_answer(db=db, user_id=current_user.id, payload=payload.model_dump())
    except AppException as ae:
        raise HTTPException(status_code=ae.status_code, detail=ae.message)
