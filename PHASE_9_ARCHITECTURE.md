# StudyOrbit AI — Phase 9 Architecture: Digital Learning Twin & Learning Analytics

**Phase**: Phase 9 — Digital Learning Twin, Advanced Learning Analytics, Memory Retention Modeling & Personalized Academic Intelligence  
**Algorithm Version**: `9.0.0`  
**Database Head**: `phase9_learning_twin_001`  

---

## 1. Core Architectural Principle: Observed Evidence vs. Heuristic Estimates

Phase 9 enforces a strict data and presentation boundary between **authentic measured student records** and **transparent rule-based academic estimates**:

1. **Measured Observations** (persisted facts, never interpolated or fabricated):
   - Completed study session durations (`StudySession.actual_duration_minutes`) plus unlinked `FocusTimerLog` minutes (`session_id IS NULL` — avoiding double counting completed linked study blocks).
   - Graded objective quiz and mock examination item counts and percentages (`AssessmentAttempt`, `AttemptAnswer`).
   - AI-scored oral examination turn scores (`VivaSession`, explicitly marked AI-estimated).
   - Flashcard review outcomes (`FlashcardReview`, SM-2 recall history).
   - Scheduled and completed revision sessions (`RevisionSchedule`).
   - Self-reported topic confidence ratings and syllabus completion toggles (`SubjectTopic`).
2. **Deterministic Heuristic Estimates** (computed cleanly in Python in `learning_metrics_engine.py`):
   - **Evidence Confidence** (`Insufficient evidence`, `Limited evidence`, `Moderate evidence`, `Strong evidence`) explaining *why* a topic estimate is strong or provisional.
   - **Estimated Topic Mastery** (with hard academic safeguards: study duration alone never proves mastery; one question never produces `Strong Performance`; objective `< 50%` stays `Needs Practice`).
   - **Memory Retention Heuristic** ($R(t) = e^{-t / S}$), suppressed when no recall activity exists.
   - **Exam Preparation Readiness Indicator** (normalized 5-factor index; explicitly **never** an examination grade or pass predictor).
   - **Academic Workload Feasibility** comparing scheduled + pending revision workload against real weekly capacity (`AvailabilityWindow` & `AvailabilityException`).

AI language models (Google Gemini via existing administrator-approved configuration) **never** override deterministic numbers — Gemini is invoked strictly to turn pre-computed summary statistics into a concise optional student coaching narrative when the student's privacy settings allow AI insights.

---

## 2. End-to-End Phase 9 System Flow

```mermaid
flowchart TD
    A["Student Academic Actions<br/>(Study Sessions, Focus Timer, Quizzes, Mocks,<br/>AI Viva, Flashcards, Revisions, Syllabus, Exams)"] --> B["learning_evidence_service.py<br/>Idempotent PostgreSQL Event Capture<br/>(ON CONFLICT DO NOTHING)"]
    B --> C[("academic_learning_events<br/>uq_learning_event_user_dedup")]
    C --> D["learning_metrics_engine.py<br/>Deterministic Engine v9.0.0<br/>(Mastery, Confidence, R(t), Streaks, Readiness, Workload)"]
    D --> E[("Digital Learning Twin Tables<br/>student_learning_twins<br/>topic_learning_states<br/>learning_snapshots<br/>learning_recommendations<br/>what_if_simulations<br/>learning_twin_job_runs")]
    E --> F["LangGraph Multi-Agent Extension<br/>ProgressAgent + learning_twin_node"]
    E --> G["FastAPI REST API<br/>/api/v1/learning-twin/*"]
    E --> H["StudyOrbitPDF Generator<br/>A4 Learning Twin Reports"]
    E --> I["Admin Monitoring API<br/>/api/v1/admin/learning-twin-monitoring<br/>(Zero PII Operational Aggregates)"]
    G --> J["Frontend Student Portal<br/>Digital Learning Twin (#/twin)<br/>Learning Analytics (#/analytics)<br/>Dashboard Highlights (#/dashboard)"]
    I --> K["Frontend Admin Portal<br/>AI System Monitoring Tab"]
```

---

## 3. PostgreSQL Data Model (`backend/app/models/learning_twin.py`)

Alembic migration `2026_12_02_0002-phase9_learning_twin.py` (`phase9_learning_twin_001`) adds seven dedicated tables without disturbing any Phase 1–8 records:

| Table | Purpose | Key Constraints / Notes |
| --- | --- | --- |
| `academic_learning_events` | Immutable academic event ledger | `UniqueConstraint("user_id", "dedup_key", name="uq_learning_event_user_dedup")` prevents double counting |
| `student_learning_twins` | Per-student rolled-up measured totals, streaks, readiness & workload JSON | `user_id` unique FK -> `users.id` (`CASCADE`) |
| `topic_learning_states` | Granular per-topic measured metrics, mastery category, confidence, $R(t)$ & source refs | `UniqueConstraint("user_id", "topic_id", name="uq_twin_topic_state")` |
| `learning_snapshots` | Historical progress checkpoints recorded only on material state change | Stores `state_delta_json` and observed KPIs |
| `learning_recommendations` | Evidence-backed, deduplicated student action suggestions | Links cleanly to AI Tutor, Quiz Studio, Flashcards, AI Viva, or Study Planner |
| `what_if_simulations` | Saved capacity & workload simulations (`is_applied` flag) | Strictly isolated from live timetables unless student clicks **Apply** |
| `learning_twin_job_runs` | Execution timing & success/failure log for Admin monitoring | Zero student PII exposed in `/admin/learning-twin-monitoring` |

---

## 4. Event Capture Hooks & Anti-Double-Counting Architecture

