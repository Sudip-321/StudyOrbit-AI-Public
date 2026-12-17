# StudyOrbit AI – Phase 8.1 Bug Report

## Confirmed Incident Summary

- **Failing Endpoint**: `POST /api/v1/assessments/viva/sessions` (`start_viva_session` in `backend/app/api/v1/endpoints/assessments.py:205`)
- **Failing Function**: `VivaService._gather_viva_context` (`backend/app/services/viva_service.py:93`)
- **Backend Exception**: `AttributeError: 'UploadedDocument' object has no attribute 'original_filename'`
- **Observed Frontend Symptom**: `Viva Launch Failed` / `Failed to fetch`

---

## Exact Root Causes

1. **Nonexistent `UploadedDocument.original_filename` Attribute**:
   - In `backend/app/models/academic.py`, `UploadedDocument` stores the uploaded display name in column `filename` (`Mapped[str]`), NOT `original_filename`.
   - `VivaService._gather_viva_context` accessed `doc.original_filename` whenever a student launched a Viva session with `document_id` selected, raising `AttributeError`.
   - A full backend audit caught an identical attribute mismatch in `ProfileService.export_student_data` (`backend/app/services/profile_service.py:458-460`), which accessed `d.original_filename`, `d.document_type`, and `d.processing_status` instead of `d.filename`, `d.file_type`, and `d.status`.
   - In `VivaExaminerAgent.generate_opening_question` (`backend/app/agents/viva_examiner.py:57`), RAG chunks returned by `rag_service.hybrid_retrieve()` carry `"document_title"`, whereas the prompt formatter only read `e.get("document_name", "Doc")`.

2. **Why Browser `fetch()` Displayed `"Failed to fetch"` on Backend Unhandled 500s**:
   - FastAPI attaches `@app.exception_handler(Exception)` inside Starlette's `ServerErrorMiddleware`, which executes *outside* `CORSMiddleware`. An unhandled `AttributeError` returned HTTP 500 without `Access-Control-Allow-Origin` headers, causing cross-origin browser `fetch()` (`localhost:5173 -> 127.0.0.1:8000`) to throw `TypeError: Failed to fetch` instead of parsing the error payload.
   - Additionally, `frontend/src/api/client.ts` unconditionally called `await response.json()`, masking non-JSON responses and rethrowing raw `"Failed to fetch"` network errors.

3. **Document Retrieval, Validation & Minor UI Gaps**:
   - Missing/foreign `document_id` (and `subject_id`/`unit_id`/`topic_id`) previously failed silently instead of returning `404`/`403` domain exceptions.
   - `Subject Viva` without `document_id` skipped automatic RAG retrieval, and pending-indexing documents with `extracted_text` did not gracefully fall back to extracted text.
   - `AiVivaPage.tsx` had duplicate page padding tight under `TopNavbar`, long option text inside narrow selects (`examinerStyle` & `documents`), no inline retry alert banner, no client `client_request_id` retry idempotency, and rigid `|| 5` input coercion while editing turn/duration counts.

---

## Corrective Changes Implemented

| File | Fix Summary |
|---|---|
| [viva_service.py](backend/app/services/viva_service.py) | Fixed `doc.original_filename` -> `doc.filename`; enforced `404 DOCUMENT_NOT_FOUND` / `403 DOCUMENT_ACCESS_DENIED` / `400 DOCUMENT_NO_EXTRACTED_TEXT`; enabled automatic RAG retrieval across Subject & Project Viva with `extracted_text` fallback; added `client_request_id` retry idempotency and structured `INVALID_VIVA_CONFIG`, `DOCUMENT_RETRIEVAL_ERROR`, `DATABASE_ERROR`, and `INTERNAL_APPLICATION_ERROR` handlers. |
| [viva_examiner.py](backend/app/agents/viva_examiner.py) | Updated RAG chunk label lookup to `e.get('document_title') or e.get('document_name') or 'Course Material'`. |
| [assessment_service.py](backend/app/services/assessment_service.py) | Added explicit ownership checks for `req.document_ids` (`404`/`403`), structured `DOCUMENT_RETRIEVAL_ERROR` handling, and `extracted_text` fallback using `sd.filename`. |
| [profile_service.py](backend/app/services/profile_service.py) | Fixed `UploadedDocument` fields in `export_student_data` (`d.filename`, `d.file_type`, `d.status`). |
| [exceptions.py](backend/app/core/exceptions.py) | Added safe allowlisted CORS header attachment on `global_exception_handler` fallback so unexpected internal errors never hide behind opaque browser CORS `"Failed to fetch"` errors. |
| [assessment.py](backend/app/schemas/assessment.py) | Added optional `client_request_id` on `VivaCreateRequest` (no Alembic DB migration required). |
| [client.ts](frontend/src/api/client.ts), [assessments.ts](frontend/src/api/assessments.ts) | Safe text/JSON parsing, explicit `NETWORK_UNREACHABLE` diagnostics instead of raw `"Failed to fetch"`, and `client_request_id` forwarding on Viva launch/retry. |
| [AiVivaPage.tsx](frontend/src/pages/AiVivaPage.tsx), [QuizExamPage.tsx](frontend/src/pages/QuizExamPage.tsx), [AttemptRunnerView.tsx](frontend/src/components/assessments/AttemptRunnerView.tsx), [TopNavbar.tsx](frontend/src/components/layout/TopNavbar.tsx) | Removed double outer padding + adjusted runner sticky offset (`top-16`) so titles never clip under `TopNavbar`; separated Examiner Style description out of `<select>`; middle-truncated long document filenames cleanly (`truncateFilename`); added explicit `2–15` question / `5–60` min validation; rendered inline `[ERROR_CODE]` alert with idempotent `Retry Launch` button. |
