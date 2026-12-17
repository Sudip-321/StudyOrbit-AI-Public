"""
Student Profile Endpoints for StudyOrbit AI.
Enforces ownership checks ensuring students can only access and update their own records.
"""

from typing import Any, Dict, Optional
from fastapi import APIRouter, Body, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.user import User
from app.schemas.student_profile import (
    AvailabilitySyncProposalRequest,
    PrivacyPurgeConversationsRequest,
    ProfileResetDefaultsRequest,
    StudentProfileRead,
    StudentProfileUpdate,
)
from app.schemas.auth import MessageResponse
from app.services.ai_model_catalog_service import build_student_ai_meta
from app.services.avatar_storage import resolve_avatar_file_path
from app.services.profile_service import profile_service

router = APIRouter(prefix="/profile", tags=["Student Profile Management"])


@router.get(
    "/",
    response_model=StudentProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Get current student's academic profile and enrolled subjects",
)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileRead:
    """
    Retrieves the authenticated user's academic constraints and subject goals.
    Strictly scoped to the requesting user via JWT authentication.
    """
    profile = profile_service.get_or_create_profile(db, current_user.id)
    return profile


@router.put(
    "/",
    response_model=StudentProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Update current student's academic constraints and availability",
)
def update_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileRead:
    """
    Updates student study parameters (hours, language, GPA, models) with ownership verification.
    """
    updated = profile_service.update_profile(db, current_user.id, payload)
    return updated


@router.post(
    "/avatar",
    response_model=StudentProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Upload or update profile picture avatar",
)
def update_avatar(
    payload: Dict[str, str] = Body(..., example={"avatar_url": "data:image/png;base64,..."}),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileRead:
    """
    Saves an avatar URL or Base64 data string to the authenticated student's profile.
    """
    avatar_url = payload.get("avatar_url", "")
    return profile_service.update_avatar(db, current_user.id, avatar_url)


@router.delete(
    "/avatar",
    response_model=StudentProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Remove profile picture, restoring dynamic initials avatar",
)
def remove_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileRead:
    """
    Clears the avatar URL on the student's profile, restoring the dynamic initials badge.
    """
    return profile_service.remove_avatar(db, current_user.id)


@router.post(
    "/avatar/upload",
    response_model=StudentProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Upload and validate binary avatar image (JPG/PNG/WebP <= 5MB)",
)
async def upload_profile_avatar_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileRead:
    raw = await file.read()
    return profile_service.upload_avatar_file(
        db=db,
        user_id=current_user.id,
        raw_bytes=raw,
        declared_mime=file.content_type,
    )


@router.get(
    "/avatar/file/{filename}",
    status_code=status.HTTP_200_OK,
    summary="Serve validated stored avatar image safely",
)
def get_uploaded_avatar_file(filename: str) -> FileResponse:
    target = resolve_avatar_file_path(filename)
    return FileResponse(path=str(target))


@router.get(
    "/ai-preferences-meta",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Get administrator-approved AI models, runtime status, fallback notices, and RAG mode",
)
def get_student_ai_preferences_meta(
    live_check: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    profile = profile_service.get_or_create_profile(db, current_user.id)
    return build_student_ai_meta(db, profile, include_live_check=live_check)


@router.post(
    "/reset-defaults",
    response_model=StudentProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Reset supported student preferences to defaults cleanly",
)
def reset_supported_preferences(
    payload: Optional[ProfileResetDefaultsRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileRead:
    sections = payload.sections if payload else None
    return profile_service.reset_supported_defaults(db, current_user.id, sections=sections)


@router.post(
    "/availability-sync",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Sync availability settings and check Phase 6 timetable conflicts",
)
def sync_availability_and_proposals(
    payload: AvailabilitySyncProposalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return profile_service.sync_availability_and_detect_conflicts(db, current_user.id, payload)


@router.get(
    "/privacy/export-data",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Export authenticated student's own academic and preference records as JSON",
)
def export_my_study_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return profile_service.export_student_data(db, current_user.id)


@router.delete(
    "/privacy/conversations",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Purge authenticated student's AI Tutor conversations upon explicit confirmation",
)
def purge_my_tutor_conversations(
    payload: PrivacyPurgeConversationsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not payload.confirm:
        raise AppException(
            message="Confirmation is required before deleting your AI Tutor conversations.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CONFIRMATION_REQUIRED",
        )
    deleted = profile_service.purge_student_conversations(db, current_user.id)
    return {
        "success": True,
        "deleted_conversations": deleted,
        "message": f"Cleared {deleted} AI Tutor conversation(s) cleanly.",
    }
