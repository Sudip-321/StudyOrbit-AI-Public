# Phase 7.2 – Student Profile, Settings, AI Configuration & Security Guide

**Project:** StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)  
**Alembic Revision:** `phase72_settings_001` (Revises `phase7_tutor_rag_001`)  

---

## 1. Eight-Section Student Settings Architecture

The redesigned [SettingsPage.tsx](frontend/src/pages/SettingsPage.tsx) organizes student configuration into eight responsive sections with desktop sticky navigation, mobile selector dropdown, dirty-state tracking, clean Save gating, Cancel revert, Reset Supported Preferences, and browser/in-app unsaved-changes confirmation (`App.tsx` + `beforeunload`):

1. **Personal Profile**
   - Full name, read-only account email, editable short bio (`<= 600` chars), role indicator, honest identity verification badge (`Email Verified`, `Verification Pending`, or `Active Account` when local SMTP verification is disabled), and avatar upload/replace/remove.
   - Server validation in [avatar_storage.py](backend/app/services/avatar_storage.py) checks magic bytes (PNG/JPG/WebP), enforces a strict `5 MB` cap, rejects SVGs/malformed payloads, cleans up prior user files, and prevents path traversal (`/api/v1/profile/avatar/file/{filename}`).
   - Avatar & display name updates synchronize immediately across `AuthContext`, `TopNavbar`, `CollapsibleSidebar`, `UserAvatar`, Dashboard, and AI Tutor.

2. **Academic Preferences**
   - University/institution, degree program, major/specialization, program duration (years), academic structure (`semester`, `annual`, `trimester`, `other`), academic year, current term label, topic pacing (`foundational`, `balanced`, `rigorous`), grading scale (`gpa_4`, `cgpa_10`, `percentage`, `custom`) with server-side score bounds validation, and learning goals.
   - Updating academic preferences preserves completed onboarding (`onboarding_completed=True` cannot be accidentally reset via `PUT /api/v1/profile/`).

3. **Study Availability** ([AvailabilitySettingsPanel.tsx](frontend/src/components/settings/AvailabilitySettingsPanel.tsx))
   - Integrates directly with Phase 6 `AvailabilityService` and `SelfHealingService` via `plannerApi` + `POST /api/v1/profile/availability-sync`.
   - Manages timezone, target daily hours, preferred session & break durations, rest days, Mon–Sun deep-work matrix, recurring weekly open/commitment slots, and date exceptions/holidays.
   - Displays target vs configured free-slot capacity and detects conflicting future unlocked sessions (`SelfHealingService.find_sessions_conflicting_with_availability`) without overwriting completed or locked sessions.

4. **AI Learning Preferences**
   - Uses [ai_model_catalog_service.py](backend/app/services/ai_model_catalog_service.py) (`GET /api/v1/profile/ai-preferences-meta`) for server-controlled AI governance.
   - Shows active provider (`Google Gemini`), active runtime model (`gemini-3.1-flash-lite-preview`), live connectivity telemetry, OpenAI disabled reason when unconfigured, active RAG retrieval mode (`hybrid_fts_plus_cosine_embedding` vs `pgvector` vs `postgresql_fts_only`), and any legacy fallback notice.
   - Persists preferred language (`en`, `hi`, `ne`, `en_hi`, `en_ne`), teaching mode, answer length (`concise`/`balanced`/`detailed`), exam marks (`1..15`), source mode, diagrams, worked examples, formulas, quick revision summary, citations, and personal context toggles — automatically loaded by [AiTutorPage.tsx](frontend/src/pages/AiTutorPage.tsx) & [tutor_service.py](backend/app/services/tutor_service.py).

5. **Notifications**
   - Controls genuine in-app Phase 6 scheduling, missed session, rescheduling proposal, exam countdown, and revision alerts, while honestly marking external SMTP email digests unavailable in local dev.

6. **Account & Security** ([SecurityPrivacyPanels.tsx](frontend/src/components/settings/SecurityPrivacyPanels.tsx))
   - Authenticated `POST /api/v1/auth/change-password` verifies current Argon2id hash, rejects password reuse, updates the password hash, and revokes other refresh sessions.
   - Lists real PostgreSQL `refresh_tokens` via `GET /api/v1/auth/sessions` and revokes other sessions cleanly (`POST /api/v1/auth/sessions/revoke-others`).

7. **Appearance** ([ThemeContext.tsx](frontend/src/context/ThemeContext.tsx) & [index.html](frontend/index.html))
   - Supports `light`, `dark`, and `system` (with `matchMedia` listener + pre-paint `index.html` script to eliminate startup flash), synced across `localStorage` and `StudentProfile.theme_preference`.

8. **Privacy & Data**
   - Controls `use_personal_context_in_tutor`, `use_uploaded_documents_in_ai`, `save_tutor_history`, and `save_study_analytics`, includes an honest external LLM data disclosure, exports student-owned records (`GET /api/v1/profile/privacy/export-data`), and provides confirmation-gated conversation history deletion (`DELETE /api/v1/profile/privacy/conversations`).

---

## 2. Administrator AI Catalog Governance & Precedence Policy

Runtime resolution strictly evaluates:
1. **Administrator provider restrictions** (`PlatformSettings.enabled_ai_providers`, `ai_service_active`, server API keys).
2. **Administrator approved model catalog** (`PlatformSettings.approved_gemini_models`, defaulting to `["gemini-3.1-flash-lite-preview", "gemini-flash-lite-latest", "gemini-3-flash-preview"]`). Deprecated models (`gemini-1.5-pro`, `gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-2.5-flash`, `gemini-2.5-flash-lite`) are blocked server-side.
3. **Valid student preference** (`StudentProfile.ai_provider`, `StudentProfile.gemini_model`).
4. **Platform safe fallback default** (`PlatformSettings.ai_default_model`, migrating any legacy `gemini-1.5-pro` rows via Alembic `phase72_settings_001`).

API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `SECRET_KEY`) never leave the FastAPI backend.
