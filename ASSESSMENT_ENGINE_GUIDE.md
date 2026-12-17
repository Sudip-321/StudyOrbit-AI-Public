# StudyOrbit AI – Assessment Engine & Blueprint Guide

## Supported Question Formats (11 Types)

`QuestionValidator` validates and normalizes all 11 academic question formats before persisting any AI-generated or student-created item:

| Format Key | Scoring Method | Key Structural Checks |
|---|---|---|
| `mcq` | Deterministic | Minimum 3 unique non-empty options, single valid `correct_option_index` |
| `multi_select` | Deterministic (Partial optional) | Minimum 3 unique options, non-empty `correct_option_indices`, balanced partial marking |
| `true_false` | Deterministic | Canonical `["True", "False"]` options + boolean answer |
| `fill_blank` | Deterministic | Exact normalized text match + `accepted_variants_json` synonyms |
| `match_following` | Deterministic (Proportional) | Paired `left_items`, `right_items`, and `correct_pairs` mapping |
| `numerical` | Deterministic (`float` + tolerance) | Valid numeric constant + tolerance comparison without `eval()` |
| `short_answer` | AI Rubric Practice Evaluation | Structured 4-criterion rubric summing to `max_marks` |
| `long_answer` | AI Rubric Practice Evaluation | Multi-step derivation/essay rubric with model solution & key takeaways |
| `conceptual` | AI Rubric Practice Evaluation | Reasoning & intuition evaluation |
| `programming` | AI Rubric Practice Evaluation | Algorithm/code correctness, edge cases, complexity analysis rubric |
| `diagram` | AI Rubric + Mermaid Validator | Verified Mermaid syntax (`diagram_mermaid`) + text conceptual rubric |

---

## Adaptive Difficulty Engine

Inside `mode="adaptive"` assessments:
- Maintains `adaptive_current_difficulty` across `beginner -> easy -> medium -> hard -> advanced`.
- **Step Up**: 2 consecutive correct responses advance one level.
- **Step Down**: 2 consecutive incorrect responses step down one level to reinforce fundamentals.

---

## Custom University Blueprint Generator

`POST /api/v1/assessments/generate` accepts `sections[]`:
- Each `BlueprintSectionSpec` defines `section_label`, `title`, `question_type`, `difficulty`, `question_count`, `required_count` (optional choices such as attempt 2 of 3), `marks_per_question`, and `negative_marks_per_wrong`.
- `QuestionValidator.validate_blueprint_sections()` enforces `1 <= required_count <= question_count <= 30` and computes exact `total_marks = sum(required_count * marks_per_question)`.

---

## Weak-Topic Evidence & Phase 6 Smart Planner Integration

1. **Evidence Thresholds (`TopicAssessmentEvidence`)**:
   - `< 3` questions attempted -> `insufficient_evidence` (never fabricates false mastery or false alarms).
   - `>= 3` attempts & `< 60%` accuracy (or `>= 2` incorrect with `< 75%`) -> `needs_additional_practice`.
   - `60% – 79.9%` -> `developing`.
   - `>= 80%` -> `strong_evidence`.
2. **Conflict-Free Planner Sync**:
   - Automatically proposes an `AssessmentRevisionRecommendation` mapped to the earliest free interval returned by `AvailabilityService.compute_free_slots_for_date_range`.
   - Student **Approve** action creates a non-locked `StudySession` (`session_type="concept_revision"`) and, when topic/subject IDs are attached, a spaced `RevisionSchedule` item — never overwriting completed or locked sessions.
