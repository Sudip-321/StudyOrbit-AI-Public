"""
Student Availability & Time-Slot Resolution Service for StudyOrbit AI Phase 6.
Manages recurring weekday windows, college/work commitments, holidays/exceptions,
timezone validation, and deterministic free-slot computation.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.scheduling import (
    AvailabilityException,
    AvailabilityWindow,
    StudentAvailabilitySetting,
    StudySession,
)
from app.models.student_profile import StudentProfile
from app.schemas.scheduling import (
    AvailabilityExceptionCreate,
    AvailabilitySettingUpdate,
    AvailabilityWindowCreate,
    minutes_to_hhmm,
    parse_hhmm_to_minutes,
)

logger = get_logger("studyorbit.services.availability")

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

PERIOD_RANGES = {
    "morning": (6 * 60, 12 * 60),
    "afternoon": (12 * 60, 17 * 60),
    "evening": (17 * 60, 21 * 60),
    "late_evening": (19 * 60, 23 * 60),
    "night": (21 * 60, 23 * 60 + 45),
}


def subtract_intervals(
    base_intervals: List[Tuple[int, int]], blocked: List[Tuple[int, int]]
) -> List[Tuple[int, int]]:
    """
    Deterministically subtracts blocked intervals [b_start, b_end) from base intervals.
    Returns sorted non-overlapping free intervals.
    """
    result = sorted(base_intervals)
    for b_start, b_end in blocked:
        next_result: List[Tuple[int, int]] = []
        for a_start, a_end in result:
            if b_end <= a_start or b_start >= a_end:
                next_result.append((a_start, a_end))
            else:
                if a_start < b_start:
                    next_result.append((a_start, b_start))
                if b_end < a_end:
                    next_result.append((b_end, a_end))
        result = next_result
    return [iv for iv in result if (iv[1] - iv[0]) >= 15]


def merge_intervals(intervals: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    if not intervals:
        return []
    sorted_ivs = sorted(intervals)
    merged = [sorted_ivs[0]]
    for start, end in sorted_ivs[1:]:
        prev_s, prev_e = merged[-1]
        if start <= prev_e:
            merged[-1] = (prev_s, max(prev_e, end))
        else:
            merged.append((start, end))
    return merged


def intervals_overlap(s1: int, e1: int, s2: int, e2: int) -> bool:
    return max(s1, s2) < min(e1, e2)


class AvailabilityService:
    """Manages student scheduling settings, weekly windows, exceptions, and slot extraction."""

    def get_or_create_settings(self, db: Session, user_id: int) -> StudentAvailabilitySetting:
        setting = db.execute(
            select(StudentAvailabilitySetting).where(StudentAvailabilitySetting.user_id == user_id)
        ).scalar_one_or_none()
        if setting:
            return setting

        # Synchronize initial defaults from StudentProfile if available
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()

        daily_limit = float(profile.daily_available_hours) if profile else 4.0
        pref_periods = list(profile.preferred_study_times) if (profile and profile.preferred_study_times) else ["morning", "evening"]

        setting = StudentAvailabilitySetting(
            user_id=user_id,
            timezone="Asia/Kolkata",
            daily_hours_limit=daily_limit,
            preferred_session_minutes=60,
            short_break_minutes=10,
            long_break_minutes=25,
            max_continuous_study_minutes=120,
            rest_days=[],
            preferred_periods=pref_periods,
            auto_apply_low_impact_reschedules=False,
        )
        db.add(setting)
        db.commit()
        db.refresh(setting)
        return setting

    def update_settings(
        self, db: Session, user_id: int, payload: AvailabilitySettingUpdate
    ) -> StudentAvailabilitySetting:
        setting = self.get_or_create_settings(db, user_id)
        updates = payload.model_dump(exclude_unset=True)

        if "timezone" in updates and updates["timezone"]:
            try:
                ZoneInfo(updates["timezone"])
            except ZoneInfoNotFoundError:
                raise AppException(
                    message=f"Invalid IANA timezone identifier: '{updates['timezone']}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_TIMEZONE",
                )

        if "rest_days" in updates and updates["rest_days"] is not None:
            valid_days = set(WEEKDAY_NAMES)
            cleaned = [d.strip().capitalize() for d in updates["rest_days"] if d.strip()]
            for d in cleaned:
                if d not in valid_days:
                    raise AppException(
                        message=f"Invalid weekday name '{d}'. Must be Monday..Sunday.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="INVALID_REST_DAY",
                    )
            updates["rest_days"] = cleaned

        for key, value in updates.items():
            setattr(setting, key, value)

        # Synchronize back to StudentProfile for consistency across dashboard/onboarding
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()
        if profile:
            if "daily_hours_limit" in updates:
                profile.daily_available_hours = max(1, min(16, int(round(setting.daily_hours_limit))))
            if "preferred_periods" in updates:
                profile.preferred_study_times = setting.preferred_periods

        db.commit()
        db.refresh(setting)

        from app.services.learning_evidence_service import learning_evidence_service
        learning_evidence_service.safe_emit(
            db,
            user_id=user_id,
            event_type="availability_changed",
            source_table="student_availability_settings",
            source_record_id=setting.id,
            dedup_suffix=datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f"),
            metadata={
                "daily_hours_limit": setting.daily_hours_limit,
                "timezone": setting.timezone,
            },
        )

        return setting

    def list_windows(self, db: Session, user_id: int) -> List[AvailabilityWindow]:
        return list(
            db.execute(
                select(AvailabilityWindow)
                .where(AvailabilityWindow.user_id == user_id)
                .order_by(AvailabilityWindow.day_of_week, AvailabilityWindow.start_time)
            )
            .scalars()
            .all()
        )

    def create_window(
        self, db: Session, user_id: int, payload: AvailabilityWindowCreate
    ) -> AvailabilityWindow:
        new_s = parse_hhmm_to_minutes(payload.start_time)
        new_e = parse_hhmm_to_minutes(payload.end_time)

        existing = db.execute(
            select(AvailabilityWindow).where(
                AvailabilityWindow.user_id == user_id,
                AvailabilityWindow.day_of_week == payload.day_of_week,
                AvailabilityWindow.is_active.is_(True),
            )
        ).scalars().all()

        is_new_study = payload.window_type in ("available", "preferred_study")
        for w in existing:
            ex_s = parse_hhmm_to_minutes(w.start_time)
            ex_e = parse_hhmm_to_minutes(w.end_time)
            if intervals_overlap(new_s, new_e, ex_s, ex_e):
                is_existing_study = w.window_type in ("available", "preferred_study")
                # Reject overlapping availability windows or study vs commitment conflicts
                if is_new_study == is_existing_study:
                    raise AppException(
                        message=f"Overlapping {payload.window_type} window on {WEEKDAY_NAMES[payload.day_of_week]} ({w.start_time}-{w.end_time}).",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="OVERLAPPING_AVAILABILITY_WINDOW",
                    )
                else:
                    raise AppException(
                        message=f"Window conflicts with existing {w.window_type} block ({w.start_time}-{w.end_time}) on {WEEKDAY_NAMES[payload.day_of_week]}.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="AVAILABILITY_COMMITMENT_CONFLICT",
                    )

        window = AvailabilityWindow(
            user_id=user_id,
            day_of_week=payload.day_of_week,
            start_time=payload.start_time,
            end_time=payload.end_time,
            window_type=payload.window_type,
            label=payload.label or "",
            is_active=payload.is_active,
        )
        db.add(window)
        db.commit()
        db.refresh(window)
        return window

    def delete_window(self, db: Session, user_id: int, window_id: int) -> None:
        window = db.execute(
            select(AvailabilityWindow).where(
                AvailabilityWindow.id == window_id,
                AvailabilityWindow.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not window:
            raise AppException(
                message="Availability window not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="WINDOW_NOT_FOUND",
            )
        db.delete(window)
        db.commit()

    def list_exceptions(self, db: Session, user_id: int) -> List[AvailabilityException]:
        return list(
            db.execute(
                select(AvailabilityException)
                .where(AvailabilityException.user_id == user_id)
                .order_by(AvailabilityException.exception_date)
            )
            .scalars()
            .all()
        )

    def create_exception(
        self, db: Session, user_id: int, payload: AvailabilityExceptionCreate
    ) -> AvailabilityException:
        exc = AvailabilityException(
            user_id=user_id,
            exception_date=payload.exception_date,
            is_full_day_unavailable=payload.is_full_day_unavailable,
            start_time=payload.start_time,
            end_time=payload.end_time,
            exception_type=payload.exception_type,
            reason=payload.reason or "",
        )
        db.add(exc)
        db.commit()
        db.refresh(exc)
        return exc

    def delete_exception(self, db: Session, user_id: int, exception_id: int) -> None:
        exc = db.execute(
            select(AvailabilityException).where(
                AvailabilityException.id == exception_id,
                AvailabilityException.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not exc:
            raise AppException(
                message="Availability exception not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="EXCEPTION_NOT_FOUND",
            )
        db.delete(exc)
        db.commit()

    def get_student_today(self, setting: StudentAvailabilitySetting) -> date:
        try:
            tz = ZoneInfo(setting.timezone)
        except Exception:
            tz = ZoneInfo("Asia/Kolkata")
        return datetime.now(tz).date()

    def get_student_now(self, setting: StudentAvailabilitySetting) -> datetime:
        try:
            tz = ZoneInfo(setting.timezone)
        except Exception:
            tz = ZoneInfo("Asia/Kolkata")
        return datetime.now(tz)

    def compute_free_slots_for_date_range(
        self,
        db: Session,
        user_id: int,
        start_date: date,
        end_date: date,
        include_locked_sessions: bool = True,
        exclude_session_ids: Optional[List[int]] = None,
    ) -> Dict[date, Dict[str, object]]:
        """
        Determines exact free study intervals [(start_min, end_min)] and remaining daily minute capacity
        for each date in [start_date, end_date].
        Respects:
        - Explicit weekday available/preferred_study windows (or fallback to preferred_periods if no windows set)
        - Rest days
        - Date exceptions / holidays / unavailable dates
        - Commitments (college, work, personal_commitment)
        - Locked / already approved existing study sessions
        - Daily hours limit
        """
        setting = self.get_or_create_settings(db, user_id)
        windows = self.list_windows(db, user_id)
        exceptions = db.execute(
            select(AvailabilityException).where(
                AvailabilityException.user_id == user_id,
                AvailabilityException.exception_date >= start_date,
                AvailabilityException.exception_date <= end_date,
            )
        ).scalars().all()

        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()
        weekly_hours_map: Dict[str, int] = (profile.weekly_availability if profile and profile.weekly_availability else {})

        existing_sessions = []
        if include_locked_sessions:
            q = select(StudySession).where(
                StudySession.user_id == user_id,
                StudySession.scheduled_date >= start_date,
                StudySession.scheduled_date <= end_date,
                StudySession.status.in_(["scheduled", "in_progress", "completed", "partially_completed"]),
            )
            existing_sessions = list(db.execute(q).scalars().all())

        exclude_set = set(exclude_session_ids or [])
        exc_by_date: Dict[date, List[AvailabilityException]] = {}
        for e in exceptions:
            exc_by_date.setdefault(e.exception_date, []).append(e)

        sessions_by_date: Dict[date, List[StudySession]] = {}
        for s in existing_sessions:
            if s.id in exclude_set:
                continue
            sessions_by_date.setdefault(s.scheduled_date, []).append(s)

        # Default fallback period intervals if student has not added explicit weekday study windows
        active_windows = [w for w in windows if w.is_active]
        has_any_explicit_study_windows = any(
            w.window_type in ("available", "preferred_study") for w in active_windows
        )

        results: Dict[date, Dict[str, object]] = {}
        cur = start_date
        rest_days_lower = {r.lower() for r in (setting.rest_days or [])}

        # Check current wall clock if start_date == today so we don't schedule in the past
        now_local = self.get_student_now(setting)
        today_local = now_local.date()
        now_minutes = now_local.hour * 60 + now_local.minute

        while cur <= end_date:
            wd = cur.weekday()
            wd_name = WEEKDAY_NAMES[wd]
            wd_short = wd_name[:3]
            day_exceptions = exc_by_date.get(cur, [])

            # Check full-day holiday/unavailable or weekly rest day
            if wd_name.lower() in rest_days_lower or any(e.is_full_day_unavailable for e in day_exceptions):
                results[cur] = {
                    "free_intervals": [],
                    "max_minutes": 0,
                    "already_allocated_minutes": sum(s.planned_duration_minutes for s in sessions_by_date.get(cur, [])),
                    "reason": "Rest day or holiday/unavailable exception",
                }
                cur += timedelta(days=1)
                continue

            # Determine base study windows for this weekday
            custom_hours_excs = [e for e in day_exceptions if not e.is_full_day_unavailable and e.exception_type == "custom_hours" and e.start_time and e.end_time]
            if custom_hours_excs:
                study_ivs = [(parse_hhmm_to_minutes(e.start_time), parse_hhmm_to_minutes(e.end_time)) for e in custom_hours_excs]
            elif has_any_explicit_study_windows:
                day_study_wins = [w for w in active_windows if w.day_of_week == wd and w.window_type in ("available", "preferred_study")]
                study_ivs = [(parse_hhmm_to_minutes(w.start_time), parse_hhmm_to_minutes(w.end_time)) for w in day_study_wins]
            else:
                # Build intervals from preferred_periods (or default 17:00-22:00)
                pref_ivs = [PERIOD_RANGES[p] for p in (setting.preferred_periods or ["evening"]) if p in PERIOD_RANGES]
                if not pref_ivs:
                    pref_ivs = [(17 * 60, 22 * 60)]
                study_ivs = merge_intervals(pref_ivs)

            # Collect blocked intervals: commitments + partial exceptions + existing active/locked sessions
            blocked_ivs: List[Tuple[int, int]] = []
            for w in active_windows:
                if w.day_of_week == wd and w.window_type in ("college", "work", "personal_commitment"):
                    blocked_ivs.append((parse_hhmm_to_minutes(w.start_time), parse_hhmm_to_minutes(w.end_time)))
            for e in day_exceptions:
                if not e.is_full_day_unavailable and e.exception_type != "custom_hours" and e.start_time and e.end_time:
                    blocked_ivs.append((parse_hhmm_to_minutes(e.start_time), parse_hhmm_to_minutes(e.end_time)))

            already_allocated = 0
            for s in sessions_by_date.get(cur, []):
                s_min = parse_hhmm_to_minutes(s.start_time)
                e_min = parse_hhmm_to_minutes(s.end_time)
                # Keep break buffer around existing sessions
                blocked_ivs.append((max(0, s_min - setting.short_break_minutes), min(1439, e_min + setting.short_break_minutes)))
                already_allocated += s.planned_duration_minutes

            # If cur is today, block past time up to now + 10 mins (rounded to 5)
            if cur == today_local:
                cutoff = min(1439, ((now_minutes + 14) // 5) * 5)
                if cutoff > 0:
                    blocked_ivs.append((0, cutoff))

            free_ivs = subtract_intervals(study_ivs, blocked_ivs)

            # Calculate max daily minutes from settings & weekly availability map
            base_daily_hours = float(setting.daily_hours_limit)
            if wd_short in weekly_hours_map and not has_any_explicit_study_windows:
                # Respect per-weekday capacity if no explicit windows override it
                base_daily_hours = min(base_daily_hours, float(weekly_hours_map[wd_short]))
            if has_any_explicit_study_windows:
                explicit_total = sum(e - s for s, e in study_ivs)
                max_day_cap = min(int(base_daily_hours * 60), explicit_total)
            else:
                max_day_cap = int(base_daily_hours * 60)

            remaining_day_cap = max(0, max_day_cap - already_allocated)

            results[cur] = {
                "free_intervals": free_ivs,
                "max_minutes": remaining_day_cap,
                "daily_limit_minutes": max_day_cap,
                "already_allocated_minutes": already_allocated,
                "reason": "Available" if free_ivs and remaining_day_cap >= 15 else "No remaining capacity",
            }
            cur += timedelta(days=1)

        return results


availability_service = AvailabilityService()
