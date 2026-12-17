# StudyOrbit AI — Phase 9 Learning Analytics & Modeling Algorithms

**Module**: `backend/app/services/learning_metrics_engine.py`  
**Algorithm Version**: `9.0.0`  

All Phase 9 calculations are **deterministic, transparent Python rules** executed over PostgreSQL observations. AI models do not invent scores, masteries, streaks, or exam mark predictions.

---

## 1. Evidence Confidence Model (`compute_evidence_confidence`)

Before assigning a mastery percentage, StudyOrbit AI evaluates **how reliable the available academic evidence is** using five distinct signal types:
- Assessment attempts (`assessment_attempts > 0`)
- Flashcard reviews (`flashcard_reviews > 0`)
- Completed revisions (`revisions_completed > 0`)
- AI Viva turns (`viva_turns > 0`)
- Self-reported confidence (`confidence_rating is not None`)

Let `source_variety` be the count of active signal types ($0 \dots 5$), `active_eval_items = distinct_questions + flashcard_reviews + revisions_completed + viva_turns`, and `recency_days` be days elapsed since `last_activity_at`:

| Confidence Level | Deterministic Condition |
| --- | --- |
| **Insufficient evidence** | `active_eval_items == 0`, OR (`distinct_questions < 2` AND `flashcard_reviews < 3` AND `revisions_completed == 0` AND `viva_turns < 2`) |
| **Strong evidence** | (`distinct_questions >= 5` AND `source_variety >= 2` AND (`recency_days is None` OR `recency_days <= 21.0`)) OR (`distinct_questions >= 8` AND `flashcard_reviews >= 4`) |
| **Moderate evidence** | `distinct_questions >= 3` OR (`source_variety >= 2` AND `active_eval_items >= 5`) |
| **Limited evidence** | All other cases with minimal non-insufficient activity |

Every level outputs a plain-English `evidence_confidence_reason` explaining the exact counts and recency window.

---

## 2. Topic Mastery Estimation (`compute_topic_mastery_and_gap`)

### Academic Safeguards
1. **Study Duration Never Proves Mastery**: If `has_evaluable_evidence` is `False` (zero quizzes, flashcards, revisions, or viva turns), even with logged `completed_study_minutes > 0` or `topic_is_completed = True`, the engine returns `estimated_mastery_percent = None` and `learning_state_category = "Learning"` (never `Strong Performance`). Unattempted topics return `"Not Started"`.
2. **Single-Question Guard**: When `confidence_level == "Insufficient evidence"` (e.g., only 1 question attempted), `estimated_mastery_percent` is suppressed (`None`) and `learning_state_category = "Insufficient Evidence"`.
3. **Low Objective Score Override**: If `objective_accuracy_percent < 50.0` across `distinct_questions >= 2`, the topic is forced into `"Needs Practice"` regardless of confidence self-ratings.

### Deterministic Weighted Formula (Renormalized Across Available Sources)

| Signal Source | Normalization | Weight |
| --- | --- | --- |
| **Objective Quiz / Mock Accuracy** | `min(100, max(0, objective_accuracy * DIFFICULTY_MULTIPLIER + repeat_bonus))` | `0.55` |
| **Flashcard SM-2 Recall Rate** | `min(100, max(0, flashcard_recall_rate_percent))` | `0.20` |
| **AI-Estimated Viva Score** | `min(100, max(0, subjective_viva_score_percent))` (strictly bounded) | `0.13` |
| **Completed Spaced Revisions** | `min(100, revisions_completed * 35.0)` | `0.07` |
| **Student Confidence (1–5)** | `min(100, max(0, (student_confidence_rating / 5.0) * 100.0))` | `0.05` |

- `DIFFICULTY_MULTIPLIER`: `easy = 0.95`, `medium = 1.00`, `hard = 1.05`, `very_hard = 1.08`.
- `repeat_bonus`: `+3.0` when `distinct_questions >= 3` and `objective_accuracy_percent >= 75.0`, otherwise `0.0`.
- Total estimate:

