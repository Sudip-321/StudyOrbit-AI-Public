# StudyOrbit AI – Phase 8.2 Test & Verification Report

**Project:** StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)  
**Test Database (Isolated):** `studyorbit_test_db`  
**Main Database (`studyorbit_db`):** Preserved untouched (`0` test records leaked)  

---

## 1. Automated Backend Pytest Results (`studyorbit_test_db`)

Command:
```powershell
.venv\Scripts\python.exe -m pytest backend/tests -q -o log_cli=false
```

- **Phase 8 & 8.2 Suite (`backend/tests/test_phase8_assessments_viva.py`)**: **10 / 10 passed** in `3.82s`
- **Full Backend Test Suite (`backend/tests`)**: **161 passed, 1 warning** in `22.31s`
- **Key Verified Scenarios**:
  - `test_phase82_viva_cascading_scope_status_lifecycle_retention_and_validation`: Verified cascading `Subject -> Unit -> Topic` Viva scoping, `score_status == "not_evaluated"` initialization, invalid turn/duration rejection, retention protection rejecting completed Viva deletion (`400 RETENTION_POLICY_PROTECTED`), cancel/archive workflows, explicit `confirm=true` delete requirement (`400 CONFIRMATION_REQUIRED` -> `204`), and expired Viva resume prevention (`400 VIVA_EXPIRED`).
  - `test_phase82_assessment_validation_filters_analytics_autosave_and_immutability`: Verified `mock_exam + adaptive` (`400`), `mock_exam + immediate_feedback=True` (`400`), `documents` source with no files (`400 DOCUMENT_REQUIRED_FOR_SOURCE`), empty Incorrect Revision message (`"Complete a practice quiz to unlock personalized incorrect-answer revision."`), `client_request_id` deduplication, full hydrated auto-save response, live analytics KPI parity, filtered assessment queries & archiving, and immutability of submitted `AssessmentQuestion` records when editing the underlying `QuestionBankItem`.

---

## 2. Automated Frontend Tests, Type-Check, Build & Dependency Security

1. **Vitest Unit & Component Suite (`npm --prefix frontend run test`)**:
   - **Result**: **11 test files passed (11)**, **61 tests passed (61)** in `7.47s`
   - Phase 8 & 8.2 suite ([phase8_assessments_viva.test.tsx](frontend/src/test/phase8_assessments_viva.test.tsx)): **7 / 7 passed**, verifying cascading `Subject -> Unit -> Topic` controls, Project Viva missing-doc `PROJECT_DOCUMENT_REQUIRED` check, exact Section 5 voice privacy wording, `"Not evaluated yet"` status, confirmed Viva deletion, Viva & Assessment report Phase 7/Tutor/Planner actions, empty Incorrect Revision disabled state, and Saved Assessments filters.
2. **TypeScript Compiler & Vite Production Bundle (`npm --prefix frontend run build`)**:
   - **Result**: **`tsc -b` 0 errors**, **4017 modules transformed**, Vite production bundle built cleanly in `24.95s` (dist outputs in `frontend/dist/`).
3. **Production Dependency Audit (`npm --prefix frontend audit --omit=dev --audit-level=high`)**:
   - **Result**: **Exited with code 0** — **0 high or critical vulnerabilities** (4 low-severity transitive findings reported in `katex` via `remark-math`/`rehype-katex`).

---

## 3. Live Non-Mocked Google Gemini Acceptance Suite (`studyorbit_test_db`)

Executed real HTTP requests + live Google Gemini (`gemini-3.1-flash-lite-preview`) + real PostgreSQL (`studyorbit_test_db`) end-to-end:

| Check | Outcome | Observed Result |
| :--- | :--- | :--- |
| Isolated student auth & academic seed | PASSED | Registered & verified student, seeded `CS601 - Operating Systems` + Unit + Topic + project PDF |
| Live Topic-Specific Subject Viva | PASSED | Gemini generated grounded Viva question, evaluated spoken-equivalent answer, returned follow-up, completed session (`3.0/5.0`) |
| Project Viva Missing-Doc & Grounded Defense | PASSED | Unattached `project_viva` rejected (`400 PROJECT_DOCUMENT_REQUIRED`); document-attached `project_viva` launched grounded jury question |
| Live 5-Question Quiz Generation & Evaluation | PASSED | Generated 5 validated MCQs, submitted attempt cleanly (`0.0/5.0` on deliberate mix) |
| Timed Mock Exam Key Hiding | PASSED | Active timed mock attempt returned `correct_answer_json: None` for all questions |
| Live Analytics Parity | PASSED | `GET /assessments/analytics` reflected `completed_quizzes >= 1` & `in_progress_assessments >= 1` |
| Phase 7 Revision Note & PDF Exports | PASSED | Generated live short revision note and valid `viva_report` & `assessment_report` PDFs (`>500` bytes; `19923` bytes for assessment report) |
| Main DB Integrity Check | PASSED | `studyorbit_db` preserved exact **6 genuine users** (`[28, 29, 120, 121, 160, 244]`) before & after run |

---

## 4. Known Limitations & Local Startup Commands

- **Browser Web Speech API Availability**: Live browser speech recognition (`SpeechRecognition` / `webkitSpeechRecognition`) and `speechSynthesis` depend on browser/OS support (verified in Chromium; JSDOM tests honestly render the `"Written Text Fallback Mode"` badge). Microphone voice capture could not be exercised inside headless Pytest/JSDOM, though transcript editing, `voice_transcript` mode tracking, and privacy notices are verified end-to-end.
- **Recommending Revision in Study Planner**: **Recommend Revision Session** buttons pre-fill `sessionStorage` (`studyorbit_planner_suggested_topic`) and navigate cleanly to the Study Planner page rather than injecting synthetic unapproved schedule blocks silently.

### Windows PowerShell Run Commands

```powershell
# 1. Start FastAPI Backend (from repository root)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

# 2. Start Vite React Frontend (separate PowerShell terminal)
npm --prefix frontend run dev

# 3. Run Full Automated Verification
.\.venv\Scripts\python.exe -m pytest backend/tests -q -o log_cli=false
npm --prefix frontend run test
npm --prefix frontend run build
```
