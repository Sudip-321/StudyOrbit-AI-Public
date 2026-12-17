# StudyOrbit AI – Phase 10.3 Previous Exam Paper Upload, Document Selection & Analysis Fix Report

**Date:** December 4, 2026  
**Project:** StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)  
**Environment:** PostgreSQL `studyorbit_db` preserved without modification (`alembic_version`: `phase102_study_plans_schema_001`); all automated tests isolated strictly to `studyorbit_test_db`; existing Gemini & Mermaid/KaTeX configurations preserved.

---

## 1. Root Cause Analysis

Inspection of [ExamSurvivalPage.tsx](frontend/src/pages/ExamSurvivalPage.tsx) and the backend Phase 10 past paper pipeline revealed four concrete defects:

1. **Empty Previous Exam Papers Dropdown & Missing Upload Path:**
   - The `Previous Exam Papers` tab populated `"Select Document from Library"` solely from previously uploaded documents (`documentsApi.getDocuments()`). If no papers were already in the library, the dropdown showed only the empty placeholder option (`selectedDocId === ""`), keeping the `Analyze Paper` button (`disabled={!selectedDocId}`) permanently disabled with no upload option inside Exam Survival Mode.
2. **Unrendered State & Missing Analysis History View:**
   - `paperSubjectId` state and `analyses` state were fetched in `loadAll()`, but neither was rendered on the `past-papers` tab — students could not filter/assign Subject directly on the tab or inspect saved paper analysis records and individual extracted questions (question number, full text, marks, mapped curriculum topic, and source page).
3. **Single-Line Extraction Limitation & Missing Cross-Module Enrichment:**
   - `PastPaperService._extract_questions_deterministic` in [past_paper_service.py](backend/app/services/past_paper_service.py) parsed single lines only, missing multi-line wrapped examination questions and lacking an optional grounded Gemini fallback when non-scanned papers use unnumbered/paragraph layouts.
   - `learning_studio_service.generate_practice_questions`, `exam_survival_service.generate_revision_kit`, and `scheduling_engine` / `prioritization_service.score_topic` did not yet incorporate extracted `ExtractedPastQuestion` / recurring `PastPaperAnalysisRecord` evidence when available.

---

## 2. Implemented Fixes

### Frontend ([ExamSurvivalPage.tsx](frontend/src/pages/ExamSurvivalPage.tsx))
- **Direct Upload Panel inside Exam Survival Mode:** Added an accessible drag-and-drop & file-browse uploader (`accept=".pdf,.docx,.txt"`) with client-side extension, empty-file, and `20 MB` validation reusing `documentsApi.uploadDocument(file, subjectId)` (`POST /api/v1/documents/upload`).
- **Automatic Refresh & Selection:** Immediately after upload, refreshes eligible (`pdf`, `docx`, `txt`) documents from the library, auto-selects the newly uploaded document (`setSelectedDocId`), enables `Analyze Paper`, and reports scanned-PDF warnings honestly when `is_scanned` is detected.
- **Rendered Subject Selector & Saved Analysis History:** Exposed the **Subject** selector (`paperSubjectId` + `"All Subjects (General)"`), wired subject changes to reload `analyses` & `recurring` data, and added the **Saved Paper Analysis History** section with status/classification/year/subject badges, expandable question lists (number, topic badge, marks or unspecified, source page), plus empty, loading, and retryable error states.
- **Heading & Dark/Light Mode Polish:** Added `min-w-0`, `leading-tight` / `leading-snug`, `break-words`, and dark-mode contrast classes across page headers, inputs, and cards.

### Backend
- [past_paper_service.py](file:///./backend/app/services/past_paper_service.py): Upgraded `_extract_questions_deterministic` for multi-line wrapped exam questions, section boundaries, and explicit marks (bounded `1..100` to avoid matching exam years); added strictly grounded `_extract_questions_with_gemini` fallback (verifying `>= 70%` token overlap against source text so zero fabricated items are kept) used only when `< 2` questions match on non-scanned documents (`>= 120` chars).
- [learning_studio_service.py](backend/app/services/learning_studio_service.py): `generate_practice_questions` now includes student-owned `ExtractedPastQuestion` items alongside RAG document chunks so genuine past-paper items can be clearly distinguished (`extracted_from_past_paper` vs `ai_generated_practice`).
- [exam_survival_service.py](backend/app/services/exam_survival_service.py): `generate_revision_kit` and `_synthesize_revision_kit_with_gemini` now incorporate observed `past_paper_service.get_recurring_analysis` evidence (in both Gemini synthesis and deterministic fallback).
- [prioritization_service.py](backend/app/services/prioritization_service.py) & [scheduling_engine.py](backend/app/services/scheduling_engine.py): Added optional `past_paper_frequency` priority factor (`past_paper_observed` provenance) computed strictly from deduplicated analyzed papers when present (zero penalty when no past papers exist).