$$\text{Estimated Mastery} = \frac{\sum_{i \in \text{available}} s_i \cdot w_i}{\sum_{i \in \text{available}} w_i}$$

- Rounding: Nearest `5%` increment when confidence is `Limited evidence`; `0.1%` precision when `Moderate` or `Strong` evidence.
- Categories: `Needs Practice` (`< 55%` or objective `< 50%`), `Strong Performance` (`>= 75%` with Moderate/Strong evidence), else `Developing Understanding`.

---

## 3. Memory Retention Heuristic (`compute_retention_estimate`)

When recall evidence exists (`flashcard_reviews > 0` or `revisions_completed > 0` or `assessment_attempts > 0` with `last_reviewed_at` present), retention follows the exponential forgetting-curve heuristic:

$$R(t) = \exp\left(-\frac{t}{S}\right)$$

Where $t \ge 0$ is elapsed days since `last_reviewed_at`, and stability $S$ (in days, clamped to $[1.2, 45.0]$) is computed deterministically:

1. Base stability: $S_0 = 2.5 + \min(4, \text{revisions\_completed}) \times 2.2$
2. Flashcard recall scaling (if `flashcard_reviews > 0`):
   $$S_1 = S_0 \times \max\left(0.65,\; 0.70 + \frac{\text{flashcard\_recall\_rate}}{100} \times 0.85\right)$$
3. Objective accuracy scaling (if `assessment_attempts > 0`):
   $$S = \text{clamp}\left(S_1 \times \max\left(0.70,\; 0.75 + \frac{\text{objective\_accuracy}}{100} \times 0.65\right),\; 1.2,\; 45.0\right)$$
4. Retention estimate: $R(t) = \text{round}(\text{clamp}(e^{-t/S}, 0.05, 1.0), 3)$.

**Next Suggested Review Date**: Targets $R(t) \ge 0.70$ via $t^* = \max(1, \text{round}(-S \ln(0.70)))$, matched to the nearest ceiling interval in `SPACED_INTERVALS_DAYS = [1, 3, 7, 14, 30]` (forced to `1` day if `objective_accuracy_percent < 55.0`), and pulled forward to no later than `nearest_exam_date - 1 day` when an exam approaches. If recall evidence is missing, $R(t)$ is suppressed (`None`).

---

## 4. Study Consistency & Streak Tracking (`compute_study_consistency`)

