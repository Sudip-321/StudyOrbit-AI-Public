"""
Student Onboarding Endpoints for StudyOrbit AI.
Accepts multi-step onboarding wizard payloads, persists enrolled subjects with exam dates,
and configures multilingual AI explanation preferences (English, Hindi, Nepali).
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.student_profile import (
    StudentProfileRead,
    OnboardingSubmitRequest,
    OnboardingStepUpdateRequest,
)
from app.services.profile_service import profile_service

router = APIRouter(prefix="/onboarding", tags=["Student Onboarding Wizard"])


@router.get(
    "/status",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Check whether current student has completed onboarding",
)
def check_onboarding_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Returns boolean indicating whether the student has completed initial onboarding,
    and returns current step for seamless resumption.
    """
    profile = profile_service.get_or_create_profile(db, current_user.id)
    return {
        "user_id": current_user.id,
        "email": current_user.email,
        "onboarding_completed": profile.onboarding_completed,
        "onboarding_current_step": profile.onboarding_current_step,
        "onboarding_completed_at": profile.onboarding_completed_at,
        "academic_system": profile.academic_system,
        "grading_system": profile.grading_system,
        "preferred_language": profile.preferred_language,
        "course": profile.course,
        "enrolled_subjects_count": len(profile.subjects),
    }


@router.patch(
    "/step",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Save current intermediate onboarding wizard step for resumption",
)
def update_onboarding_step(
    payload: OnboardingStepUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Persists current wizard step (1 to 5) so partially onboarded students resume smoothly.
    """
    profile = profile_service.save_onboarding_step(db, current_user.id, payload.step)
    return {
        "user_id": current_user.id,
        "onboarding_current_step": profile.onboarding_current_step,
    }


@router.post(
    "/submit",
    response_model=StudentProfileRead,
    status_code=status.HTTP_200_OK,
    summary="Submit complete multi-step student onboarding wizard data",
)
def submit_onboarding(
    payload: OnboardingSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileRead:
    """
    Finalizes the student onboarding wizard:
    - Persists course, institution, semester, and academic year
    - Configures daily hours, preferred study rhythm, and topic difficulty
    - Saves academic goals and multilingual preferences (English, Hindi, Nepali)
    - Records enrolled subjects with target exam dates
    - Marks onboarding as completed in PostgreSQL
    """
    updated_profile = profile_service.complete_onboarding(db, current_user, payload)
    return updated_profile
