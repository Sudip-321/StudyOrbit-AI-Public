# Phase 7 Architecture – Advanced AI Personal Tutor, Hybrid RAG & Learning Studio

**Project:** StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)  
**Alembic Revision:** `phase7_tutor_rag_001` (43 active tables in PostgreSQL `studyorbit_db`)  
**Scope:** Phase 7 ONLY (Persistent AI Personal Tutor, Hybrid RAG Retrieval, Verified Citations, Academic Notes & Notebook, Intelligent Diagrams, Flashcard Studio & Spaced Repetition, Practice Questions, Secure Unicode PDF/Markdown Exports, and Admin Telemetry).

---

## 1. High-Level Multi-Agent & Hybrid RAG Architecture

```mermaid
flowchart TD
    UI["AiTutorPage / LearningStudioPage / StudyPlannerPage"] --> API["FastAPI v1 Routers (/tutor, /learning, /documents, /admin)"]
    API --> AUTH["JWT + Student Ownership Guard + Privacy Toggle"]
    AUTH --> GREET{"Casual Greeting?"}
    GREET -- Yes --> DIRECT["Natural Short-Circuit Reply (No Fake Citations)"]
    GREET -- No --> SOURCE{"Source Mode Gate"}
    SOURCE -- general --> LLM["Gemini 3.1 Flash Lite Preview (REST + Truststore SSL)"]
    SOURCE -- "my_documents / selected_document / my_syllabus / hybrid" --> RAG["RAGService Hybrid Engine"]
    RAG --> FTS["PostgreSQL FTS (ts_rank_cd + OR Query + ILIKE)"]
    RAG --> VEC["Gemini Embedding-001 (3072-dim) + Cosine Similarity"]
    FTS --> RRF["Reciprocal Rank Fusion (k=60)"]
    VEC --> RRF
    RRF --> GATE{"Chunks Found in Strict Doc Mode?"}
    GATE -- No --> REFUSE["Honest Refusal (Zero Fabricated Citations)"]
    GATE -- Yes --> DELIM["Wrap Chunks in UNTRUSTED_ACADEMIC_DOCUMENT_EXCERPTS"]
    DELIM --> LLM
    LLM --> CIT["Citation Validator (Strict DocumentChunk Ownership)"]
    CIT --> SSE["Real SSE Stream / JSON Response + PostgreSQL Persistence"]
```

---

## 2. Database Schema Additions (`phase7_tutor_rag_001`)

| Table | Purpose | Key Isolation / Performance Columns |
| :--- | :--- | :--- |
| `document_embeddings` | Stores 3072-dim Gemini embeddings with SHA-256 cache | `chunk_id` (unique), `user_id`, `embedding_model`, `content_hash` |
| `tutor_conversations` | Persistent chat threads pinned, archived, context-bound | `user_id`, `subject_id`, `unit_id`, `study_session_id`, `source_mode`, `use_personal_context` |
| `tutor_messages` | Messages with mode, token/latency metrics & `request_uuid` | `conversation_id`, `user_id`, `status`, `retrieval_method`, `request_uuid` |
| `message_citations` | Verified document excerpt links attached to assistant messages | `message_id`, `user_id`, `document_id`, `chunk_id`, `page_number`, `verified` |
| `academic_notes` | AI-generated & student-authored notebook entries + coverage JSON | `user_id`, `subject_id`, `origin` (`ai_generated`/`ai_edited`/`student_created`), `topic_coverage` |
| `academic_diagrams` | Validated Mermaid syntax diagrams + text alternatives | `user_id`, `diagram_type`, `mermaid_syntax`, `is_syntax_valid`, `text_alternative` |
| `flashcard_decks` | Flashcard collections tied to units, notes, or documents | `user_id`, `subject_id`, `unit_id`, `note_id`, `source_type` |
| `flashcards` | Individual cards with SM-2 interval/ease & dedup hash | `deck_id`, `user_id`, `content_hash`, `next_review_date`, `interval_days` |
| `flashcard_reviews` | Recall rating history (`again`, `hard`, `good`, `easy`) | `flashcard_id`, `user_id`, `previous_interval_days`, `new_interval_days` |
| `practice_question_sets` | Practice question sets separating past-paper vs AI items | `user_id`, `subject_id`, `questions` JSON (`source_classification`) |
| `academic_export_records` | Tracks per-user downloadable A4 PDF and Markdown exports | `user_id`, `source_type`, `export_format`, `stored_path` |

Extended existing tables safely:
- `uploaded_documents`: `indexing_status`, `indexed_chunks_count`, `last_indexed_at`, `retrieval_mode`
- `document_chunks`: `chapter_heading`, `unit_id`, `token_count`, `content_hash`, `indexed_at`

---

## 3. Spaced Repetition Sync with Phase 6 Scheduling

```mermaid
sequenceDiagram
    participant Student
    participant Studio as Flashcard Studio
    participant API as FastAPI /learning/flashcards
    participant DB as PostgreSQL (studyorbit_db)

    Student->>Studio: Flip Flashcard & Click Easy/Good/Hard/Again
    Studio->>API: POST /cards/{id}/review
    API->>DB: Compute SM-2 interval_days & ease_factor
    API->>DB: Insert FlashcardReview record
    API->>DB: Sync linked Phase 6 RevisionSchedule due_date & interval_days
    API-->>Studio: Return updated card & next_review_date
```

---

## 4. Security & Integrity Controls

1. **Cross-Student Isolation**: Every Tutor, Note, Diagram, Flashcard, Practice Set, Document Index/Preview, and Export query filters explicitly on `user_id == current_user.id`. Foreign IDs return HTTP `404`.
2. **Prompt-Injection Defense**: Retrieved chunks and compressed conversation summaries are bounded inside `<<<UNTRUSTED_ACADEMIC_DOCUMENT_EXCERPTS>>>` and `<<<UNTRUSTED_CONVERSATION_SUMMARY>>>` with system directives to ignore embedded instructions.
3. **XSS & Code Execution Protection**: Frontend renders Markdown via `react-markdown` + `rehype-sanitize` (with minimal KaTeX math whitelist) + `mermaid` (`securityLevel: 'strict'`). Code blocks provide "Copy Code" only — zero execution.
4. **Secure File Exports**: `export_service.py` resolves Unicode/Devanagari fonts (`C:\Windows\Fonts\Nirmala.ttc`) internally on the server, generates files strictly under `backend/exports/user_{id}/` using sanitized filenames + UUID suffixes, and verifies containment before serving `FileResponse`.
5. **Privacy-Safe Admin Telemetry**: `GET /api/v1/admin/tutor-monitoring` (`require_role(["admin"])`) aggregates request counts, chunks, embeddings, tokens, latency, and error categories with zero exposure of student prompts, notes, or files.