- Events and timestamps are converted into the **student's configured local timezone**.
- **Qualifying Study Day**: $\ge 10$ recorded study/focus minutes **OR** a completed quiz, mock exam, AI viva, spaced revision, or flashcard review on that local calendar date.
- **Rest Day Protection**: Configured planned `rest_days` from Study Availability settings **bridge** both `current_streak_days` and `longest_streak_days` without resetting or penalizing a student's streak.
- Computes `active_study_days_30d`, `daily_target_completion_rate` (today's minutes vs configured `daily_target_hours`, minimum `30` min target), and `weekly_target_completion_rate` across non-rest days in the last 7 days.

---

## 5. Examination Preparation Readiness Indicator (`compute_exam_readiness`)

> **Important Scope Statement**: This metric is an operational **preparation indicator only** — it never predicts official examination marks, pass probability, or grade outcomes. When no topics, attempts, and revisions exist (or when `completed_attempts == 0` and `completed_topics == 0` and `completed_revisions == 0`), it returns `"Not enough data"` (`None`).

Normalized weighted sum across available factors:

| Factor | Weight | Formula |
| --- | --- | --- |
| **Syllabus Coverage** | `0.25` | `(completed_topics / total_topics) * 100` |
| **Assessment Performance** | `0.30` | `0.80 * objective_avg + 0.20 * viva_avg` (or whichever exists) |
| **Revision Preparation** | `0.20` | `(completed_revisions / total_revisions) * 100` |
| **Available Preparation Time** | `0.15` | `min(1.0, available_hours_before_exam / max(1.0, pending_workload_hours)) * 100` |
| **Workload Feasibility** | `0.10` | `100.0` if `pending_workload_hours <= available_hours_before_exam`, else `Available Time %` |

Status tiers: `on_track` (`>= 75.0%`), `building_foundation` (`>= 50.0%`), `needs_attention` (`< 50.0%`).

---

## 6. Academic Workload Feasibility (`compute_workload_analysis`)

- `estimated_required_7d = min(pending_syllabus_hours, max(pending_syllabus_hours * 0.35, scheduled_study_hours_7d)) + pending_revision_hours`
- `demand_hours = max(estimated_required_7d, scheduled_study_hours_7d + pending_revision_hours)`
- `capacity_utilization_percent = min(200.0, (demand_hours / max(0.5, available_hours_7d)) * 100)`
- Classifies week as `exceeds_capacity` (`demand_hours > available_hours_7d` or `unscheduled_minutes > 60`), `balanced` (`utilization >= 75%`), or `feasible_with_capacity`. Always separates `scheduled_study_hours_7d` from `recorded_study_hours_7d`.

---

## 7. Worked Numerical Example

Suppose for topic **CPU Scheduling (`hard`)**:
- `distinct_questions = 6`, `assessment_attempts = 2`, `objective_accuracy = 80.0%`
- `flashcard_reviews = 5`, `flashcard_recall_rate = 80.0%`
- `revisions_completed = 1`, `viva_turns = 0`, `student_confidence_rating = 4.0`
- Elapsed time since review: $t = 3.0\text{ days}$.

1. **Evidence Confidence**: `distinct_questions = 6 >= 5`, `source_variety = 4 >= 2`, `recency_days = 3.0 <= 21` $\Rightarrow$ **`Strong evidence`**.
2. **Mastery Estimate**:
   - Objective adjusted: $80.0 \times 1.05 + 3.0 = 87.0$, weight $0.55 \rightarrow 47.85$
   - Flashcard: $80.0$, weight $0.20 \rightarrow 16.00$
   - Revision: $\min(100, 1 \times 35) = 35.0$, weight $0.07 \rightarrow 2.45$
   - Confidence: $(4 / 5) \times 100 = 80.0$, weight $0.05 \rightarrow 4.00$
   - Available weight total: $0.55 + 0.20 + 0.07 + 0.05 = 0.87$
   - Mastery $= (47.85 + 16.00 + 2.45 + 4.00) / 0.87 = 70.30 / 0.87 \approx \mathbf{80.8\%}$ $\Rightarrow$ **`Strong Performance`**.
3. **Memory Retention**:
   - $S_0 = 2.5 + 1 \times 2.2 = 4.70$
   - $S_1 = 4.70 \times (0.70 + 0.80 \times 0.85) = 4.70 \times 1.38 = 6.486$
   - $S = 6.486 \times (0.75 + 0.80 \times 0.65) = 6.486 \times 1.27 \approx \mathbf{8.24\text{ days}}$
   - $R(3) = e^{-3.0 / 8.24} \approx \mathbf{0.695}\; (\mathbf{70\%})$
   - Target $t^* = \text{round}(-8.24 \ln(0.70)) = 3\text{ days} \Rightarrow$ next revision interval `3 days`.

---

## 8. Explicit Model Limitations

1. **Heuristic Parameters**: Weights ($0.55, 0.20, 0.13, 0.07, 0.05$), base stability ($2.5\text{ days}$), and revision gains ($+2.2\text{ days}$) are transparent educational heuristics — they are **not** trained neural predictors or empirically calibrated against biological human memory trials.
2. **No Official Grade Guarantee**: Readiness scores reflect syllabus completion, logged revision, capacity balance, and practice assessment averages only.
3. **Action-Triggered Recomputation**: Metrics update when students log activities or request recomputation (`POST /api/v1/learning-twin/recompute`), not via speculative background cron simulation while idle.
