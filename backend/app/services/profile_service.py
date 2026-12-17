"""
Student Profile & Onboarding Service for StudyOrbit AI.
Manages academic constraints, subjects with target exam dates,
and multilingual AI explanation preferences (English, Hindi, Nepali).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from fastapi import status

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import SubjectTopic, SubjectUnit, UploadedDocument
from app.models.learning import (
    AcademicDiagram,
    AcademicNote,
    FlashcardDeck,
    TutorConversation,
)
from app.models.scheduling import ReschedulingProposal, StudySession
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.user import User
from app.schemas.scheduling import AvailabilitySettingUpdate
from app.schemas.student_profile import (
    AvailabilitySyncProposalRequest,
    OnboardingSubmitRequest,
    StudentProfileUpdate,
)
from app.services.ai_model_catalog_service import validate_student_model_selection
from app.services.availability_service import availability_service
from app.services.avatar_storage import (
    cleanup_user_avatar_files,
    save_avatar_bytes,
    validate_avatar_url_payload,
)
from app.services.self_healing_service import self_healing_service

logger = get_logger("studyorbit.profile_service")


class ProfileService:
    """
    Handles student profile queries, onboarding submissions, and ownership enforcement.
    """

    @staticmethod
    def get_or_create_profile(db: Session, user_id: int) -> StudentProfile:
        """
        Retrieves existing StudentProfile or initializes a default profile for the user.
        """
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()

        if not profile:
            profile = StudentProfile(
                user_id=user_id,
                course="B.Tech Computer Science & Engineering",
                semester="7th Semester",
                academic_year="Final Year",
                onboarding_completed=False,
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)

        return profile

    @staticmethod
    def update_profile(
        db: Session,
        user_id: int,
        updates: StudentProfileUpdate,
    ) -> StudentProfile:
        """
        Updates student profile fields with strict ownership, grading scale,
        and administrator AI model catalog validation.
        Never accidentally resets a completed onboarding flow.
        """
        profile = ProfileService.get_or_create_profile(db, user_id)
        user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()

        update_data = updates.model_dump(exclude_unset=True)

        # Validate AI provider & approved model selections before persistence
        if any(k in update_data for k in ("ai_provider", "gemini_model", "openai_model")):
            validate_student_model_selection(
                db=db,
                ai_provider=update_data.get("ai_provider"),
                gemini_model=update_data.get("gemini_model"),
                openai_model=update_data.get("openai_model"),
            )

        # Validate grading scale consistency
        effective_grading_sys = (
            update_data.get("grading_system") or profile.grading_system or "gpa_4"
        ).strip().lower()
        for score_field in ("target_score", "current_score", "target_gpa", "current_gpa"):
            val = update_data.get(score_field)
            if val is None:
                continue
            if score_field in ("target_score", "current_score"):
                if effective_grading_sys == "percentage" and not (0.0 <= val <= 100.0):
                    raise AppException(
                        f"{score_field.replace('_', ' ').title()} must be between 0 and 100 for Percentage grading.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="INVALID_GRADING_SCORE",
                    )
                if effective_grading_sys == "gpa_4" and not (0.0 <= val <= 4.0):
                    raise AppException(
                        f"{score_field.replace('_', ' ').title()} must be between 0.0 and 4.0 for 4.0 GPA.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="INVALID_GRADING_SCORE",
                    )
                if effective_grading_sys == "cgpa_10" and not (0.0 <= val <= 10.0):
                    raise AppException(
                        f"{score_field.replace('_', ' ').title()} must be between 0.0 and 10.0 for 10.0 CGPA.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="INVALID_GRADING_SCORE",
                    )

        # Sync User full_name & academic_level safely
        if "full_name" in update_data and update_data["full_name"] is not None and user:
            user.full_name = str(update_data.pop("full_name")).strip()

        # Protect completed onboarding from accidental reset
        if "onboarding_completed" in update_data and profile.onboarding_completed and update_data["onboarding_completed"] is False:
            update_data.pop("onboarding_completed", None)

        # Keep course, degree_program, major synchronized when edited
        if "degree_program" in update_data and update_data["degree_program"] and "course" not in update_data:
            profile.course = str(update_data["degree_program"]).strip()
        elif "course" in update_data and update_data["course"] and "degree_program" not in update_data:
            profile.degree_program = str(update_data["course"]).strip()

        # Merge JSON preference objects cleanly instead of clobbering unrelated keys
        for dict_field in ("ai_learning_preferences", "notification_preferences", "privacy_preferences"):
            if dict_field in update_data and isinstance(update_data[dict_field], dict):
                current_map = dict(getattr(profile, dict_field, None) or {})
                for k, v in update_data[dict_field].items():
                    current_map[k] = v
                # Privacy / AI preference sync guard for use_personal_context
                if dict_field == "privacy_preferences" and "use_personal_context_in_tutor" in update_data[dict_field]:
                    ai_map = dict(profile.ai_learning_preferences or {})
                    ai_map["use_personal_context"] = bool(update_data[dict_field]["use_personal_context_in_tutor"])
                    profile.ai_learning_preferences = ai_map
                if dict_field == "ai_learning_preferences" and "use_personal_context" in update_data[dict_field]:
                    priv_map = dict(profile.privacy_preferences or {})
                    priv_map["use_personal_context_in_tutor"] = bool(update_data[dict_field]["use_personal_context"])
                    profile.privacy_preferences = priv_map
                if dict_field == "privacy_preferences" and "use_uploaded_documents_in_ai" in update_data[dict_field]:
                    ai_map = dict(profile.ai_learning_preferences or {})
                    ai_map["use_uploaded_documents"] = bool(update_data[dict_field]["use_uploaded_documents_in_ai"])
                    profile.ai_learning_preferences = ai_map
                setattr(profile, dict_field, current_map)
                update_data.pop(dict_field)

        for key, value in update_data.items():
            if key == "avatar_url" and value is not None:
                profile.avatar_url = validate_avatar_url_payload(str(value))
                continue
            if hasattr(profile, key) and value is not None:
                setattr(profile, key, value)

        # Keep legacy target_gpa aligned when target_score updated on GPA/CGPA systems
        if "target_score" in update_data and update_data["target_score"] is not None:
            if effective_grading_sys in ("gpa_4", "cgpa_10"):
                profile.target_gpa = float(update_data["target_score"])
        if "current_score" in update_data and update_data["current_score"] is not None:
            if effective_grading_sys in ("gpa_4", "cgpa_10"):
                profile.current_gpa = float(update_data["current_score"])

        # Keep daily_available_hours synced with StudentAvailabilitySetting when updated
        if "daily_available_hours" in update_data and update_data["daily_available_hours"] is not None:
            avail_setting = availability_service.get_or_create_settings(db, user_id)
            avail_setting.daily_target_hours = float(update_data["daily_available_hours"])

        if user:
            term_part = profile.semester or profile.trimester or profile.current_term_label or profile.academic_system
            user.academic_level = f"{profile.academic_year} ({term_part})" if term_part else profile.academic_year

        db.commit()
        db.refresh(profile)
        logger.info(f"Student profile updated for user_id={user_id}")
        return profile

    @staticmethod
    def complete_onboarding(
        db: Session,
        user: User,
        payload: OnboardingSubmitRequest,
    ) -> StudentProfile:
        """
        Processes multi-step onboarding wizard submission.
        Persists academic details, availability, multilingual preferences (en/hi/ne),
        enrolled subjects with exam dates, and flags onboarding as completed.
        """
        profile = ProfileService.get_or_create_profile(db, user.id)

        profile.course = payload.course.strip()
        profile.university = payload.university.strip() if payload.university else ""
        profile.academic_system = payload.academic_system
        profile.semester = (payload.semester or "").strip()
        profile.trimester = (payload.trimester or "").strip()
        profile.academic_year = payload.academic_year.strip()
        profile.grading_system = payload.grading_system
        profile.target_score = payload.target_score
        profile.target_gpa = payload.target_gpa or 3.85
        profile.daily_available_hours = payload.daily_available_hours
        profile.preferred_study_times = payload.preferred_study_times
        if payload.weekly_availability:
            profile.weekly_availability = payload.weekly_availability
        profile.topic_difficulty_preference = payload.topic_difficulty_preference
        profile.learning_goals = payload.learning_goals
        profile.preferred_language = payload.preferred_language  # 'en', 'hi', or 'ne'
        profile.onboarding_completed = True
        profile.onboarding_completed_at = datetime.now(timezone.utc)
        profile.onboarding_current_step = 5

        # Clear existing subjects and insert newly submitted subjects
        db.execute(delete(StudentSubject).where(StudentSubject.profile_id == profile.id))

        for subj_input in payload.subjects:
            subject_entity = StudentSubject(
                user_id=user.id,
                profile_id=profile.id,
                code=subj_input.code.strip().upper(),
                name=subj_input.name.strip(),
                credits=subj_input.credits,
                exam_date=subj_input.exam_date,
                target_grade=subj_input.target_grade,
            )
            db.add(subject_entity)

        # Sync user's academic_level alias
        user.academic_level = f"{payload.academic_year} ({payload.semester})"

        db.commit()
        db.refresh(profile)

        logger.info(
            f"Onboarding completed for user {user.email} (ID: {user.id}) "
            f"with {len(payload.subjects)} subjects in language '{payload.preferred_language}'."
        )
        return profile

    @staticmethod
    def save_onboarding_step(db: Session, user_id: int, step: int) -> StudentProfile:
        """
        Saves intermediate onboarding wizard step for resumption.
        """
        profile = ProfileService.get_or_create_profile(db, user_id)
        profile.onboarding_current_step = step
        db.commit()
        db.refresh(profile)
        return profile

    @staticmethod
    def update_avatar(db: Session, user_id: int, avatar_url: str) -> StudentProfile:
        """
        Validates and updates profile picture URL or base64 data cleanly.
        """
        validated = validate_avatar_url_payload(avatar_url)
        profile = ProfileService.get_or_create_profile(db, user_id)
        profile.avatar_url = validated
        db.commit()
        db.refresh(profile)
        return profile

    @staticmethod
    def upload_avatar_file(
        db: Session,
        user_id: int,
        raw_bytes: bytes,
        declared_mime: Optional[str] = None,
    ) -> StudentProfile:
        """
        Validates uploaded binary image bytes (JPG/PNG/WebP <= 5 MB via magic bytes),
        stores safely on server disk, and updates StudentProfile.avatar_url.
        """
        avatar_path = save_avatar_bytes(user_id, raw_bytes, declared_mime=declared_mime)
        profile = ProfileService.get_or_create_profile(db, user_id)
        profile.avatar_url = avatar_path
        db.commit()
        db.refresh(profile)
        return profile

    @staticmethod
    def remove_avatar(db: Session, user_id: int) -> StudentProfile:
        """
        Removes custom avatar file/data, reverting cleanly to dynamic initials avatar.
        """
        cleanup_user_avatar_files(user_id)
        profile = ProfileService.get_or_create_profile(db, user_id)
        profile.avatar_url = ""
        db.commit()
        db.refresh(profile)
        return profile

    @staticmethod
    def reset_supported_defaults(
        db: Session,
        user_id: int,
        sections: Optional[List[str]] = None,
    ) -> StudentProfile:
        """
        Resets only user-selectable preference sections cleanly back to defaults
        without touching enrolled subjects, academic standing, or user credentials.
        """
        profile = ProfileService.get_or_create_profile(db, user_id)
        target_sections = set(
            sections
            or [
                "ai_learning_preferences",
                "notification_preferences",
                "privacy_preferences",
                "theme_preference",
            ]
        )

        if "ai_learning_preferences" in target_sections:
            profile.ai_learning_preferences = {
                "default_teaching_mode": "concept_learning",
                "default_answer_length": "balanced",
                "default_exam_marks": 5,
                "default_source_mode": "hybrid",
                "include_diagrams": False,
                "include_examples": True,
                "include_formulas": True,
                "include_revision_summary": False,
                "include_citations": True,
                "use_personal_context": True,
                "use_uploaded_documents": True,
            }
            profile.preferred_language = "en"
            profile.topic_difficulty_preference = "balanced"
            profile.ai_provider = "gemini"
            profile.gemini_model = "gemini-3.1-flash-lite-preview"

        if "notification_preferences" in target_sections:
            profile.notification_preferences = {
                "study_session_reminders": True,
                "missed_session_alerts": True,
                "rescheduling_proposals": True,
                "exam_countdown_alerts": True,
                "revision_reminders": True,
                "in_app_notifications": True,
                "email_notifications": False,
            }

        if "privacy_preferences" in target_sections:
            profile.privacy_preferences = {
                "use_personal_context_in_tutor": True,
                "use_uploaded_documents_in_ai": True,
                "save_tutor_history": True,
                "save_study_analytics": True,
            }

        if "theme_preference" in target_sections:
            profile.theme_preference = "system"

        db.commit()
        db.refresh(profile)
        return profile

    @staticmethod
    def export_student_data(db: Session, user_id: int) -> Dict[str, Any]:
        """
        Exports strictly student-owned academic & settings data in structured JSON.
        Never includes password hashes, refresh tokens, API keys, or other users' data.
        """
        user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
        profile = ProfileService.get_or_create_profile(db, user_id)
        subjects = list(
            db.execute(
                select(StudentSubject).where(StudentSubject.user_id == user_id)
            ).scalars().all()
        )
        documents = list(
            db.execute(
                select(UploadedDocument).where(UploadedDocument.user_id == user_id)
            ).scalars().all()
        )
        conversations = list(
            db.execute(
                select(TutorConversation).where(TutorConversation.user_id == user_id)
            ).scalars().all()
        )
        notes = list(
            db.execute(
                select(AcademicNote).where(AcademicNote.user_id == user_id)
            ).scalars().all()
        )
        decks = list(
            db.execute(
                select(FlashcardDeck).where(FlashcardDeck.user_id == user_id)
            ).scalars().all()
        )
        sessions = list(
            db.execute(
                select(StudySession).where(StudySession.user_id == user_id)
            ).scalars().all()
        )

        return {
            "export_version": "1.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "account": {
                "id": user.id if user else user_id,
                "full_name": user.full_name if user else "",
                "email": user.email if user else "",
                "role": user.role if user else "student",
                "is_email_verified": bool(user.is_email_verified) if user else False,
                "created_at": user.created_at.isoformat() if user and user.created_at else None,
            },
            "profile": {
                "bio": profile.bio,
                "university": profile.university,
                "degree_program": profile.degree_program or profile.course,
                "major": profile.major or profile.course,
                "academic_system": profile.academic_system,
                "academic_year": profile.academic_year,
                "program_duration_years": profile.program_duration_years,
                "semester": profile.semester,
                "trimester": profile.trimester,
                "current_term_label": profile.current_term_label,
                "grading_system": profile.grading_system,
                "target_score": profile.target_score,
                "current_score": profile.current_score,
                "preferred_language": profile.preferred_language,
                "daily_available_hours": profile.daily_available_hours,
                "weekly_availability": profile.weekly_availability,
                "learning_goals": profile.learning_goals,
                "ai_provider": profile.ai_provider,
                "gemini_model": profile.gemini_model,
                "ai_learning_preferences": profile.ai_learning_preferences,
                "notification_preferences": profile.notification_preferences,
                "privacy_preferences": profile.privacy_preferences,
                "theme_preference": profile.theme_preference,
            },
            "subjects": [
                {
                    "id": s.id,
                    "code": s.code,
                    "name": s.name,
                    "credits": s.credits,
                    "exam_date": s.exam_date.isoformat() if s.exam_date else None,
                    "target_grade": s.target_grade,
                    "syllabus_status": s.syllabus_status,
                }
                for s in subjects
            ],
            "uploaded_documents": [
                {
                    "id": d.id,
                    "filename": d.filename,
                    "file_type": d.file_type,
                    "status": d.status,
                    "indexing_status": d.indexing_status,
                    "indexed_chunks_count": d.indexed_chunks_count,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
                for d in documents
            ],
            "study_sessions_count": len(sessions),
            "study_sessions": [
                {
                    "id": sess.id,
                    "title": sess.title,
                    "scheduled_date": sess.scheduled_date.isoformat() if sess.scheduled_date else None,
                    "start_time": sess.start_time,
                    "end_time": sess.end_time,
                    "status": sess.status,
                    "is_locked": sess.is_locked,
                }
                for sess in sessions[:200]
            ],
            "tutor_conversations": [
                {
                    "id": c.id,
                    "title": c.title,
                    "teaching_mode": c.teaching_mode,
                    "source_mode": c.source_mode,
                    "preferred_language": c.preferred_language,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                }
                for c in conversations
            ],
            "learning_artifacts": {
                "notes_count": len(notes),
                "flashcard_decks_count": len(decks),
            },
        }

    @staticmethod
    def purge_student_conversations(db: Session, user_id: int) -> int:
        """Deletes strictly the authenticated student's AI Tutor conversations."""
        convs = list(
            db.execute(
                select(TutorConversation).where(TutorConversation.user_id == user_id)
            ).scalars().all()
        )
        deleted_count = len(convs)
        for c in convs:
            db.delete(c)
        db.commit()
        logger.info(f"Purged {deleted_count} tutor conversation(s) for user_id={user_id}")
        return deleted_count

    @staticmethod
    def sync_availability_and_detect_conflicts(
        db: Session,
        user_id: int,
        payload: AvailabilitySyncProposalRequest,
    ) -> Dict[str, Any]:
        """
        Syncs student availability preferences across StudentProfile and Phase 6
        StudentAvailabilitySetting, then detects conflicting future unlocked sessions
        and optionally synthesizes a pending self-healing proposal (NEVER modifying completed/locked sessions).
        """
        profile = ProfileService.get_or_create_profile(db, user_id)

        if payload.weekly_availability is not None:
            profile.weekly_availability = payload.weekly_availability
        eff_daily = payload.daily_hours_limit if payload.daily_hours_limit is not None else payload.daily_target_hours
        if eff_daily is not None:
            profile.daily_available_hours = max(1, int(round(eff_daily)))
        eff_periods = payload.preferred_periods if payload.preferred_periods is not None else payload.preferred_study_periods
        if eff_periods is not None:
            profile.preferred_study_times = eff_periods
        db.commit()

        weekday_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        update_kwargs: Dict[str, Any] = {}
        if eff_daily is not None:
            update_kwargs["daily_hours_limit"] = eff_daily
        if payload.preferred_session_minutes is not None:
            update_kwargs["preferred_session_minutes"] = payload.preferred_session_minutes
        eff_short_break = payload.short_break_minutes if payload.short_break_minutes is not None else payload.break_duration_minutes
        if eff_short_break is not None:
            update_kwargs["short_break_minutes"] = eff_short_break
        if payload.long_break_minutes is not None:
            update_kwargs["long_break_minutes"] = payload.long_break_minutes
        if payload.max_continuous_study_minutes is not None:
            update_kwargs["max_continuous_study_minutes"] = payload.max_continuous_study_minutes
        if payload.timezone is not None:
            update_kwargs["timezone"] = payload.timezone
        if payload.rest_days is not None:
            normalized_rest: List[str] = []
            for d in payload.rest_days:
                if isinstance(d, int) and 0 <= d < 7:
                    normalized_rest.append(weekday_names[d])
                elif isinstance(d, str) and d.strip():
                    normalized_rest.append(d.strip())
            update_kwargs["rest_days"] = normalized_rest
        if eff_periods is not None:
            update_kwargs["preferred_periods"] = eff_periods
        eff_auto = (
            payload.auto_apply_low_impact_reschedules
            if payload.auto_apply_low_impact_reschedules is not None
            else payload.auto_reschedule_low_impact
        )
        if eff_auto is not None:
            update_kwargs["auto_apply_low_impact_reschedules"] = eff_auto

        setting = availability_service.update_settings(
            db, user_id, AvailabilitySettingUpdate(**update_kwargs)
        )

        conflicts = self_healing_service.find_sessions_conflicting_with_availability(db, user_id)
        proposal_payload = None
        if conflicts and payload.generate_proposal_if_conflicts:
            try:
                proposal = self_healing_service.create_rescheduling_proposal(
                    db=db,
                    user_id=user_id,
                    trigger_reason="availability_changed",
                    affected_session_ids=[c.id for c in conflicts],
                )
                proposal_payload = {
                    "id": proposal.id,
                    "status": proposal.status,
                    "summary": proposal.summary,
                    "affected_sessions_count": len(conflicts),
                }
            except AppException as exc:
                logger.info(f"Availability conflict proposal skipped cleanly: {exc.message}")

        # Compute weekly window capacity & daily warning
        windows = availability_service.list_windows(db, user_id)
        rest_set = {r.lower() for r in (setting.rest_days or [])}
        weekly_avail_mins = sum(
            max(0, w.end_minute - w.start_minute)
            for w in windows
            if w.is_active and w.window_type in ("available", "preferred_study")
            and weekday_names[w.day_of_week].lower() not in rest_set
        )
        weekly_blocked_mins = sum(
            max(0, w.end_minute - w.start_minute)
            for w in windows
            if w.is_active and w.window_type in ("college", "work", "personal_commitment")
            and weekday_names[w.day_of_week].lower() not in rest_set
        )
        max_weekly_hours = round(max(0, weekly_avail_mins - weekly_blocked_mins) / 60.0, 2)
        active_days = max(1, 7 - len(setting.rest_days or []))
        target_weekly_hours = round(float(setting.daily_hours_limit) * active_days, 2)

        capacity_warning = None
        if windows and target_weekly_hours > max_weekly_hours:
            capacity_warning = (
                f"Target weekly workload ({target_weekly_hours} hrs/week across {active_days} active days) "
                f"exceeds configured free slot windows ({max_weekly_hours} hrs/week)."
            )

        return {
            "synced": True,
            "daily_hours_limit": setting.daily_hours_limit,
            "daily_target_hours": setting.daily_hours_limit,
            "timezone": setting.timezone,
            "rest_days": setting.rest_days or [],
            "max_weekly_available_hours": max_weekly_hours,
            "target_weekly_hours": target_weekly_hours,
            "capacity_warning": capacity_warning,
            "conflicting_sessions_count": len(conflicts),
            "conflicting_session_ids": [c.id for c in conflicts],
            "proposal": proposal_payload,
        }


profile_service = ProfileService()