`backend/app/services/learning_evidence_service.py` captures incremental non-fatal `safe_emit` events across existing workflows and performs idempotent backfill via `sync_existing_records_to_events`:

- `planner_service.py`: Study session completed/missed/rescheduled and focus timer completion events.
- `assessment_service.py`: Objective quiz and mock exam completion events.
- `viva_service.py`: AI Viva completion events (stored cleanly in `subjective_viva_score_percent`).
- `learning_studio_service.py`: Flashcard SM-2 review events.
- `revision_service.py`: Spaced revision completion events.
- `exam_service.py`: Examination creation, update, and deletion events.
- `availability_service.py`: Study availability capacity and rest-day changes.
- `subjects.py`: Syllabus topic completion and self-reported confidence updates.

**Study Duration Anti-Double-Counting Rule**:  
Because `StudySession.actual_duration_minutes` already accumulates completed linked focus logs in Phase 6, `learning_twin_service.py` totals completed `StudySession` durations and appends **only unlinked** `FocusTimerLog` entries (`session_id IS NULL`), ensuring logged study time is never inflated twice.

---

## 5. Multi-Agent LangGraph & Backend API Surface

### LangGraph Extensions
- `backend/app/agents/progress_agent.py`: Enriches agent context with genuine `TopicLearningState` strengths and practice gaps while respecting insufficient-evidence guards.
- `backend/app/workflows/state.py`, `backend/app/agents/supervisor_agent.py`, and `backend/app/workflows/graph.py`: Adds `learning_twin_node` and `learning_twin` workflow orchestration alongside existing Study Plan, Tutoring, and Assessment pipelines.

### Student Endpoints (`/api/v1/learning-twin/*`, Strict `current_user.id` Isolation)
- `GET /api/v1/learning-twin` — Sync evidence and retrieve the authenticated student's full Digital Learning Twin.
- `POST /api/v1/learning-twin/recompute` — Manually trigger event sync, twin recomputation, and snapshot evaluation.
- `GET /api/v1/learning-twin/subjects` & `/subjects/{subject_id}` — Subject-level learning profiles and cascading unit breakdown.
- `GET /api/v1/learning-twin/topics/{topic_id}` — Granular topic state, evidence counts, $R(t)$, and source references.
- `GET /api/v1/learning-twin/events` — Paginated academic learning event ledger (`limit`, `offset`).
- `GET /api/v1/learning-twin/analytics` — Date-filtered analytics (`today`, `7d`, `30d`, `term`, `custom`) with configured timezone conversion and chart datasets.
- `GET /api/v1/learning-twin/snapshots` — Meaningful historical snapshots.
- `POST /api/v1/learning-twin/recommendations/{rec_id}/action` — `dismiss`, `complete`, or `suggest_session` (creates a pending Study Planner proposal rather than mutating an active timetable uninvited).
- `POST /api/v1/learning-twin/what-if`, `GET /what-if/history`, `POST /what-if/{sim_id}/apply` — Isolated hypothetical capacity simulator + explicit approval path.
- `POST /api/v1/learning-twin/narrative` — Privacy-gated Gemini summary (`personalization_enabled` & `ai_insights_enabled` checked on server).
- `POST /api/v1/learning-twin/export/pdf` & `GET /exports/{export_id}/download` — Generates and serves A4 PDF Learning Twin reports via `StudyOrbitPDF`.

### Administrator Telemetry (`require_role(["admin"])`)
- `GET /api/v1/admin/learning-twin-monitoring` — Returns strictly anonymized aggregate metrics (`total_learning_events`, `total_student_twins`, `total_topic_states`, `total_snapshots`, `active_recommendations`, `job_runs_completed`, `job_runs_failed`, `avg_calculation_duration_ms`, `recommendation_failures`, `related_workflow_executions`).

---

## 6. Complete Phase 9 File Inventory

### Backend (New & Modified)
- **New**: `backend/app/models/learning_twin.py`, `backend/alembic/versions/2026_12_02_0002-phase9_learning_twin.py`, `backend/app/schemas/learning_twin.py`, `backend/app/services/learning_evidence_service.py`, `backend/app/services/learning_metrics_engine.py`, `backend/app/services/learning_twin_service.py`, `backend/app/api/v1/endpoints/learning_twin.py`, `backend/tests/test_phase9_learning_twin.py`
- **Modified**: `backend/app/models/__init__.py`, `backend/tests/conftest.py`, `backend/app/api/v1/api_router.py`, `backend/app/api/v1/endpoints/admin.py`, `backend/app/api/v1/endpoints/subjects.py`, `backend/app/agents/progress_agent.py`, `backend/app/agents/supervisor_agent.py`, `backend/app/workflows/state.py`, `backend/app/workflows/graph.py`, `backend/app/services/planner_service.py`, `backend/app/services/assessment_service.py`, `backend/app/services/viva_service.py`, `backend/app/services/learning_studio_service.py`, `backend/app/services/revision_service.py`, `backend/app/services/exam_service.py`, `backend/app/services/availability_service.py`, `backend/app/services/export_service.py`

### Frontend (New & Modified)
- **New**: `frontend/src/api/learningTwin.ts`, `frontend/src/pages/DigitalLearningTwinPage.tsx`, `frontend/src/test/phase9_learning_twin.test.tsx`
- **Modified**: `frontend/src/pages/AnalyticsPage.tsx`, `frontend/src/pages/DashboardPage.tsx`, `frontend/src/pages/AdminDashboardPage.tsx`, `frontend/src/api/admin.ts`, `frontend/src/App.tsx`, `frontend/src/components/layout/CollapsibleSidebar.tsx`, `frontend/src/components/layout/CommandPalette.tsx`, `frontend/src/test/App.test.tsx`
