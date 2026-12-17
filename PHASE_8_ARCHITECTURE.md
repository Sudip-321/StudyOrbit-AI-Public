# StudyOrbit AI – Phase 8 Architecture: Intelligent Assessments, Mock Exams & Interactive AI Viva Simulator

## Overview

Phase 8 delivers a full-stack academic examination, adaptive assessment, personal question bank, weak-topic remediation, and interactive AI Viva oral simulator powered by FastAPI, PostgreSQL (`alembic` revision `phase8_assessment_viva_001`), LangGraph, Google Gemini (`gemini-3.1-flash-lite-preview`), FPDF2 Unicode PDF reporting, and React + TypeScript.

---

## Multi-Agent & Service Architecture

```mermaid
flowchart TD
    Student["Student UI: QuizExamPage / AiVivaPage"] --> API["FastAPI /api/v1/assessments/*"]
    API --> AssessSvc["AssessmentService"]
    API --> VivaSvc["VivaService"]
    API --> ExportSvc["ExportService (PDF & Markdown)"]

    AssessSvc --> RAG["Hybrid RAG Retrieval (FTS + Embeddings)"]
    AssessSvc --> QuizAgent["QuizAgent (Gemini Structured JSON)"]
    QuizAgent --> Validator["QuestionValidator (11 Types + Mermaid + SHA-256)"]
    Validator -->|Valid Questions| PG[("PostgreSQL: 10 Phase 8 Tables")]
    Validator -->|Malformed / Duplicate Retry <=2| QuizAgent

    AssessSvc --> Evaluator["AnswerEvaluator"]
    Evaluator -->|Objective Types| DetScore["Deterministic Scorer (No eval())"]
    Evaluator -->|Subjective Types| AIRubric["Prompt-Injection Isolated AI Rubric"]
    DetScore --> Evidence["TopicAssessmentEvidence Engine"]
    AIRubric --> Evidence
    Evidence -->|Needs Practice| PlannerSync["AssessmentRevisionRecommendation -> Phase 6 StudySession & RevisionSchedule"]

    VivaSvc --> VivaExaminer["VivaExaminerAgent (5 Personas, EN/HI/NE)"]
    VivaExaminer --> RAG
    VivaExaminer --> PG
```

---

## Security & Examination Integrity Boundaries

1. **Zero Premature Answer-Key Exposure**:
   - `SafeAssessmentQuestionRead` and active `in_progress` attempt serialization strip `correct_answer_json`, `answer_explanation`, `rubric_json`, and `accepted_variants_json`.
   - `POST /api/v1/assessments/export/assessment_answer_key/{id}` rejects exports while a student has an active `in_progress` `mock_exam` attempt (`HTTP 403`).
2. **Server-Authoritative Mock Exam Timer**:
   - Start records `started_at` and `server_expires_at` (`started_at + time_limit_minutes`).
   - Subsequent saves, loads, and submissions check UTC server time; expired mock exams automatically finalize with `"status": "expired"` and reject late answer writes.
3. **Prompt-Injection Isolation & Clamped Subjective Marks**:
   - Student written answers and oral transcripts are placed inside strict untrusted delimiters (`<<<UNTRUSTED_STUDENT_ANSWER_START>>>` ... `<<<UNTRUSTED_STUDENT_ANSWER_END>>>`).
   - Returned AI rubric scores are clamped deterministically to `[0.0, max_marks]` and labeled `"AI-Estimated Practice Evaluation"`.
4. **No Arbitrary Code Execution (`eval()` Forbidden)**:
   - Objective numerical/formula questions are scored purely using normalized numeric parsing + configurable tolerance without `eval()`.
5. **Strict Student Isolation & Admin Privacy**:
   - Every assessment, question bank row, attempt, recommendation, and viva session is filtered by `user_id == current_user.id`.
   - `GET /api/v1/admin/assessment-monitoring` aggregates strictly anonymized platform counts.

---

## PostgreSQL Schema (`phase8_assessment_viva_001`)

| Table | Purpose |
|---|---|
| `question_bank_items` | Reusable personal & generated questions, bookmarks, accuracy tracking, SHA-256 dedup hash |
| `assessments` | Quiz, Timed Mock Exam, Adaptive, Incorrect Revision, and Printable Paper headers |
| `assessment_sections` | Custom university blueprint sections (`required_count`, `marks_per_question`, negative marking) |
| `assessment_questions` | Locked question instances per assessment (all 11 types, Mermaid diagrams, verified citations) |
| `assessment_attempts` | Server-timed attempt state, adaptive difficulty tracking, deterministic vs AI-estimated scores |
| `attempt_answers` | Per-question responses, review flags, hint reveals, rubric feedback, scoring provenance |
| `topic_assessment_evidence` | Longitudinal accuracy (`strong_evidence`, `developing`, `needs_additional_practice`, `insufficient_evidence`) |
| `assessment_revision_recommendations` | Pending/Approved/Dismissed remedial revision proposals wired to Phase 6 `StudySession` & `RevisionSchedule` |
| `viva_sessions` | Subject & Project Viva configurations, examiner persona, voice capability disclosure, final summary |
| `viva_turns` | Multi-turn examiner prompts, adaptive follow-ups, oral/written transcripts, turn-level rubric feedback |
