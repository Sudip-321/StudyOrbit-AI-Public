# StudyOrbit AI — Phase 10 Architecture: Academic Knowledge Graph, Exam Survival Mode, Past Paper Analysis & Advanced Focus Workspace

**Phase**: Phase 10  
**Algorithm Version**: `10.0.0`  
**Database Head**: `phase10_kg_survival_focus_001`  

---

## 1. End-to-End Architecture Overview

Phase 10 builds four interconnected academic capabilities directly onto StudyOrbit AI's existing PostgreSQL, LangGraph, FastAPI, Hybrid RAG, and React SaaS foundation without introducing separate graph databases, duplicate student tables, or intrusive surveillance:

1. **Academic Knowledge Graph & Intelligent Learning Paths** (`knowledge_graph_service.py`, `graph_algorithms.py`, `KnowledgeGraphPage.tsx`)
2. **Exam Survival Mode & Last-Minute Revision Kits** (`exam_survival_service.py`, `ExamSurvivalPage.tsx`)
3. **Previous Examination Paper & Recurring Question Analysis** (`past_paper_service.py`)
4. **Advanced Focus Mode & Personal Academic Productivity** (`focus_mode_service.py`, `FocusTimerPage.tsx`)

```mermaid
flowchart TD
    A["Confirmed Student Curriculum<br/>(Subjects, Units, Topics, Prerequisites, Documents)"] --> B["knowledge_graph_service.py<br/>Deterministic Sync + Validated Gemini Suggestions"]
    B --> C[("PostgreSQL Knowledge Graph<br/>knowledge_graph_nodes<br/>knowledge_graph_relationships")]
    C --> D["graph_algorithms.py<br/>Cycle Detection & Kahn Topological Path Engine"]
    D --> E["Study Planner Proposal Queue<br/>(Requires Student Approval)"]

    F["Uploaded Past Papers<br/>(PDF / DOCX / TXT)"] --> G["past_paper_service.py<br/>SHA-256 Deduplicated Extraction & Topic Mapping"]
    G --> H[("past_paper_analysis_records<br/>extracted_past_questions")]
    H --> I["exam_survival_service.py<br/>Priority Scoring + Capacity Solver + Self-Healing"]
    I --> J["Revision Kits (EN/HI/NE) & A4 PDFs<br/>StudyOrbitPDF"]

    K["Focus Timer & Workspace<br/>(#/timer)"] --> L["focus_mode_service.py<br/>Timestamp Bounds + Pause Exclusion"]
    L --> M[("focus_timer_logs + advanced_focus_sessions<br/>academic_learning_events (Phase 9)")]
```

---

## 2. Database Entities (`phase10_kg_survival_focus_001`)

| Table | Purpose | Key Integrity Controls |
| --- | --- | --- |
| `knowledge_graph_nodes` | Stores `subject`, `unit`, `chapter`, `topic`, `concept`, `formula`, and `academic_resource` nodes | `UniqueConstraint("user_id", "node_key")` prevents duplicate nodes |
| `knowledge_graph_relationships` | Stores `contains`, `belongs_to`, `prerequisite_of`, `builds_upon`, `related_to`, `applies_to`, `explained_by`, `supported_by_document` edges | `UniqueConstraint("user_id", "source_node_id", "target_node_id", "relationship_type")` + provenance (`confirmed_syllabus`, `verified_document`, `student_created`, `ai_suggested`) |
| `knowledge_graph_generation_runs` | Records sync/AI suggestion outcomes & validation rejections | Powers zero-PII Admin operational telemetry |
| `learning_path_proposals` | Stores topologically ordered curriculum paths & advisories | Linked optionally to pending `StudyPlan` proposals |
| `exam_survival_plans` | Short-term survival configs (`24h`..`15d`, `custom`), priority topics, conflict-free blocks & unscheduled workload | Distinguishes `is_hypothetical_deadline` from saved `examinations` |
| `revision_kits` | Structured EN/HI/NE summaries, definitions, formulas, worked examples, diagrams, Q&A & checklists | Saves optionally into `academic_notes` with verified citations |
| `past_paper_analysis_records` | Tracks uploaded university/internal/model/practice papers | `UniqueConstraint("user_id", "document_id")` + `file_hash` dedup prevents double counting |
| `extracted_past_questions` | Extracted verbatim questions with source page, year, marks (or `unknown`), & topic match | Preserves source document links cleanly |
| `advanced_focus_sessions` | 1-to-1 workspace extension over `focus_timer_logs` | Tracks objective, quick notes, reflection & `paused_total_seconds` |

---

## 3. Graph Validation, Cycle Prevention & Learning Path Algorithms (`graph_algorithms.py`)

- **Prerequisite vs. Associative Edges**:
  - `prerequisite_of` ($A \rightarrow B$) and `builds_upon` ($B \rightarrow A$) normalize to directed edges `(required_prerequisite, dependent_topic)` and are checked via BFS reachability (`would_prerequisite_edge_create_cycle`) **before persistence or approval**. Invalid prerequisite cycles (including self-loops) are rejected cleanly with explicit conflict paths.
  - Non-prerequisite associative edges (`related_to`, `applies_to`, `explained_by`) allow bidirectional/cyclic conceptual associations freely.
