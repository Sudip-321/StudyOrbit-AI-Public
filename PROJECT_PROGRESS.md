# StudyOrbit AI – Engineering Progress Summary (Public Portfolio Release)

> **Project:** StudyOrbit AI – Multi-Agent AI Study Planner  
> **Academic Attribution:** B.Tech Computer Science and Engineering — Gulzar Group of Institutions (GGI), affiliated with I.K. Gujral Punjab Technical University (IKGPTU)  
> **Note:** This summary covers verified architectural and engineering milestones through Phase 13.5, sanitized for public portfolio review without personal emails, student identifiers, private machine paths, or database record counts.

---

## Architecture & Phase Progression Overview

| Phase | Milestone | Key Deliverables |
| :---: | :--- | :--- |
| **Phase 1** | Foundation & Core Infrastructure | FastAPI application factory, Pydantic v2 settings, SQLAlchemy 2.0 + PostgreSQL connectivity, health diagnostics, React + TypeScript + Vite scaffold |
| **Phase 2 – 2.1** | SaaS Dashboard & Profile Personalization | 12-module educational workspace, Light/Dark theme system, dynamic initials avatar, customizable study preferences |
| **Phase 3 – 3.6** | PostgreSQL Auth, RBAC & Admin Governance | Argon2id password hashing, 15m JWT access + PostgreSQL-hashed refresh token rotation, CLI-only admin provisioning, student/admin RBAC separation, isolated `studyorbit_test_db` suite |
| **Phase 4** | Document Pipeline & Syllabus Intelligence | Multi-format PDF/DOCX/TXT ingestion with size/magic-byte/path-traversal guards, AI + fallback syllabus parser, interactive review modal, student-isolated PostgreSQL FTS (`tsvector` + GIN) |
| **Phase 5 – 5.1** | LangGraph Multi-Agent Orchestration | Strongly typed `StudyOrbitState` & `StateGraph` orchestrating 10 specialized agents (`Supervisor`, `Syllabus`, `Progress`, `Planner`, `Plan Validator`, `Revision`, `Tutor`, `Quiz`, `Resource`, `Exam Strategy`), Windows `truststore` REST transport, Academic Calendar systems (`Semester`, `Annual`, `Trimester`) |
| **Phase 6** | Smart Study Planner & Self-Healing Calendar | Availability windows, rest days, exam deadlines, topological prerequisite scheduling, FullCalendar views, plan versioning, conflict-free overdue rescheduling |
| **Phase 7 – 7.2** | AI Tutor Studio, Hybrid RAG & Learning Studio | Persistent multi-turn Tutor chat, 8 teaching styles, 5 source modes, KaTeX math, Mermaid diagram normalization/repair, SM-2 flashcards, PDF/Markdown exports, 8-tab Settings workspace |
| **Phase 8 – 8.3** | Assessments, Timed Mock Exams & AI Viva | 11 question types, server-enforced exam timer, active answer-key stripping, prompt-injection-guarded rubric evaluator, Question Bank drills, multi-turn AI Viva simulator, commercial UI polish |
| **Phase 9** | Digital Learning Twin & Analytics | Deterministic mastery, Ebbinghaus retention curves, consistency streaks, 5-factor exam readiness, What-If capacity simulator, date-filtered Learning Analytics |
| **Phase 10 – 10.5** | Knowledge Graph, Exam Survival & Stabilization | Prerequisite DAG visualization, topological learning paths, `24h`–`15d` Exam Survival roadmaps, previous exam paper extraction, Pomodoro/custom Focus Timer, `exam_date` normalization fix, full-width Tutor UI |
| **Phase 11 – 11.1** | Admin Console, Smart Notifications & App Shell | Database-backed 9-category timezone-aware notifications, Admin Draft->Publish->Archive announcements, immutable audit logs, fixed viewport sidebar/header with independent scrolling |
| **Phase 12 – 12.1** | Security Hardening, Performance & QA | Sliding-window rate limits (`429`), security headers, 422 secret redaction, N+1 query batching, Alembic composite indexes (`phase12_performance_indexes_001`), dynamic Mermaid chunk splitting (`-63.7%` initial JS), accessibility fixes |
| **Phase 13 – 13.5** | Security Audit, `pypdf` Migration & Release Prep | Safe `DEBUG=False` production default, `pymupdf` (`AGPL-3.0`) replaced with `pypdf` (`BSD-3-Clause`), LangGraph/LangSmith upgraded onto Trail of Bits `meteorjson` eliminating `orjson` advisories (`0` CVEs across `pip-audit` & `npm audit --omit=dev`), isolated clean-history portfolio candidate verified across `218` backend + `97` frontend automated tests |

---

## Verified Final Candidate Quality Gates (Phase 13.5)

- **Backend Automated Tests (`pytest` on isolated `studyorbit_test_db`):** `218 passed, 0 failed, 0 skipped` (covering auth, RBAC, upload security, `pypdf` extraction/edge cases, Hybrid RAG citations, all 10 AI agents, assessments, Learning Twin, Knowledge Graph, Exam Survival, notifications, and admin governance).
- **Frontend Automated Tests (`vitest`):** `18 / 18` test files, `97 passed, 0 failed, 0 skipped`.
- **TypeScript Check (`tsc -b`):** `0` errors.
- **Production Bundle Build (`npm run build`):** `4,032` modules compiled cleanly.
- **Security Dependency Audits:**
  - `pip check`: `No broken requirements found.`
  - `pip-audit` (installed candidate env, `backend/requirements.lock.txt`, and `backend/requirements.txt`): `No known vulnerabilities found` (`0` CVEs).
  - `npm audit --omit=dev`: `0 vulnerabilities`.

---

## Known Limitations & Redistribution Notes

1. **Scanned & Multi-Column PDFs:** Image-only scanned PDFs do not undergo OCR (reported honestly via `is_scanned=True` / `unavailable_scanned_pdf`); pure-Python `pypdf` may serialize complex multi-column tables differently than native C PDF engines.
2. **Single-Worker Infrastructure Assumptions:** Rate limits, RAG caches, local file uploads/exports (`backend/uploads/`, `backend/exports/`), and the 120-second notification loop target single-worker deployments unless backed by Redis, object storage, and an external worker.
3. **Portfolio Status & Licensing:** Published as an **academic portfolio project** with the open-source `LICENSE` intentionally unassigned (all rights reserved; not open-source licensed software); third-party dependency notices (`LGPL-3.0`, `MPL-2.0`, `EPL-2.0`) are preserved in `README.md`.
