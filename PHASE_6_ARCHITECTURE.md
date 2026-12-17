# StudyOrbit AI – Phase 6 System Architecture & Algorithms

**Project**: StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)  
**Phase**: Phase 6 – Intelligent Study Planner, Automatic Timetable Generation & Self-Healing Study Scheduling  
**Date**: 2026-12-01  

---

## 1. End-to-End Multi-Agent + Deterministic Scheduling Architecture

StudyOrbit AI separates **qualitative academic recommendations** (LangGraph + Google Gemini) from **hard constraint timetable synthesis and validation** (deterministic scheduling & validation engines). Gemini never generates unverified schedules or invents subjects/dates; every timetable slot is verified mathematically before preview and before database persistence.

```mermaid
flowchart TD
    UI["React Study Planner & FullCalendar UI"] --> API["FastAPI /api/v1/planner/* Router"]
    API --> PlannerSvc["PlannerService Orchestrator"]
    PlannerSvc --> LG["LangGraph StateGraph (compiled_workflow_graph)"]

    subgraph LangGraph Collaborative Flow
        Sup["Supervisor Agent"] --> Syl["Syllabus Agent (PostgreSQL)"]
        Syl --> Prog["Progress Analyzer Agent (PostgreSQL)"]
        Prog --> Exam["Exam Strategy Agent"]
        Exam --> Plan["Study Planner Agent + Deterministic Scheduling Engine"]
        Plan --> Rev["Revision Agent (Day 1–30 Spaced Repetition)"]
        Rev --> Val["Plan Validator Agent (Hard Constraint Gatekeeper)"]
        Val -- "Invalid & retries < 2" --> Plan
        Val -- "Valid / Bounded Exit" --> Fin["Finalize Node"]
    end

    LG --> DB[("PostgreSQL (studyorbit_db)")]
    Plan -. "Optional Qualitative Advice" .-> Gemini["Google Gemini (gemini-3.1-flash-lite-preview)"]
```

---

## 2. Deterministic Scheduling Algorithm (`DeterministicSchedulingEngine`)

Located in [scheduling_engine.py](backend/app/services/scheduling_engine.py) and [availability_service.py](backend/app/services/availability_service.py).