- **Confirmed Curriculum Protection**: Edges with `origin = "confirmed_syllabus"` cannot be rejected or deleted from personal graph edit actions, preserving academic curriculum provenance. AI suggestions always enter with `verification_status = "pending_review"` and never enter Learning Path dependency traversal unless explicitly approved by the student.
- **Topological Learning Paths**:
  - Runs Kahn's algorithm over validated prerequisite edges within the selected subject or ancestor closure of a target topic, breaking ties by completion state, priority score, difficulty tier, unit number, and order index.
  - Detects and reports any pre-existing prerequisite cycles or disconnected topics, integrates Phase 9 `TopicLearningState` practice indicators, and queues Study Planner proposals strictly as `pending_approval`.

---

## 4. Exam Survival Prioritization & Honest Scheduling (`exam_survival_service.py`)

### Transparent Multi-Factor Prioritization
Each candidate topic computes a normalized $[0, 100]$ score using only factors with genuine evidence (missing marks weightages are reported as `"Not specified in syllabus"`, and unattempted topics are never labeled weak):
- **Exam Urgency (`0.25`)**: Derived from actual examination countdown (`days_remaining <= 2`: `1.0`, `<= 7`: `0.85`, else `0.65`).
- **Curriculum Weightage (`0.20`, when present)**: Uses explicit `SubjectTopic.marks_weightage`.
- **Past Paper Frequency (`0.20`, or `0.30` in `past_paper_driven` mode, when unique papers exist)**: Uses `appeared_in_papers / total_unique_papers`.
- **Digital Learning Twin Evidence (`0.18–0.20`, when present)**: Prioritizes `Needs Practice` or declining retention $R(t) < 0.70$.
- **Prerequisite Unlock Impact (`0.12`, when dependents exist)**, **Difficulty (`0.10`)**, and **Student Priority Override (`0.18`)**.

### Realistic Emergency Scheduling Limitations
- **Sleep & Recovery Guard**: Daily emergency caps are bounded to `<= 12.0 hours/day` with breaks respected (`short_break_minutes`); StudyOrbit AI never suggests skipping sleep.
- **Locked & Completed Preservation**: Schedules only into free windows computed via `availability_service.compute_free_slots_for_date_range(..., include_locked_sessions=True)`.
- **Unscheduled Workload Disclosure**: Any topics that cannot fit before `exam_date` / `exam_time` are returned explicitly in `unscheduled_topics` alongside estimated unscheduled hours and plan limitations.

---

## 5. Multi-Agent LangGraph Integration & Strict Access Control

- `backend/app/workflows/state.py`, `supervisor_agent.py`, and `graph.py` extend the existing 10-agent `StateGraph` with `"knowledge_graph"` (`knowledge_graph_node`) and `"exam_survival"` workflows routed through `Supervisor -> Syllabus -> Progress -> Exam Strategy -> Planner -> Revision -> Plan Validator`.
- All student routes under `/api/v1/knowledge-graph/*`, `/api/v1/exam-survival/*`, `/api/v1/past-papers/*`, and `/api/v1/focus-mode/*` bind strictly to `current_user.id`.
- Administrator monitoring in `AdminDashboardPage.tsx` calls `/api/v1/admin/phase10-monitoring` (`require_role(["admin"])`), returning anonymized platform totals only.

---

## 6. Modified & Created Files Inventory

### Backend
- **New**: `backend/app/models/knowledge_graph.py`, `backend/app/models/exam_survival.py`, `backend/alembic/versions/2026_12_03_0001-phase10_kg_survival_focus.py`, `backend/app/schemas/phase10.py`, `backend/app/services/graph_algorithms.py`, `backend/app/services/knowledge_graph_service.py`, `backend/app/services/past_paper_service.py`, `backend/app/services/exam_survival_service.py`, `backend/app/services/focus_mode_service.py`, `backend/app/api/v1/endpoints/knowledge_graph.py`, `backend/app/api/v1/endpoints/exam_survival.py`, `backend/tests/test_phase10_kg_survival_focus.py`
- **Modified**: `backend/app/models/__init__.py`, `backend/tests/conftest.py`, `backend/app/services/export_service.py`, `backend/app/workflows/state.py`, `backend/app/agents/supervisor_agent.py`, `backend/app/workflows/graph.py`, `backend/app/api/v1/api_router.py`, `backend/app/api/v1/endpoints/admin.py`

### Frontend
- **New**: `frontend/src/api/phase10.ts`, `frontend/src/pages/KnowledgeGraphPage.tsx`, `frontend/src/pages/ExamSurvivalPage.tsx`, `frontend/src/test/phase10_kg_survival_focus.test.tsx`
- **Modified**: `frontend/src/pages/FocusTimerPage.tsx`, `frontend/src/pages/DashboardPage.tsx`, `frontend/src/pages/AdminDashboardPage.tsx`, `frontend/src/api/admin.ts`, `frontend/src/App.tsx`, `frontend/src/components/layout/CollapsibleSidebar.tsx`, `frontend/src/components/layout/CommandPalette.tsx`, `frontend/src/test/App.test.tsx`
