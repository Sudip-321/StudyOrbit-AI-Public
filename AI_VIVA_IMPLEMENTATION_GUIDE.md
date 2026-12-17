# StudyOrbit AI – Interactive AI Viva Simulator Implementation Guide

## Overview

The Phase 8 Interactive AI Viva Simulator (`AiVivaPage.tsx`, `VivaService`, `VivaExaminerAgent`) enables realistic oral and written viva defense across two modes:

1. **Subject Oral Viva (`viva_mode="subject"`)**: Grounded in enrolled syllabus units, topics, notes, and uploaded course documents via `Hybrid RAG` (`rag_service.hybrid_retrieve`).
2. **Final-Year Project Viva (`viva_mode="project_viva"`)**: Grounded in the student's uploaded project report, synopsis, or architecture PDF (`document_id`) to defend problem formulation, database design, algorithms, evaluation metrics, and limitations.

---

## 5 Examiner Personas & Multilingual Support

- `friendly_professor`: Supportive framing and clear conceptual probing.
- `standard_university`: Balanced university external examiner format.
- `strict_academic`: Rigorous formal definitions, invariants, and edge cases (always polite and respectful).
- `conceptual_interviewer`: Architecture trade-offs and technical depth.
- `project_viva_examiner`: End-semester B.Tech project defense jury examiner.
- Languages supported across prompts, follow-ups, and PDF exports: **English (`en`)**, **Hindi (`hi`)**, and **Nepali (`ne`)** (rendered with Windows Devanagari `Nirmala.ttc` font support in PDF exports).

---

## Voice Capability Honesty & Accessible Fallbacks

StudyOrbit AI follows strict voice-technology transparency in `AiVivaPage.tsx`:
- **Capability Detection**: Checks `window.SpeechRecognition || window.webkitSpeechRecognition` for speech-to-text and `window.speechSynthesis` for optional prompt readout.
- **Client-Side STT Disclosure**: Clearly informs the student that browser speech recognition uses the browser's speech API and that StudyOrbit never stores raw audio files or penalizes accents, speed, or microphone noise.
- **Editable Transcript Confirmation**: Captured STT output fills an editable response box; students can inspect or refine wording (`was_transcript_edited`) before clicking **Submit Viva Answer**.
- **Full Written Fallback**: In browsers without Web Speech API (or if mic permission is declined/unavailable), the simulator defaults immediately to `Written Text Oral Mode` without blocking any workflow.

---

## Multi-Turn Adaptive Lifecycle

- `POST /api/v1/assessments/viva/sessions`: Retrieves subject/project RAG excerpts and generates Turn 1 opening prompt via Gemini.
- `POST /api/v1/assessments/viva/sessions/{id}/answer`: Evaluates the completed turn under prompt-injection delimiters (`<<<UNTRUSTED_STUDENT_ANSWER_START>>>`), updates running `overall_ai_estimated_score`, and either asks an adaptive follow-up (probing vague points or advancing to the next concept) or automatically generates `final_report_json` when `target_question_count` completes.
- `POST /api/v1/assessments/viva/sessions/{id}/pause` & `resume`: Allows cleanly pausing and resuming oral sessions.
- `POST /api/v1/assessments/viva/sessions/{id}/complete`: Allows finishing early and synthesizing a structured viva report + PDF exports (`viva_sheet`, `viva_report`).
