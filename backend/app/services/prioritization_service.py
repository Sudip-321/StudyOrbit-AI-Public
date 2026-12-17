"""
Intelligent Subject & Topic Prioritization Engine for StudyOrbit AI Phase 6.

Implements a transparent, configurable weighted scoring algorithm with dynamic
missing-factor normalization so missing assessment history or unconfigured exam
weightage never penalizes a student or invents synthetic values.

Source Provenance Tags:
- student_provided: Exam dates, subject priority, student confidence ratings
- syllabus_extracted: Verbatim topic weightages, syllabus hierarchy, prerequisites
- ai_estimated: Estimated minutes or inferred difficulty when extracted by AI
- performance_record: Completed topic flags and revision/session history
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_PRIORITY_WEIGHTS: Dict[str, float] = {
    "exam_urgency": 0.30,
    "weightage": 0.20,
    "difficulty": 0.15,
    "prerequisite_impact": 0.15,
    "subject_priority": 0.10,
    "revision_confidence_need": 0.10,
    "past_paper_frequency": 0.12,
}

DIFFICULTY_SCORE_MAP = {
    "easy": 0.30,
    "medium": 0.55,
    "hard": 0.80,
    "very_hard": 1.00,
}

PRIORITY_LABEL_MAP = {
    "low": 0.25,
    "medium": 0.55,
    "high": 0.85,
    "critical": 1.00,
}


class PrioritizationService:
    """
    Calculates normalized [0.0 .. 100.0] priority scores and human-readable explanations
    for academic topics using documented weights and provenance tracking.
    """

    def __init__(self, weights: Optional[Dict[str, float]] = None) -> None:
        self.weights = dict(weights or DEFAULT_PRIORITY_WEIGHTS)

    def score_topic(
        self,
        topic: Dict[str, Any],
        subject: Dict[str, Any],
        today: date,
        exams_by_subject: Dict[int, List[Dict[str, Any]]],
        dependent_counts: Dict[int, int],
        revision_map: Optional[Dict[int, Dict[str, Any]]] = None,
        past_paper_frequency_map: Optional[Dict[int, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Computes normalized score over ONLY the factors that have real evidence.
        Missing factors are excluded from the denominator rather than treated as 0/poor.
        """
        factors: Dict[str, Tuple[float, str, str]] = {}
        # Tuple: (normalized_0_to_1, source_tag, explanation_snippet)

        subj_id = subject.get("id")
        topic_id = topic.get("id")

        # 1. Examination Urgency (student_provided)
        subject_exams = [
            e for e in exams_by_subject.get(subj_id, [])
            if not e.get("is_completed", False) and e.get("exam_date") is not None
        ]
        # Fallback to subject.exam_date if explicit examination records weren't created
        earliest_exam_date: Optional[date] = None
        exam_weightage_explicit: Optional[float] = None
        exam_priority_boost: Optional[str] = None

        if subject_exams:
            for ex in subject_exams:
                ed = ex["exam_date"]
                if isinstance(ed, str):
                    try:
                        ed = datetime.strptime(ed, "%Y-%m-%d").date()
                    except Exception:
                        ed = None
                if ed and (earliest_exam_date is None or ed < earliest_exam_date):
                    earliest_exam_date = ed
                    exam_weightage_explicit = ex.get("weightage_percent")
                    exam_priority_boost = ex.get("priority")
        elif subject.get("exam_date"):
            try:
                earliest_exam_date = datetime.strptime(str(subject["exam_date"])[:10], "%Y-%m-%d").date()
            except Exception:
                earliest_exam_date = None

        if earliest_exam_date is not None:
            days_left = (earliest_exam_date - today).days
            if days_left <= 0:
                urgency = 1.0
                urg_desc = f"Exam imminent/today ({earliest_exam_date.isoformat()})"
            elif days_left <= 3:
                urgency = 0.95
                urg_desc = f"Exam in {days_left} days"
            elif days_left <= 7:
                urgency = 0.82
                urg_desc = f"Exam in {days_left} days"
            elif days_left <= 14:
                urgency = 0.65
                urg_desc = f"Exam in {days_left} days"
            elif days_left <= 30:
                urgency = 0.45
                urg_desc = f"Exam in {days_left} days"
            else:
                urgency = max(0.15, 1.0 - min(days_left, 120) / 120.0)
                urg_desc = f"Exam in {days_left} days"
            factors["exam_urgency"] = (urgency, "student_provided", urg_desc)

        # 2. Explicit Examination or Topic Weightage (syllabus_extracted or student_provided)
        topic_marks = float(topic.get("marks_weightage") or 0.0)
        if topic_marks > 0.0:
            norm_w = min(1.0, topic_marks / 25.0)
            src = "ai_estimated" if topic.get("is_ai_estimate", False) else "syllabus_extracted"
            factors["weightage"] = (norm_w, src, f"Topic weightage {topic_marks:.1f} marks/%")
        elif exam_weightage_explicit is not None and exam_weightage_explicit > 0.0:
            norm_w = min(1.0, float(exam_weightage_explicit) / 100.0)
            factors["weightage"] = (norm_w, "student_provided", f"Exam weightage {exam_weightage_explicit:.0f}%")

        # 3. Topic Difficulty (syllabus_extracted / ai_estimated)
        diff = str(topic.get("difficulty") or "").lower()
        if diff in DIFFICULTY_SCORE_MAP:
            src = "ai_estimated" if topic.get("is_ai_estimate", True) else "syllabus_extracted"
            factors["difficulty"] = (DIFFICULTY_SCORE_MAP[diff], src, f"Difficulty: {diff.replace('_', ' ')}")

        # 4. Prerequisite Impact (syllabus_extracted / graph structure)
        dependents = dependent_counts.get(topic_id, 0) if topic_id else 0
        if dependents > 0:
            prereq_val = min(1.0, 0.4 + 0.2 * dependents)
            factors["prerequisite_impact"] = (
                prereq_val,
                "syllabus_extracted",
                f"Unlocks {dependents} dependent topic(s)",
            )

        # 5. Student-Selected Subject/Exam Priority (student_provided)
        subj_prio = exam_priority_boost or subject.get("priority")
        if subj_prio and str(subj_prio).lower() in PRIORITY_LABEL_MAP:
            p_key = str(subj_prio).lower()
            factors["subject_priority"] = (
                PRIORITY_LABEL_MAP[p_key],
                "student_provided",
                f"Student priority: {p_key}",
            )

        # 6. Revision / Confidence Need (performance_record) - ONLY if recorded
        rev_info = (revision_map or {}).get(topic_id) if topic_id else None
        if rev_info:
            conf = rev_info.get("confidence_rating")
            is_due = rev_info.get("is_due", False)
            if conf is not None:
                need = max(0.2, (6 - int(conf)) / 5.0)
                if is_due:
                    need = min(1.0, need + 0.15)
                factors["revision_confidence_need"] = (
                    need,
                    "performance_record",
                    f"Confidence {conf}/5" + (" (revision due)" if is_due else ""),
                )
            elif is_due:
                factors["revision_confidence_need"] = (
                    0.85,
                    "performance_record",
                    "Spaced repetition due",
                )

        # 7. Observed Past Paper Recurrence (past_paper_observed) - ONLY if uploaded papers cover this topic
        pp_info = (past_paper_frequency_map or {}).get(topic_id) if topic_id else None
        if pp_info and int(pp_info.get("paper_count") or 0) > 0:
            p_cnt = int(pp_info["paper_count"])
            tot_papers = max(p_cnt, int(pp_info.get("total_papers") or p_cnt))
            freq_val = min(1.0, max(0.35, p_cnt / tot_papers))
            factors["past_paper_frequency"] = (
                freq_val,
                "past_paper_observed",
                f"Appeared in {p_cnt}/{tot_papers} analyzed past paper(s)",
            )

        # Dynamic weight renormalization across present factors ONLY
        if not factors:
            final_score = 50.0
            reasons = ["Baseline curriculum sequence (no explicit exam urgency or difficulty set)"]
        else:
            active_weight_sum = sum(self.weights[k] for k in factors if k in self.weights)
            if active_weight_sum <= 0:
                active_weight_sum = 1.0
            weighted_val = sum(
                (self.weights.get(k, 0.1) / active_weight_sum) * val_tuple[0]
                for k, val_tuple in factors.items()
            )
            final_score = round(weighted_val * 100.0, 1)
            # Top 3 contributing explanations sorted by weighted contribution
            sorted_factors = sorted(
                factors.items(),
                key=lambda item: self.weights.get(item[0], 0.1) * item[1][0],
                reverse=True,
            )
            reasons = [item[1][2] for item in sorted_factors[:3]]

        if final_score >= 80:
            label = "critical"
        elif final_score >= 65:
            label = "high"
        elif final_score >= 40:
            label = "medium"
        else:
            label = "low"

        source_breakdown = {
            k: {
                "normalized_value": round(v[0], 3),
                "weight_configured": self.weights.get(k, 0.0),
                "source_type": v[1],
                "detail": v[2],
            }
            for k, v in factors.items()
        }

        return {
            "priority_score": final_score,
            "priority_label": label,
            "explanation": " • ".join(reasons),
            "source_breakdown": source_breakdown,
            "earliest_exam_date": earliest_exam_date.isoformat() if earliest_exam_date else None,
        }


prioritization_service = PrioritizationService()
