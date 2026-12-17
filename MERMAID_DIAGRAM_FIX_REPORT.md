# StudyOrbit AI – Mermaid Diagram Syntax Validation, Automatic Repair & Global Rendering Fix Report

**Date:** December 3, 2026  
**Project:** StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)  
**Environment:** PostgreSQL `studyorbit_db` preserved cleanly (`alembic_version`: `phase102_study_plans_schema_001`); automated backend tests isolated strictly to `studyorbit_test_db`; Gemini configuration unchanged.

---

## 1. Confirmed Error & Exact Root Cause

### Observed Failure
Academic notes and formulas generated cleanly, but embedded diagrams such as Recurrent Neural Network (RNN) architecture flows failed with:
- `"Diagram preview unavailable"` / `"Parse error on line 7"`
- Example malformed AI block:
  ````markdown
  ```mermaid
  flowchart TD
      X[Input x_t] --> H[Hidden State h_t]
      H_prev[Hidden State h_t-1] --> H
      H --> Y[Output y_t]
      H --> H_next[Hidden State h_t+1]

      *Figure: The recurrent loop where the hidden
      state is updated based on current input...
  ```
  ````

### Dual Root Cause Identified
1. **Gemini Prompt & Output Boundary Mixing:**  
   - Prompts in `learning_studio_service.py` (notes generator), `tutor_service.py` (`VISUAL DIAGRAM` directive), and `exam_survival_service.py` asked for diagrams and captions (`*Figure: ...*`), allowing Gemini to emit Markdown captions, unclosed fences, or explanatory sentences **inside** the ```` ```mermaid ```` code block, as well as unquoted node labels containing hyphens/subscripts (`H_prev[Hidden State h_t-1]`).
2. **Missing Render-Time Normalization, Parser Pre-Validation & Buggy Backend Question Validation:**  
   - `MermaidDiagramViewer.tsx` passed raw code straight to `mermaid.render()` without extracting stray Markdown captions/prose, normalizing unquoted labels, validating with `mermaid.parse()`, or running bounded deterministic repair for previously saved notes.
   - `backend/app/agents/question_validator.py:297` had a latent tuple-unpacking mismatch (`is_diag_ok, clean_m, _diag_err = validate_mermaid_syntax(...)` while `validate_mermaid_syntax` returned a 2-tuple).

---

## 2. Modified & Created Files

### Backend
- [mermaid_utils.py](backend/app/utils/mermaid_utils.py) *(New)* — Shared Mermaid extraction, caption/prose separation, label quoting, security filtering, strict validation, bounded 2-pass deterministic repair, and Markdown fence sanitizer.
- [learning_studio_service.py](backend/app/services/learning_studio_service.py) — Updated Notes & Diagram generation prompts, enforced `sanitize_markdown_mermaid_blocks` on generated notes, normalized `generate_diagram`, and added `repair_or_regenerate_diagram()` (deterministic first + bounded 1-shot AI repair fallback).
- [learning.py (API)](backend/app/api/v1/endpoints/learning.py) & [learning.py (Schemas)](backend/app/schemas/learning.py) — Added `POST /api/v1/learning/diagrams/repair` (`RepairDiagramRequest` / `RepairDiagramResponse`) with rate limiting (`15/min`).
- [tutor_service.py](backend/app/services/tutor_service.py) — Hardened `diagram_clause` prompt rules and applied `sanitize_markdown_mermaid_blocks` before saving AI Tutor responses (`send_message` and `stream_message`).
- [exam_survival_service.py](backend/app/services/exam_survival_service.py) — Updated Revision Kit diagram prompt rules, preferred vertical `flowchart TD`, and normalized `summary_markdown` + `diagrams` outputs.
- [question_validator.py](backend/app/agents/question_validator.py) — Fixed the 3-tuple unpacking bug using `normalize_and_repair_mermaid()`.
- [export_service.py](backend/app/services/export_service.py) — Integrated `sanitize_markdown_mermaid_blocks` and `extract_and_normalize_mermaid` into `StudyOrbitPDF` diagram summaries and unclosed-fence parsing.
- [test_mermaid_validation_repair.py](backend/tests/test_mermaid_validation_repair.py) *(New)* — Automated backend regression tests against `studyorbit_test_db`.

### Frontend
- [mermaidUtils.ts](frontend/src/utils/mermaidUtils.ts) *(New)* — Reusable extraction, normalization, caption placement, bounded deterministic repair (Pass 1 & Pass 2), strict security token & SVG DOM sanitization, SVG container fitting, and saved-note block replacement helper.
- [MermaidDiagramViewer.tsx](frontend/src/components/learning/MermaidDiagramViewer.tsx) — Full `Extract -> Normalize -> mermaid.parse -> Bounded Repair -> Strict Render` pipeline, student-friendly error banner (`"This diagram could not be displayed. Try repairing or regenerating it."`), **Repair Diagram**, **Regenerate Diagram**, **Save Repaired Diagram**, **View Diagram Source**, **Copy Source**, **Retry Rendering**, collapsible technical diagnostics, zoom/reset/fullscreen, SVG export, and Light/Dark reactivity.
- [AcademicMarkdownRenderer.tsx](frontend/src/components/learning/AcademicMarkdownRenderer.tsx) — Runs `preprocessMarkdownMermaidBlocks` before `ReactMarkdown` and forwards `onSaveRepairedDiagram`.
- [LearningStudioPage.tsx](frontend/src/components/learning/LearningStudioPage.tsx) & [learning.ts](frontend/src/api/learning.ts) — Added `learningApi.repairDiagram` and explicit user-triggered `Save Repaired Diagram` persistence (`PATCH /learning/notes/{id}`).
- [ExamSurvivalPage.tsx](frontend/src/pages/ExamSurvivalPage.tsx) — Wired `activeKit.diagrams` through the shared `MermaidDiagramViewer`.
- [mermaid_validation_repair.test.tsx](frontend/src/test/mermaid_validation_repair.test.tsx) *(New)* — Comprehensive Vitest regression tests reproducing the exact RNN error and all diagram types/fallback/security/saved-note behaviors.

---

## 3. Prompt, Normalization, Validation & Repair Design

- **Updated Gemini Prompt Instructions:**
  - Diagram code blocks must contain **ONLY** valid Mermaid syntax (`flowchart TD` preferred, safe alphanumeric IDs, quoted labels whenever subscripts/math/punctuation exist like `H_prev["Hidden State h_t-1"]`).
  - Zero headings, zero bullets, zero prose paragraphs, zero HTML/scripts, zero extra code fences, and zero `*Figure: ...*` captions inside fences (fence must be closed before emitting captions below).
- **Safe Extraction & Normalization:**
  - Strips accidental nested/unclosed fences, detects valid Mermaid headers (`flowchart`, `graph`, `sequenceDiagram`, `classDiagram`, `stateDiagram-v2`, `stateDiagram`, `erDiagram`, `mindmap`, `timeline`, `gantt`, `pie`), preserves `%%` Mermaid comments untouched, pulls multi-line `*Figure: ...*` captions and trailing English prose outside (avoiding false positives on words like `"state is updated..."`), quotes special characters in node labels, and closes unambiguous unclosed `subgraph` blocks.
- **Parser Validation & Bounded Repair:**
  - Uses `mermaid.parse()` prior to `mermaid.render()` with `securityLevel: 'strict'`.
  - Runs at most 2 deterministic repair passes (quote/label balancing & safe quoting), then optionally triggers a single bounded AI regeneration call (`POST /api/v1/learning/diagrams/repair`) only when clicked by the student. Never claims repair succeeded unless `mermaid.parse()` passes.
- **Previously Saved Notes Compatibility:**
  - Safe render-time normalization fixes malformed saved notes visually on display without altering PostgreSQL records silently; students get an explicit **Save Repaired Diagram** button to persist clean diagram syntax when desired.

---

## 4. Verification Summary

| Verification Command | Outcome | Notes |
| :--- | :--- | :--- |
| `cd frontend; npx vitest run` | **14 test files passed (79 tests passed)** (`9.95s`) | Covers exact RNN caption/label repair, CNN/flowchart/sequence/state/process diagrams, unclosed fences, SVG export, Light/Dark themes, KaTeX formulas, strict XSS blocking, unrepairable fallback UI, and explicit saved-note persistence (`mermaid_validation_repair.test.tsx`, `phase7_tutor_learning.test.tsx`). |
| `cd frontend; npx tsc -b` | **0 errors** | Checked all TypeScript definitions cleanly. |
| `cd frontend; npm run build` | **`✓ built in 37.74s`** | Transformed `4,025` modules into `frontend/dist/`. |
| `cd frontend; npm audit --omit=dev` | **`found 0 vulnerabilities`** | KaTeX `0.19.1` security overrides preserved intact. |
| `.\.venv\Scripts\pytest.exe backend/tests -q` | **195 passed, 1 warning** (`38.94s`) | Runs strictly against `studyorbit_test_db`; covers `test_mermaid_validation_repair.py`, `test_learning_studio_formatting_pdf.py`, and `test_study_plan_horizons_and_migration.py`. |

---

## 5. Remaining Limitations

1. **Severely Corrupted Non-Mermaid Code:** If an old saved note contains corrupted text that cannot be deterministically repaired (e.g., missing node connections or non-Mermaid pseudo-code), automatic render-time repair refuses to invent unrelated content and shows the fallback banner with **Regenerate Diagram** (requiring network + Gemini availability) alongside readable source/summary controls.
2. **Static A4 PDF Diagrams:** Server-side PDF exports (`StudyOrbitPDF`) render Mermaid blocks as structured **"Diagram Flow Summary"** callout cards with extracted Figure captions because headless Chromium/`mermaid-cli` rasterization is intentionally absent from the backend runtime; full vector `.svg` downloads are available directly in the interactive diagram viewer.
