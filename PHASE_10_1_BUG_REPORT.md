# StudyOrbit AI — Phase 10.1 Bug & Regression Analysis Report

**Phase**: Phase 10.1 — Frontend Regression Test Fixing & Production Build Verification  
**Date**: 2026-12-03  

---

## 1. Root Cause Analysis of Reported Frontend Failures

### Failure 1 — Stale Development Phase Label & Unmocked Parallel Telemetry Calls
- **File**: `frontend/src/test/phase8_assessments_viva.test.tsx` (Lines 570–572) & `frontend/src/pages/AdminDashboardPage.tsx` (Lines 667, 762, 820)
- **Observed Symptom**: Assertion expected `/Phase 8 Assessment Engine, Mock Exams & AI Viva Telemetry/i`, while commercial UI transformation (Phase 8.3 / Phase 10) required removing internal `Phase 7`, `Phase 8`, and `ACTIVE` badge phrasing from user-facing headings. Additionally, `AdminDashboardPage` (`initialTab="ai-monitoring"`) triggered unmocked parallel requests (`getLearningTwinMonitoring`, `getPhase10Monitoring`, and `AiAgentsPage` `workflowsApi.*` calls), logging `NETWORK_UNREACHABLE` stderr noise and risking concurrent `Promise.all` stalls.
- **Root Cause**:
  1. Leftover internal development headings (`Phase 7 AI Personal Tutor, Hybrid RAG & Learning Studio Telemetry` and `Phase 8 Assessment Engine, Mock Exams & AI Viva Telemetry`) plus `10 Active Agents` badge remained inside `AdminDashboardPage.tsx`, mismatched with commercial copy guidelines.
  2. Incomplete test mocks in `phase8_assessments_viva.test.tsx` left parallel Admin/Workflow endpoints hitting live `http://127.0.0.1:8000` during Vitest.
- **Fix Implemented**:
  - Updated `AdminDashboardPage.tsx` headings to clean commercial SaaS labels (`AI Personal Tutor, Hybrid RAG & Learning Studio Telemetry`, `Assessment Engine, Mock Exams & AI Viva Telemetry`, and `10 Academic Agents` badge) without removing any telemetry cards or data.
  - Updated `phase8_assessments_viva.test.tsx` to use semantic `findByRole('heading', { name: /Assessment Engine, Mock Exams & AI Viva Telemetry/i })`, asserted concrete metrics (`14`, `Bank Items: 28`, `9 / 3`, `4 (2 done)`, `Speech: Browser Web Speech API`), and added complete mocks for `getLearningTwinMonitoring`, `getPhase10Monitoring`, and `workflowsApi.admin*`.

### Failure 2 — Concurrent `401` Token-Refresh Deadlock & Incomplete `AdminDashboardPage` Test Mocks
- **File**: `frontend/src/test/phase10_kg_survival_focus.test.tsx` (Lines 291–293) & `frontend/src/api/client.ts` (Lines 43–126)
- **Observed Symptom**: Under `AdminDashboardPage initialTab="ai-monitoring"`, `Knowledge Graph, Exam Survival & Focus Operations` and `Nodes: 42 • Edges: 55` failed `waitFor` when unmocked parallel `Promise.all` calls ran against a local dev backend returning `401`, or when `InteractiveGraphResponse` mock omitted `execution_trace`.
- **Root Cause**:
  1. **Genuine Application Regression in `frontend/src/api/client.ts`**: When multiple concurrent `apiClient()` requests in `Promise.all` encountered `401 Unauthorized` simultaneously, the first request acquired `isRefreshing = true` and subsequent callers queued inside `refreshSubscribers`. When `/auth/refresh` failed or threw, `client.ts` cleared `isRefreshing = false` **without rejecting queued subscribers**, leaving every queued `Promise` permanently pending and blocking `AdminDashboardPage.loadAiTelemetry()`'s `Promise.all` indefinitely.
  2. `phase10_kg_survival_focus.test.tsx` did not mock `authApi.getAuthConfig`, `getSchedulingMonitoring`, `getTutorMonitoring`, `getAssessmentMonitoring`, `getLearningTwinMonitoring`, or `workflowsApi.admin*` inside `<AiAgentsPage adminMode={true} />`, causing unmocked HTTP traffic during Vitest execution.
- **Fix Implemented**:
  - Fixed `frontend/src/api/client.ts` by adding `onRefreshFailed(err)` so all queued `refreshSubscribers` reject cleanly whenever refresh fails or throws, preventing concurrent `Promise.all` hangs.
  - Completed deterministic mocks in `phase10_kg_survival_focus.test.tsx` (including `execution_trace: []` on `adminGetInteractiveGraph`) and verified exact rendered values using semantic `findByRole('heading', ...)`.

### Failure 3 — Race Condition Between Initial Subject Card Render & Deferred Unit Accordion Expansion
- **File**: `frontend/src/test/subjects_documents.test.tsx` (Line 178) & `frontend/src/pages/SubjectsPage.tsx` (Lines 56–68)
- **Observed Symptom**: `SubjectsPage > renders enrolled subject cards and unit taxonomy` failed intermittently with `Unable to find an element with the text: /CPU Scheduling Algorithms/i` even after `CS401`, `Operating Systems`, and `4 Credits` appeared.
- **Root Cause**:
  - **Genuine Component Render Timing Issue in `SubjectsPage.tsx`**: `fetchSubjects()` set `subjects` and `selectedSubjectId` in render pass #1, while `expandedUnits` defaulted to `{}` and only expanded Unit 1 inside a secondary `useEffect([selectedSubjectId])` after render #1 committed. `subjects_documents.test.tsx` exited `waitFor` on render #1 (`CS401`, `Operating Systems`, `4 Credits`) and synchronously queried `CPU Scheduling Algorithms` before Unit 1 expanded on render #2.
- **Fix Implemented**:
  - Initialized `expandedUnits` immediately inside `SubjectsPage.tsx` (`fetchSubjects`) so Unit 1 of the active subject renders expanded on the very first commit (preventing UI accordion flash in production as well as test flakiness).
  - Moved the topic visibility assertions (`CPU Scheduling Algorithms`, `Deadlock Detection & Prevention`) cleanly inside `waitFor` in `subjects_documents.test.tsx`.
  - Also completed missing student/admin mock stubs (plus Exam Survival navigation verification) in `frontend/src/test/App.test.tsx`.

---

## 2. Summary of Affected Files

### Application Source Files Updated
- [client.ts](frontend/src/api/client.ts) — Drains & rejects queued concurrent token-refresh promises cleanly on failure (`onRefreshFailed`).
- [AdminDashboardPage.tsx](frontend/src/pages/AdminDashboardPage.tsx) — Removed `Phase 7`, `Phase 8`, and `Active` development/status copy from Admin monitoring headings while keeping all genuine operational metrics intact.
- [SubjectsPage.tsx](frontend/src/pages/SubjectsPage.tsx) — Eliminated first-render collapse flash for the first syllabus unit on initial fetch.

### Test Files Updated
- [phase8_assessments_viva.test.tsx](frontend/src/test/phase8_assessments_viva.test.tsx)
- [phase10_kg_survival_focus.test.tsx](frontend/src/test/phase10_kg_survival_focus.test.tsx)
- [subjects_documents.test.tsx](frontend/src/test/subjects_documents.test.tsx)
- [App.test.tsx](frontend/src/test/App.test.tsx)