### Algorithmic Steps
1. **Horizon Resolution**: Maps requested scope (`today`, `tomorrow`, `weekly`, `monthly`, `exam_prep`, `custom`) into `[start_date, end_date]` using the student's configured IANA timezone (`ZoneInfo`).
2. **Workload Collection**: Loads confirmed `StudentSubject`, `SubjectUnit`, pending `SubjectTopic` (`is_completed=False`), `TopicPrerequisite`, active `Examination`, and due `RevisionSchedule` items scoped strictly to `user_id`. Completed topics are never scheduled as new learning.
3. **Prioritization**: Scores each pending topic with `PrioritizationService` (Section 3).
4. **Topological Ordering & Cycle Detection (Kahn's Algorithm)**:
   - Builds directed dependency edges `prerequisite_topic_id -> topic_id`.
   - Repeatedly selects zero-in-degree ready topics sorted by `(-priority_score, unit_number, order_index)`.
   - If cycles remain after exhausting zero-in-degree nodes, records the cyclic topic IDs in `circular_prerequisites` and breaks the tie cleanly so execution always terminates.
5. **Exact Free-Slot Subtraction**:
   - For each date in range, skips weekly `rest_days` and full-day `AvailabilityException` holidays.
   - Takes recurring `available`/`preferred_study` windows (or `preferred_periods` fallback), subtracts `college`/`work`/`personal_commitment` blocks, partial exceptions, past wall-clock minutes for today, and locked/existing active `StudySession` intervals (with `short_break_minutes` padding).
   - Caps daily total by `min(daily_hours_limit, explicit_window_sum)`.
6. **Constraint Allocation & Unscheduled Reporting**:
   - Places each topic into the earliest interval `>= min_allowed_date` (from prerequisites) and `<= exam_deadline`, inserting `short_break_minutes` or `long_break_minutes` after `max_continuous_study_minutes`.
   - Any topic that cannot fit without breaking daily limits, overlaps, or exam deadlines is added explicitly to `unscheduled_workload` instead of generating an impossible schedule.

---

## 3. Transparent Subject & Topic Prioritization Algorithm

Located in [prioritization_service.py](backend/app/services/prioritization_service.py).

### Configurable Default Weights
| Factor | Weight | Source Tag |
|---|---:|---|
| Examination Urgency (days remaining) | `0.30` | `student_provided` |
| Explicit Topic Marks / Exam Weightage | `0.20` | `syllabus_extracted` / `student_provided` |
| Topic Difficulty (`easy`..`very_hard`) | `0.15` | `syllabus_extracted` / `ai_estimated` |
| Prerequisite Unlock Impact (dependent count) | `0.15` | `syllabus_extracted` |
| Student Subject / Exam Priority | `0.10` | `student_provided` |
| Revision / Confidence Deficit | `0.10` | `performance_record` |

### Dynamic Missing-Factor Normalization
To avoid penalizing students who do not yet have exam weightages or quiz history:
$$\text{Score} = 100 \times \frac{\sum_{f \in \text{Present}} w_f \cdot v_f}{\sum_{f \in \text{Present}} w_f}$$
Missing factors are omitted from both numerator and denominator, never treated as poor performance, and never invented.

---

## 4. Self-Healing Rescheduling Algorithm (`SelfHealingService`)

Located in [self_healing_service.py](backend/app/services/self_healing_service.py).

```mermaid
sequenceDiagram
    participant Student
    participant SelfHealing as SelfHealingService
    participant Slots as AvailabilityService
    participant Validator as PlanValidatorAgent
    participant DB as PostgreSQL

    Student->>SelfHealing: Trigger Reschedule / Load Dashboard
    SelfHealing->>DB: Detect overdue scheduled/in_progress sessions (student TZ)
    SelfHealing->>DB: Transition overdue -> missed + log activity
    SelfHealing->>Slots: Find future unlocked sessions conflicting with updated availability
    SelfHealing->>DB: Exclude completed, locked & already-replaced sessions
    SelfHealing->>Slots: Compute future free slots [today .. today+horizon]
    SelfHealing->>Validator: Run all 14 deterministic checks on proposed replacements
    Validator-->>SelfHealing: Validation Report + Unscheduled Conflicts
    SelfHealing->>DB: Save ReschedulingProposal (status='pending')
    alt Opt-in auto_apply_low_impact AND impact='low' AND valid
        SelfHealing->>DB: Atomic TX: Mark original 'rescheduled', insert replacements, create StudyPlanVersion
    else Standard Review Required
        SelfHealing-->>Student: Present diff & explanation for explicit Approval/Rejection
    end
```

### Invariants Enforced
- **Completed sessions** (`status == 'completed'`) are immutable historical records and are never moved or duplicated.
- **Locked sessions** (`is_locked == True`) are never moved and act as hard obstacles when computing replacement intervals.
- **Duplicate prevention**: Tracks `rescheduled_from_session_id` so the same missed session can never spawn duplicate recovery sessions.
- **Atomic versioned updates**: Approving a proposal marks original sessions `'rescheduled'`, inserts replacement `StudySession` records, creates a `'revised'` `StudyPlanVersion`, and updates `StudyPlan.active_version_id` inside one database transaction.

---

## 5. Spaced Repetition & Focus Timer Integrity

- **Spaced Repetition (`RevisionService`)**: Uses configurable initial intervals `[1, 3, 7, 14, 30]` days. Low confidence (`1–2`) shortens the next interval to `1–2` days for immediate reinforcement; high confidence (`4–5`) progresses along standard retention checkpoints while capping before upcoming subject exam dates.
- **Focus Timer (`FocusTimerLog`)**: Uses real UTC `started_at` / `ended_at` timestamps, `client_session_uuid` unique constraint for idempotent duplicate prevention, and `localStorage` recovery across refreshes. Linked syllabus topics are NEVER marked completed automatically by timer countdown alone — explicit student confirmation (`mark_topic_completed=True`) is required.

---

## 6. Database Schema Extensions (Alembic Revision `phase6_scheduling_001`)

1. `study_plans` (extended with `plan_scope`, `start_date`, `end_date`, `is_active_plan`, `active_version_id`, `total_planned_minutes`, `unscheduled_workload_minutes`, `workflow_id`, `agent_state_metadata`)
2. `student_availability_settings`
3. `availability_windows`
4. `availability_exceptions`
5. `examinations`
6. `study_plan_versions`
7. `study_sessions`
8. `study_session_activities`
9. `revision_schedules`
10. `rescheduling_proposals`
11. `plan_validation_results`
12. `focus_timer_logs`
13. `notifications`
