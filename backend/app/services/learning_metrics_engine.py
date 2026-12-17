"""
Deterministic Learning Analytics & Digital Learning Twin Metrics Engine (Phase 9).

Implements transparent, rule-based calculations cleanly separated from AI prose:
1. Topic Mastery Estimation (objective evidence weighted over subjective/self-report; study time alone never proves mastery)
2. Learning Evidence Confidence (Insufficient / Limited / Moderate / Strong evidence in the estimate)
3. Memory Retention Heuristic: R(t) = exp(-t / S) with explicit limitations
4. Study Consistency & Streak Tracking (timezone-aware, planned rest days respected)
5. Examination Preparation Readiness Indicator (factor breakdown, never mark prediction)
6. Academic Workload Feasibility Analysis

Algorithm Version: 9.0.0
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

ALGORITHM_VERSION = "9.0.0"

SPACED_INTERVALS_DAYS = [1, 3, 7, 14, 30]

DIFFICULTY_MULTIPLIER = {
    "easy": 0.95,
    "medium": 1.00,
    "hard": 1.05,
    "very_hard": 1.08,
}


def compute_evidence_confidence(
    *,
    distinct_questions: int,
    assessment_attempts: int,
    flashcard_reviews: int,
    revisions_completed: int,
    viva_turns: int,
    confidence_rating: Optional[float],
    last_activity_at: Optional[datetime],
    now: Optional[datetime] = None,
) -> Tuple[str, str]:
    """
    Computes confidence in available academic learning evidence (not personal intelligence).
    Returns (confidence_level, plain_english_reason).
    """
    now_dt = now or datetime.now(timezone.utc)

    source_variety = sum(
        [
            1 if assessment_attempts > 0 else 0,
            1 if flashcard_reviews > 0 else 0,
            1 if revisions_completed > 0 else 0,
            1 if viva_turns > 0 else 0,
            1 if confidence_rating is not None else 0,
        ]
    )

    recency_days: Optional[float] = None
    if last_activity_at is not None:
        ref = last_activity_at if last_activity_at.tzinfo else last_activity_at.replace(tzinfo=timezone.utc)
        recency_days = max(0.0, (now_dt - ref).total_seconds() / 86400.0)

    active_eval_items = distinct_questions + flashcard_reviews + revisions_completed + viva_turns
    if active_eval_items == 0:
        return (
            "Insufficient evidence",
            "No graded quiz questions, flashcard reviews, viva evaluations, or completed revisions recorded yet.",
        )

    if distinct_questions < 2 and flashcard_reviews < 3 and revisions_completed == 0 and viva_turns < 2:
        return (
            "Insufficient evidence",
            f"Only {active_eval_items} isolated item observed so far; complete more practice questions or reviews for reliable estimation.",
        )

    if (
        distinct_questions >= 5
        and source_variety >= 2
        and (recency_days is None or recency_days <= 21.0)
    ) or (distinct_questions >= 8 and flashcard_reviews >= 4):
        return (
            "Strong evidence",
            f"Backed by {distinct_questions} distinct assessment questions across {source_variety} evidence sources.",
        )

    if distinct_questions >= 3 or (source_variety >= 2 and active_eval_items >= 5):
        stale_note = " Evidence is older than 21 days." if recency_days and recency_days > 21.0 else ""
        return (
            "Moderate evidence",
            f"Derived from {distinct_questions} distinct questions, {flashcard_reviews} flashcard reviews, and {revisions_completed} revisions across {source_variety} sources.{stale_note}",
        )

    return (
        "Limited evidence",
        f"Based on limited evidence ({distinct_questions} questions, {flashcard_reviews} flashcard reviews across {source_variety} source(s)); additional practice will refine this estimate.",
    )


def compute_topic_mastery_and_gap(
    *,
    topic_difficulty: str,
    topic_is_completed: bool,
    completed_study_minutes: int,
    distinct_questions: int,
    assessment_attempts: int,
    objective_correct: int,
    objective_incorrect: int,
    objective_accuracy_percent: Optional[float],
    flashcard_reviews: int,
    flashcard_recall_rate_percent: Optional[float],
    revisions_completed: int,
    viva_turns: int,
    subjective_viva_score_percent: Optional[float],
    student_confidence_rating: Optional[float],
    last_activity_at: Optional[datetime],
    estimated_retention: Optional[float] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Deterministic Topic Mastery Estimation (Module 6 & Module 16).

    Key Academic Safeguards:
    - Study duration and Focus Timer completion NEVER prove mastery by themselves.
    - One single correct question cannot classify a topic as 'Strong Performance'.
    - Objective evidence (quizzes/mocks) receives dominant weight over AI-estimated viva & self-confidence.
    - Mastery percentage is suppressed (None) when confidence is 'Insufficient evidence'.
    """
    confidence_level, confidence_reason = compute_evidence_confidence(
        distinct_questions=distinct_questions,
        assessment_attempts=assessment_attempts,
        flashcard_reviews=flashcard_reviews,
        revisions_completed=revisions_completed,
        viva_turns=viva_turns,
        confidence_rating=student_confidence_rating,
        last_activity_at=last_activity_at,
        now=now,
    )

    has_evaluable_evidence = (
        distinct_questions >= 1
        or flashcard_reviews >= 1
        or revisions_completed >= 1
        or viva_turns >= 1
    )

    if not has_evaluable_evidence:
        if completed_study_minutes > 0 or topic_is_completed:
            return {
                "estimated_mastery_percent": None,
                "learning_state_category": "Learning",
                "evidence_confidence_level": "Insufficient evidence",
                "evidence_confidence_reason": (
                    "Study activity or completion was logged, but study time alone does not verify conceptual mastery. Complete a quiz or flashcard review to assess understanding."
                ),
                "strength_gap_label": "Insufficient evidence",
                "strength_gap_explanation": "No quiz, flashcard, or viva evaluation recorded yet to diagnose strengths or gaps.",
            }
        return {
            "estimated_mastery_percent": None,
            "learning_state_category": "Not Started",
            "evidence_confidence_level": "Insufficient evidence",
            "evidence_confidence_reason": confidence_reason,
            "strength_gap_label": "Insufficient evidence",
            "strength_gap_explanation": "Topic not attempted yet; weaknesses are never assumed from lack of attempts.",
        }

    # If evidence is strictly insufficient (e.g., 1 single question attempted), avoid false mastery
    if confidence_level == "Insufficient evidence":
        return {
            "estimated_mastery_percent": None,
            "learning_state_category": "Insufficient Evidence",
            "evidence_confidence_level": confidence_level,
            "evidence_confidence_reason": confidence_reason,
            "strength_gap_label": "Insufficient evidence",
            "strength_gap_explanation": (
                f"Only {distinct_questions} question(s) and {flashcard_reviews} flashcard review(s) recorded. "
                "More repeated evaluations are required before estimating mastery."
            ),
        }

    # Weighted deterministic calculation over available sources (study minutes excluded!)
    weighted_terms: List[Tuple[float, float]] = []

    if objective_accuracy_percent is not None and distinct_questions > 0:
        diff_mult = DIFFICULTY_MULTIPLIER.get(topic_difficulty, 1.0)
        repeat_bonus = 3.0 if (distinct_questions >= 3 and objective_accuracy_percent >= 75.0) else 0.0
        obj_adjusted = min(100.0, max(0.0, objective_accuracy_percent * diff_mult + repeat_bonus))
        weighted_terms.append((obj_adjusted, 0.55))

    if flashcard_recall_rate_percent is not None and flashcard_reviews > 0:
        weighted_terms.append((min(100.0, max(0.0, flashcard_recall_rate_percent)), 0.20))

    if subjective_viva_score_percent is not None and viva_turns > 0:
        # AI subjective scores receive strictly bounded supporting weight
        weighted_terms.append((min(100.0, max(0.0, subjective_viva_score_percent)), 0.13))

    if revisions_completed > 0:
        rev_score = min(100.0, revisions_completed * 35.0)
        weighted_terms.append((rev_score, 0.07))

    if student_confidence_rating is not None:
        conf_score = min(100.0, max(0.0, (student_confidence_rating / 5.0) * 100.0))
        weighted_terms.append((conf_score, 0.05))

    total_w = sum(w for _, w in weighted_terms)
    raw_estimate = sum(val * w for val, w in weighted_terms) / total_w if total_w > 0 else 0.0

    # Round cautiously to nearest integer when limited evidence; 1 decimal when moderate/strong
    if confidence_level == "Limited evidence":
        est_mastery = float(round(raw_estimate / 5.0) * 5)
    else:
        est_mastery = round(raw_estimate, 1)

    est_mastery = max(0.0, min(100.0, est_mastery))

    # Category classification & genuine strength/gap phrasing
    total_obj_answered = objective_correct + objective_incorrect
    if est_mastery < 55.0 or (
        objective_accuracy_percent is not None
        and objective_accuracy_percent < 50.0
        and distinct_questions >= 2
    ):
        category = "Needs Practice"
        gap_label = "Needs additional practice"
        if total_obj_answered > 0 and objective_incorrect > 0:
            gap_reason = (
                f"Additional practice recommended because {objective_incorrect} of the last "
                f"{total_obj_answered} graded question(s) on this topic were answered incorrectly."
            )
        elif flashcard_recall_rate_percent is not None and flashcard_recall_rate_percent < 60.0:
            gap_reason = (
                f"Flashcard recall is {round(flashcard_recall_rate_percent, 1)}% across {flashcard_reviews} reviews."
            )
        else:
            gap_reason = f"Estimated mastery indicator is {est_mastery}% based on observed practice."
    elif est_mastery >= 75.0 and confidence_level in ("Moderate evidence", "Strong evidence"):
        category = "Strong Performance"
        if estimated_retention is not None and estimated_retention < 0.70:
            gap_label = "Revision recommended"
            gap_reason = (
                f"Previously demonstrated {round(objective_accuracy_percent or est_mastery, 1)}% accuracy, "
                "but estimated retention is declining over time — spaced review recommended."
            )
        else:
            gap_label = "Performing well"
            gap_reason = (
                f"Consistent performance observed ({objective_correct}/{max(1, total_obj_answered)} objective items correct"
                + (f", {flashcard_reviews} flashcard reviews)." if flashcard_reviews else ").")
            )
    else:
        category = "Developing Understanding"
        if estimated_retention is not None and estimated_retention < 0.70:
            gap_label = "Revision recommended"
            gap_reason = "Developing understanding with declining retention window; spaced review advised."
        elif est_mastery < 68.0:
            gap_label = "Needs additional practice"
            gap_reason = (
                f"Developing understanding ({est_mastery}% est.); target higher-accuracy practice sets to consolidate."
            )
        else:
            gap_label = "Performing well"
            gap_reason = (
                f"Solid emerging performance ({est_mastery}% est.); additional distinct questions will strengthen evidence confidence."
            )

    return {
        "estimated_mastery_percent": est_mastery,
        "learning_state_category": category,
        "evidence_confidence_level": confidence_level,
        "evidence_confidence_reason": confidence_reason,
        "strength_gap_label": gap_label,
        "strength_gap_explanation": gap_reason,
    }


