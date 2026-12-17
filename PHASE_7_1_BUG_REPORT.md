# Phase 7.1 Bug Report – Root Cause Analysis & Resolution

**Project:** StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)  
**Reported Failure:** AI Tutor failing on `"explain newtons law"` with:  
`AI Tutor could not complete the request due to a provider error: 'list' object has no attribute 'get'`  
**Secondary Issue:** Uploaded Physics document (`BSc_Physics_-_Tribhuvan_University_Syllabus__Course_Structure.pdf`, `id=1`) displaying `indexing_status = "pending"` and missing retry without duplicate messages.

---

## 1. Exact Root Cause & Traceback Analysis

### Affected Files & Functions
1. **External SDK / Provider Error Parser:** `.venv/Lib/site-packages/google/api_core/exceptions.py` -> `from_http_response()` (line 554) and `format_http_response_error()` (line 514) invoked via `langchain_google_genai.ChatGoogleGenerativeAI(..., transport="rest")` when calling Gemini `:streamGenerateContent`.
2. **Backend Classification Wrapper:** `backend/app/services/tutor_service.py` -> `classify_gemini_error()` (previously masked unhandled internal `AttributeError` as an `upstream_error` provider message) and direct `str(ai_res.content)` usage without list/multi-block normalization.
3. **RAG Indexing & Migration State:** `backend/app/services/rag_service.py` -> `index_document()`, `backend/app/services/document_service.py` -> `ingest_document()`, and `backend/app/api/v1/endpoints/tutor.py` / `frontend/src/pages/AiTutorPage.tsx`.

### Exact Failing Mechanism
1. In `studyorbit_db`, message `id=2` (`assistant`, `status='failed'`, `duration_ms=10452`) occurred when `ChatGoogleGenerativeAI(..., transport="rest")` streamed from Google Gemini's `:streamGenerateContent` REST endpoint during an intermittent Google HTTP `503` / overload response.
2. Google Gemini's `:streamGenerateContent` REST endpoint frames error responses inside a **JSON array** (`[{"error": {"code": 503, "message": "...", "status": "UNAVAILABLE"}}]`).
3. Inside `google/api_core/exceptions.py`:
   ```python
   payload = response.json()  # returns Python list: [{"error": {...}}]
   error_message = payload.get("error", {}).get("message", "unknown error")
   ```
   Because `payload` was a `list` instead of a `dict`, line 514 threw:
   ```
   AttributeError: 'list' object has no attribute 'get'
   ```
4. `tutor_service.py` caught the unhandled `AttributeError` and surfaced it through `classify_gemini_error` as `"AI Tutor could not complete the request due to a provider error: 'list' object has no attribute 'get'"`.

---

## 2. Implemented Corrections

1. **Strongly Typed Gemini REST Adapter & Normalizer (`backend/app/services/gemini_adapter.py`)**:
   - Replaced the buggy `google.generativeai`/`google.api_core` REST path in `backend/app/agents/llm_factory.py` with `GeminiRESTChatModel` targeting Google Gemini `v1beta` REST (`:generateContent` and `:streamGenerateContent?alt=sse`) using `requests` + Windows OS `truststore` SSL certificates and `x-goog-api-key` headers (zero API keys in URLs/logs).
   - Implemented `extract_google_http_error()`, `normalize_provider_response()`, `extract_text_from_content()`, and `parse_structured_json()` with typed schemas (`ProviderErrorDetail`, `NormalizedProviderResponse`) handling:
     - Dictionary payloads, list-wrapped error arrays (`[{"error": ...}]`), candidate lists, multi-block content arrays (`[{"type": "text", "text": "..."}]`), SDK `AIMessage`/`AIMessageChunk`, Pydantic models, empty `[]`/`{}`, missing fields, and malformed JSON.
   - Added transient HTTP 503 fallback from preview `gemini-3.1-flash-lite-preview` to live Google GA alias `gemini-flash-lite-latest` (recording the actual model that answered in `model_name`).
2. **Honest Error Separation (`backend/app/services/tutor_service.py`, `tutor.py`)**:
   - Upgraded `classify_gemini_error()` to classify `ProviderAdapterError`, network timeouts, and provider HTTP exceptions distinctly from internal Python/DB exceptions (`internal_application_error`, HTTP `500`, full server traceback logged via `logger.exception`).
   - Allowed `AppException` to propagate cleanly from FastAPI routes so error codes (`INTERNAL_APPLICATION_ERROR`, `GEMINI_QUOTA_EXCEEDED`, `GEMINI_SERVICE_UNAVAILABLE`, etc.) are preserved accurately.
3. **RAG Document Indexing & Workflow Integration (`rag_service.py`, `document_service.py`, `learning_studio_service.py`, `tutor_agent.py`)**:
   - Standardized indexing status transitions (`pending`, `indexing`, `reindexing`, `completed`, `failed`), persisted `indexed_chunks_count` and `retrieval_mode` cleanly, and indexed existing Physics PDF `id=1` in `studyorbit_db`.
   - Recorded genuine multi-agent workflow runs (`AIWorkflow` + `AgentExecutionRecord` steps for `supervisor`, `resource`, `tutor`) for Agent Command Center visibility.
   - Normalized Learning Studio structured JSON parsing (`parse_structured_json`) across notes, diagrams, flashcards, and practice questions.
4. **Retry Without Duplicate User Prompts & UI Improvements (`tutor.py`, `AiTutorPage.tsx`, `DocumentLibraryPage.tsx`)**:
   - Added `POST /api/v1/tutor/conversations/{id}/retry` and updated `regenerate` to reuse the existing student prompt without creating duplicate user messages.
   - Added inline **Retry Failed Response** buttons, inline **Index RAG / Re-index** controls with chunk count & status badges, hybrid no-excerpt disclosures, long filename truncation, and disabled empty PDF/Flashcard export buttons when no valid answer exists.
