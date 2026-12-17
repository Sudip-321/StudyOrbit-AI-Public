# StudyOrbit AI – Phase 8.1 Test & Verification Report

## Automated Backend Suite (`studyorbit_test_db`)

- Command: `.venv\Scripts\python.exe -m pytest backend/tests -q`
- Result: **159 passed, 1 warning in 26.24s** (`8 / 8` in `backend/tests/test_phase8_assessments_viva.py`)
- New Regression Suites Added:
  - `test_viva_selected_document_uses_filename_attribute_no_attribute_error`: Verifies selected `UploadedDocument` with `filename`, automatic RAG retrieval, `client_request_id` idempotent retry without duplicate LLM calls, and `GET /api/v1/profile/privacy/export-data` without `AttributeError`.
  - `test_viva_document_edge_cases_ownership_missing_pending_and_empty_doc`: Verifies unauthorized cross-student document denial (`403 DOCUMENT_ACCESS_DENIED`), missing/deleted document (`404 DOCUMENT_NOT_FOUND`), empty scanned Project Viva guard (`400 DOCUMENT_NO_EXTRACTED_TEXT`), and pending-index `extracted_text` fallback (`201`).

---

## Automated Frontend Suite & Build Verification

- Command: `npm --prefix frontend run test`
- Result: **11 / 11 test files, 59 / 59 tests passed in 7.50s** (`5 / 5` in `frontend/src/test/phase8_assessments_viva.test.tsx`)
  - Verified short Examiner Style labels + description card, middle-truncated long document filenames, `DOCUMENT_NOT_FOUND` inline alert banner, and idempotent `Retry Launch` preserving `client_request_id`.
- TypeScript Check & Production Build (`npm --prefix frontend run build`):
  - Exited with code `0` (`tsc -b` **0 errors**, Vite bundle built cleanly in **24.80s**).

---

## Live Non-Mocked Gemini E2E Acceptance (`studyorbit_test_db`)

- Executed real FastAPI HTTP routes backed by Google Gemini (`gemini-3.1-flash-lite-preview`) on a genuine uploaded & RAG-indexed study guide (`Distributed_Systems_Raft_Architecture_StudyGuide.txt`, `document_id=511`, `chunks=1`):
  - **Selected-Document Subject Viva**: Prompt grounded cleanly in Raft Leader Election (`doc.filename` verified in `context_summary`).
  - **Retry Idempotency (`client_request_id`)**: Returned exact existing Viva session without duplicating turns.
  - **Multi-Turn Answer Evaluation & Follow-up**: Turn 1 evaluated (`2.0 / 5.0`), generated adaptive Turn 2 follow-up, completed viva (`score=2.5 / 10.0`).
  - **Final-Year Project Viva (`project_viva`)**: Generated architecture-specific defense question (`2f + 1` quorum).
  - **General Academic Viva**: Generated conceptual question cleanly with no document selected.
  - **Session History**: Retrieved all `3` viva sessions cleanly via `GET /api/v1/assessments/viva/sessions`.
- Terminal Verdict: `ALL_PHASE8_1_LIVE_VIVA_E2E_PASSED`.

---

## Production Database Preservation (`studyorbit_db`)

- Alembic Revision: `phase8_assessment_viva_001` (`COUNT: 6` genuine user accounts untouched: IDs `28, 29, 120, 121, 160, 244`).
- Note on Browser STT Coverage: Voice capture uses client-side browser `SpeechRecognition` (`AiVivaPage.tsx`) when supported and automatically falls back to written text oral mode in unsupported browsers/JSDOM without fabricating audio metrics.