def compute_retention_estimate(
    *,
    last_reviewed_at: Optional[datetime],
    flashcard_reviews: int,
    flashcard_recall_rate_percent: Optional[float],
    revisions_completed: int,
    objective_accuracy_percent: Optional[float],
    assessment_attempts: int,
    nearest_exam_date: Optional[date] = None,
    today_local: Optional[date] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Transparent initial educational forgetting-curve heuristic (Module 8):
        R(t) = exp(-t / S)
    Where t = elapsed days since last review/practice, S = memory stability heuristic (days).

    Not a calibrated biological measurement. Suppressed when insufficient recall evidence exists.
    """
    now_dt = now or datetime.now(timezone.utc)
    today = today_local or now_dt.date()

    has_recall_evidence = (
        (flashcard_reviews > 0 or revisions_completed > 0 or assessment_attempts > 0)
        and last_reviewed_at is not None
    )
    if not has_recall_evidence:
        return {
            "insufficient_evidence": True,
            "estimated_retention": None,
            "memory_stability_days": None,
            "recommended_next_revision": None,
            "elapsed_days": None,
            "message": "Complete revision sessions and flashcard reviews to build your retention insights.",
        }

    ref_dt = last_reviewed_at if last_reviewed_at.tzinfo else last_reviewed_at.replace(tzinfo=timezone.utc)
    elapsed_days = max(0.0, (now_dt - ref_dt).total_seconds() / 86400.0)

    # Stability parameter S heuristic (in days)
    stability = 2.5
    stability += min(4, revisions_completed) * 2.2
    if flashcard_recall_rate_percent is not None and flashcard_reviews > 0:
        stability *= max(0.65, 0.70 + (flashcard_recall_rate_percent / 100.0) * 0.85)
    if objective_accuracy_percent is not None and assessment_attempts > 0:
        stability *= max(0.70, 0.75 + (objective_accuracy_percent / 100.0) * 0.65)
    stability = round(max(1.2, min(45.0, stability)), 2)

    retention = round(max(0.05, min(1.0, math.exp(-elapsed_days / stability))), 3)

    # Suggest review interval targeting R(t) >= 0.70 (t <= -S * ln(0.70))
    target_days = max(1, int(round(-stability * math.log(0.70))))
    if objective_accuracy_percent is not None and objective_accuracy_percent < 55.0:
        chosen_interval = 1
    else:
        chosen_interval = SPACED_INTERVALS_DAYS[-1]
        for iv in SPACED_INTERVALS_DAYS:
            if iv >= target_days:
                chosen_interval = iv
                break

    review_base_date = ref_dt.date()
    suggested_date = review_base_date + timedelta(days=chosen_interval)
    if suggested_date < today:
        suggested_date = today

    if nearest_exam_date and nearest_exam_date > today and suggested_date >= nearest_exam_date:
        suggested_date = max(today, nearest_exam_date - timedelta(days=1))

    return {
        "insufficient_evidence": False,
        "estimated_retention": retention,
        "memory_stability_days": stability,
        "recommended_next_revision": suggested_date,
        "elapsed_days": round(elapsed_days, 2),
        "recommended_interval_days": chosen_interval,
        "message": (
            f"Estimated retention {round(retention * 100)}% after {elapsed_days:.1f}d using "
            f"initial heuristic R(t) = exp(-t / {stability}d)."
        ),
    }


def compute_study_consistency(
    *,
    active_dates_local: Set[date],
    daily_minutes_by_date: Dict[date, int],
    today_local: date,
    rest_days: List[str],
    daily_target_hours: float,
) -> Dict[str, Any]:
    """
    Timezone-aware study consistency & streak calculation (Module 13).
    Planned rest days bridge streaks without punishing students.
    """
    rest_set = {d.strip().lower() for d in (rest_days or []) if d}

    def is_rest_day(d: date) -> bool:
        return d.strftime("%A").lower() in rest_set

    # Current streak walks backward from today (or yesterday if today still in progress)
    current_streak = 0
    cursor = today_local
    if cursor not in active_dates_local and is_rest_day(cursor):
        cursor -= timedelta(days=1)
    elif cursor not in active_dates_local and (cursor - timedelta(days=1)) in active_dates_local:
        # Allow ongoing streak from yesterday before end-of-day cutoff
        cursor -= timedelta(days=1)

    for _ in range(365):
        if cursor in active_dates_local:
            current_streak += 1
            cursor -= timedelta(days=1)
        elif is_rest_day(cursor) and current_streak > 0:
            cursor -= timedelta(days=1)
        else:
            break

    # Longest streak scans across span from earliest active date to today_local
    longest_streak = 0
    if active_dates_local:
        min_d = min(active_dates_local)
        run = 0
        scan = min_d
        while scan <= today_local:
            if scan in active_dates_local:
                run += 1
                longest_streak = max(longest_streak, run)
            elif is_rest_day(scan):
                pass  # rest day does not break longest streak
            else:
                run = 0
            scan += timedelta(days=1)

    # 30-day window stats
    window_start_30 = today_local - timedelta(days=29)
    active_30d = sum(1 for d in active_dates_local if window_start_30 <= d <= today_local)

    window_start_7 = today_local - timedelta(days=6)
    target_mins = max(30, int(round((daily_target_hours or 2.0) * 60)))
    non_rest_7d = [
        window_start_7 + timedelta(days=i)
        for i in range(7)
        if not is_rest_day(window_start_7 + timedelta(days=i))
    ]
    days_meeting_target = sum(
        1 for d in non_rest_7d if daily_minutes_by_date.get(d, 0) >= target_mins
    )
    today_minutes = daily_minutes_by_date.get(today_local, 0)
    daily_target_pct = round(min(100.0, (today_minutes / target_mins) * 100.0), 1) if target_mins > 0 else None
    weekly_target_pct = (
        round((days_meeting_target / len(non_rest_7d)) * 100.0, 1) if non_rest_7d else None
    )

    return {
        "current_streak_days": current_streak,
        "longest_streak_days": max(longest_streak, current_streak),
        "active_study_days_30d": active_30d,
        "daily_target_completion_rate": daily_target_pct,
        "weekly_target_completion_rate": weekly_target_pct,
        "qualifying_rule": "A study day counts >=10 recorded study/focus minutes or a completed quiz, viva, revision, or flashcard review in your configured timezone.",
    }


def compute_exam_readiness(
    *,
    total_topics: int,
    completed_topics: int,
    completed_attempts: int,
    objective_avg_percent: Optional[float],
    viva_avg_percent: Optional[float],
    total_revisions: int,
    completed_revisions: int,
    due_or_overdue_revisions: int,
    pending_workload_hours: float,
    available_hours_before_exam: Optional[float],
    nearest_exam_days: Optional[int],
) -> Dict[str, Any]:
    """
    Evidence-based Examination Preparation Readiness Assessment (Module 10).
    Explicitly NOT a predicted exam mark, probability of passing, or guarantee.
    """
    if total_topics == 0 and completed_attempts == 0 and total_revisions == 0:
        return {
            "insufficient_data": True,
            "readiness_indicator": None,
            "readiness_status": "insufficient_evidence",
            "label": "Not enough data",
            "factors": {},
            "disclaimer": (
                "Preparation indicator only — never predicts official examination marks or pass probability. "
                "Add subjects/syllabus topics and complete quizzes to view preparation readiness."
            ),
        }

    factors: Dict[str, Dict[str, Any]] = {}
    weighted_sum = 0.0
    weight_total = 0.0

    # 1. Syllabus Coverage (25%)
    if total_topics > 0:
        cov_pct = round((completed_topics / total_topics) * 100.0, 1)
        factors["syllabus_coverage"] = {
            "label": "Syllabus Coverage",
            "score_percent": cov_pct,
            "weight": 0.25,
            "detail": f"{completed_topics} of {total_topics} confirmed syllabus topics completed.",
        }
        weighted_sum += cov_pct * 0.25
        weight_total += 0.25

    # 2. Assessment Performance (30%)
    if objective_avg_percent is not None or viva_avg_percent is not None:
        if objective_avg_percent is not None and viva_avg_percent is not None:
            perf = round(objective_avg_percent * 0.80 + viva_avg_percent * 0.20, 1)
            perf_detail = f"Objective avg: {round(objective_avg_percent, 1)}% | Oral viva (AI-est.): {round(viva_avg_percent, 1)}%."
        elif objective_avg_percent is not None:
            perf = round(objective_avg_percent, 1)
            perf_detail = f"Objective assessment average: {perf}% across {completed_attempts} attempt(s)."
        else:
            perf = round(viva_avg_percent or 0.0, 1)
            perf_detail = f"Oral viva practice average (AI-estimated): {perf}%."

        factors["assessment_performance"] = {
            "label": "Assessment Performance",
            "score_percent": perf,
            "weight": 0.30,
            "detail": perf_detail,
        }
        weighted_sum += perf * 0.30
        weight_total += 0.30

    # 3. Revision Preparation (20%)
    if total_revisions > 0:
        rev_pct = round((completed_revisions / total_revisions) * 100.0, 1)
        factors["revision_preparation"] = {
            "label": "Revision Preparation",
            "score_percent": rev_pct,
            "weight": 0.20,
            "detail": f"{completed_revisions} of {total_revisions} scheduled revisions completed ({due_or_overdue_revisions} currently due).",
        }
        weighted_sum += rev_pct * 0.20
        weight_total += 0.20

    # 4. Available Preparation Time & 5. Workload Feasibility (15% + 10%)
    if available_hours_before_exam is not None:
        ratio = (
            min(1.0, available_hours_before_exam / max(1.0, pending_workload_hours))
            if pending_workload_hours > 0
            else 1.0
        )
        time_pct = round(ratio * 100.0, 1)
        factors["available_preparation_time"] = {
            "label": "Available Preparation Time",
            "score_percent": time_pct,
            "weight": 0.15,
            "detail": (
                f"{round(available_hours_before_exam, 1)}h available across {nearest_exam_days}d remaining "
                f"vs {round(pending_workload_hours, 1)}h pending syllabus & revision."
                if nearest_exam_days is not None
                else f"{round(available_hours_before_exam, 1)}h weekly capacity vs {round(pending_workload_hours, 1)}h pending workload."
            ),
        }
        feasibility_pct = 100.0 if pending_workload_hours <= available_hours_before_exam else time_pct
        factors["workload_feasibility"] = {
            "label": "Workload Feasibility",
            "score_percent": round(feasibility_pct, 1),
            "weight": 0.10,
            "detail": (
                "Pending syllabus & revision workload fits within remaining capacity."
                if pending_workload_hours <= available_hours_before_exam
                else "Pending workload exceeds remaining available study hours."
            ),
        }
        weighted_sum += time_pct * 0.15 + feasibility_pct * 0.10
        weight_total += 0.25

    if weight_total <= 0:
        return {
            "insufficient_data": True,
            "readiness_indicator": None,
            "readiness_status": "insufficient_evidence",
            "label": "Not enough data",
            "factors": factors,
            "disclaimer": "Preparation indicator only — insufficient academic evidence to estimate preparation readiness.",
        }

    # Require assessment OR completed revision evidence before publishing numeric indicator; otherwise insufficient
    if completed_attempts == 0 and completed_topics == 0 and completed_revisions == 0:
        return {
            "insufficient_data": True,
            "readiness_indicator": None,
            "readiness_status": "insufficient_evidence",
            "label": "Not enough data",
            "factors": factors,
            "disclaimer": (
                "Preparation indicator only (not an exam grade prediction). Complete topics, study sessions, or quizzes to generate a preparation estimate."
            ),
        }

    score = round(min(100.0, max(0.0, weighted_sum / weight_total)), 1)
    if score >= 75.0:
        status = "on_track"
        label = "On Track (Preparation Indicator)"
    elif score >= 50.0:
        status = "building_foundation"
        label = "Developing Preparation"
    else:
        status = "needs_attention"
        label = "Needs Focused Preparation"

    return {
        "insufficient_data": False,
        "readiness_indicator": score,
        "readiness_status": status,
        "label": label,
        "factors": factors,
        "disclaimer": (
            "Preparation indicator computed from syllabus coverage, observed assessment scores, completed revisions, "
            "and available study time. Does NOT predict official examination marks or guarantee success."
        ),
    }


def compute_workload_analysis(
    *,
    pending_syllabus_hours: float,
    pending_revision_hours: float,
    scheduled_study_hours_7d: float,
    available_hours_7d: float,
    recorded_study_hours_7d: float,
    unscheduled_minutes: int,
    upcoming_exams_7d_or_14d: int,
) -> Dict[str, Any]:
    """
    Academic Workload Analysis (Module 14).
    Clearly separates estimated required workload from recorded actual study duration.
    Avoids clinical/psychological claims.
    """
    estimated_required_7d = round(
        min(pending_syllabus_hours, max(pending_syllabus_hours * 0.35, scheduled_study_hours_7d))
        + pending_revision_hours,
        1,
    )
    planned_plus_revision = round(scheduled_study_hours_7d + pending_revision_hours, 1)
    demand_hours = max(estimated_required_7d, planned_plus_revision)
    avail = max(0.5, round(available_hours_7d, 1))
    utilization_pct = round((demand_hours / avail) * 100.0, 1) if avail > 0 else 0.0

    is_overloaded = demand_hours > available_hours_7d or unscheduled_minutes > 60
    if is_overloaded:
        status = "exceeds_capacity"
        advisory = (
            "Your planned workload exceeds your available study time this week. "
            "Consider prioritizing upcoming exam subjects or expanding available study windows."
        )
    elif utilization_pct >= 75.0:
        status = "balanced"
        advisory = "Your weekly study workload aligns well with your available study capacity."
    else:
        status = "feasible_with_capacity"
        advisory = (
            f"You have ~{round(max(0.0, available_hours_7d - demand_hours), 1)}h of available study capacity "
            "this week for optional revision or practice quizzes."
        )

    return {
        "pending_syllabus_hours": round(pending_syllabus_hours, 1),
        "pending_revision_hours": round(pending_revision_hours, 1),
        "scheduled_study_hours_7d": round(scheduled_study_hours_7d, 1),
        "recorded_study_hours_7d": round(recorded_study_hours_7d, 1),
        "available_hours_7d": round(available_hours_7d, 1),
        "unscheduled_workload_minutes": int(unscheduled_minutes),
        "upcoming_exams_count": int(upcoming_exams_7d_or_14d),
        "capacity_utilization_percent": min(200.0, utilization_pct),
        "workload_status": status,
        "advisory_message": advisory,
    }
