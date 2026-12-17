# StudyOrbit AI – Multi-Agent AI Study Planner

> **Your Intelligent Learning Companion** — An academic planning, document-grounded tutoring, assessment, and learning intelligence platform orchestrated with **LangGraph**, **FastAPI**, **PostgreSQL**, and **React + TypeScript**.

---

## 1. Project Introduction

**StudyOrbit AI** is a full-stack educational SaaS web application designed to help university and college students plan realistic study schedules, master syllabi with Retrieval-Augmented Generation (RAG) over their own lecture materials, practice quizzes, timed mock examinations, and interactive oral vivas, and prepare systematically under tight exam deadlines. It separates **Student Learning Workspaces** from a server-verified **Institutional Administrator Console** using Role-Based Access Control (RBAC).

*(Current deployment status: verified locally across all automated test suites and dependency security audits through Phase 13.5 (`218` backend tests + `97` frontend tests passing, `0` known CVEs). Not yet deployed to live cloud infrastructure; ready for controlled single-worker cloud demonstration once managed PostgreSQL, persistent object/disk storage, and production environment secrets are provisioned, while multi-worker SaaS scaling requires Redis and an external job scheduler.)*

---

## 2. Project Objectives

- Construct a deterministic, constraint-aware study scheduler integrated with AI syllabus parsing and self-healing rescheduling.
- Ground AI explanations, flashcards, notes, and practice questions in student-uploaded PDFs, DOCX, and TXT materials using PostgreSQL Full-Text Search (FTS) and vector embeddings.
- Orchestrate 10 specialized academic AI agents via a **LangGraph StateGraph** with conditional transitions and bounded validation retries.
- Enforce strict student data isolation, active exam answer-key protection, honest telemetry (`Not available` rather than fabricated metrics), and production security controls.
- Maintain responsive, accessible light/dark desktop-grade UI ergonomics across desktop, laptop, tablet, and mobile viewports.

---

## 3. Main Features

- **Adaptive Smart Study Planner & Self-Healing Calendar**: Availability windows, weekday rest days, holidays/commitments, topological prerequisite sorting, drag-and-drop FullCalendar timetable (`Daily`, `Weekly`, `Monthly`, `Agenda`), plan version history, and overdue recovery proposals.
- **Document Library & Syllabus Intelligence**: Validated PDF/DOCX/TXT ingestion (extension, size, magic-byte & path-traversal defenses), automated unit/topic/prerequisite extraction with interactive review, and FTS + embedding hybrid RAG.
- **AI Tutor Studio & Learning Studio**: Persistent multi-turn conversations, 8 pedagogic modes, 5 source grounding modes, multilingual output (English, Hindi, Nepali), KaTeX math rendering, strict-mode Mermaid academic diagrams with deterministic repair, SM-2 flashcard decks, academic notes, and Unicode PDF/Markdown exports.
- **Assessments, Timed Mock Exams & AI Viva Simulator**: 11 academic question types, server-enforced exam timers with strict active answer-key stripping, deterministic + prompt-injection-guarded rubric evaluation, multi-turn Subject & Project Viva simulator with editable browser Speech API transcripts, and Question Bank drills.
- **Digital Learning Twin, Knowledge Graph & Exam Survival Mode**: Evidence-backed mastery/confidence/readiness tracking, What-If capacity simulator, prerequisite DAG knowledge graph with topological learning paths, `24h`–`15d` Exam Survival catch-up plans, previous exam paper extraction, and Pomodoro/Custom Focus Timer.
- **Smart Notification Center & Institutional Admin Console**: 9-category timezone-aware student notifications, announcement publishing workflow, user management, AI usage/quota monitoring, database health diagnostics, platform safeguard settings, and immutable audit logs.

---

## 4. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript 5.6, Vite 6, Tailwind CSS 3.4, FullCalendar 7, Recharts 3, React Markdown, KaTeX 0.19.1, Mermaid 12.4 |
| **Backend** | Python 3.13, FastAPI 0.168+, Starlette 1.10, Uvicorn, Pydantic v2, SQLAlchemy 2.0.36, Alembic 1.14, PyJWT, Argon2 (`argon2-cffi`) |
| **Database** | PostgreSQL 15+ (`psycopg` v3 binary driver, `asyncpg`), Full-Text Search (`tsvector`), optional `pgvector` support |
| **Multi-Agent AI & Documents** | LangGraph 1.3+, LangChain Core 1.9+, Google Gemini (`gemini-3.1-flash-lite-preview` & `gemini-embedding-001`), OpenAI adapter (`langchain-openai`), `pypdf` 7.4, `python-docx`, `fpdf2` |
| **Testing & QA** | `pytest` 9.2+, `pytest-asyncio`, `pytest-timeout`, Vitest 5.1, React Testing Library, `jsdom` |

---

## 5. Multi-Agent AI Architecture

Instead of routing every academic request through a single generic prompt, StudyOrbit AI executes a **LangGraph `StateGraph`** (`backend/app/workflows/graph.py`) backed by strongly typed `StudyOrbitState` (`backend/app/workflows/state.py`):

- Each workflow invokes **only the required agents** (e.g., tutoring routes `supervisor -> resource -> tutor -> finalize`; study planning routes through `supervisor -> syllabus -> progress -> [exam_strategy] -> planner -> revision -> plan_validator`).
- **Bounded Self-Correction**: `plan_validator` inspects generated schedules against availability, daily hour caps, breaks, and prerequisite ordering, looping back to `planner` up to 2 retries on violations before finalizing cleanly.
- **Telemetry & Auditability**: Node transitions, durations, and real provider-reported token counts are persisted in PostgreSQL (`ai_workflows`, `agent_execution_records`, `ai_usage_events`).

---

## 6. Description of All 10 Specialized Agents

1. **Supervisor Agent (`supervisor_agent.py`)**: Classifies request intent and routes execution dynamically across tutoring, resource discovery, assessment, knowledge graph, or planning subgraphs.
2. **Syllabus Agent (`syllabus_agent.py`)**: Loads confirmed subject units, topics, and prerequisite relationships from PostgreSQL while distinguishing verified curriculum records from suggestions.
3. **Progress Analyzer Agent (`progress_agent.py`)**: Computes topic completion and evidence-based learning metrics from recorded study and assessment history without fabricating data for new users.
4. **Study Planner Agent (`planner_agent.py`)**: Generates balanced daily/weekly schedules honoring prerequisite dependencies, student capacity, and target exam dates.
5. **Plan Validator Agent (`plan_validator_agent.py`)**: Deterministically checks schedule overlaps, daily hour limits, locked session preservation, and prerequisite order, triggering bounded replanning when needed.
6. **Revision Agent (`revision_agent.py`)**: Schedules spaced-repetition cycles (Day 1, 3, 7, 14, 30) and active recall prompts.
7. **AI Personal Tutor Agent (`tutor_agent.py`)**: Delivers multilingual academic explanations (English, Hindi, Nepali, bilingual modes) across 8 teaching styles with strict document citations.
8. **Quiz Generator Agent (`quiz_agent.py`)**: Builds structured multi-format assessments paired with `QuestionValidator` (`question_validator.py`) and isolated answer keys.
9. **Resource Recommendation Agent (`resource_agent.py`)**: Runs student-scoped PostgreSQL FTS + hybrid vector retrieval (`rag_service.py`) to extract grounded source passages.
10. **Exam Strategy Agent (`exam_strategy_agent.py`)**: Ranks high-yield topics using exam deadlines and past-paper evidence to structure targeted revision roadmaps.

---

## 7. System Architecture Diagram

```mermaid
flowchart LR
    Client["React 18 + Vite UI (Student & Admin Portals)"] -->|HTTPS JSON / SSE| API["FastAPI v1 Router (JWT, RBAC, Security Headers, Rate Limits)"]
    API --> Services["Domain Services (Planner, Tutor, RAG, Assessments, Viva, Twin, KG, Survival)"]
    API --> Graph["LangGraph StateGraph (Supervisor & 10 Specialized Agents)"]
    Graph --> Services
    Services --> PG["PostgreSQL (Relational Models, FTS Indexes, Alembic Schema)"]
    Services --> Files["Local Document & Export Storage (uploads/, exports/)"]
    Graph --> LLM["Google Gemini / OpenAI REST Adapters (truststore SSL)"]
    Services --> LLM
```

---

## 8. Student and Administrator Modules

### Student Modules
- Authentication, Onboarding Wizard (Semester / Annual / Trimester & GPA / CGPA / Percentage), and Student Profile
- Student Dashboard, My Subjects, Document Library (PDF/DOCX/TXT ingestion & AI Syllabus Review)
- Smart Study Planner, Calendar (`Daily` / `Weekly` / `Monthly` / `Agenda`), Self-Healing Rescheduling & Revision Queue
- AI Tutor Studio, Learning Studio (Notes, Diagrams, SM-2 Flashcards, Practice Questions, PDF/MD Exports)
- Quiz & Timed Mock Exam Studio, Question Bank, and AI Viva Simulator
- Learning Analytics, Focus Timer Workspace, Digital Learning Twin, Knowledge Graph, Exam Survival Mode, Previous Paper Analysis & Revision Kits
- Notifications Center, Notification Preferences, 8-Tab Student Settings, Help & Support, About StudyOrbit AI

### Administrator Modules
- CLI-Provisioned Admin Authentication & Strict Server-Side RBAC
- Institutional Overview & Application Analytics Dashboard
- Student & User Directory Management (search, filters, pagination, status toggle with last-admin lockout protection)
- Institutional Announcements Workflow (`Draft` -> `Published` -> `Archived`)
- AI Agent Command Center, Real Provider Usage & Quota Monitoring, System Health & Alembic Telemetry, Platform Safeguard Settings, and Immutable Audit Logs

---

## 9. Installation Prerequisites

- **Python 3.13+** (`python --version`)
- **Node.js 20+ / 22+** and **npm** (`node -v`, `npm -v`)
- **PostgreSQL 15+** running locally or remotely
- **Git**

---

## 10. PostgreSQL Setup Instructions

1. Start your PostgreSQL server and create the primary application database and isolated automated test database:
   ```sql
   CREATE DATABASE studyorbit_db;
   CREATE DATABASE studyorbit_test_db;
   ```
2. Verify connectivity using your PostgreSQL user credentials configured in `.env` (keep `studyorbit_test_db` dedicated strictly to `pytest` so development/user data in `studyorbit_db` is never modified by test fixtures).

---

## 11. Environment Configuration Instructions

1. Copy the root environment template (never commit `.env` or `.env.*` files with real credentials):
   ```powershell
   Copy-Item .env.example .env
   Copy-Item frontend\.env.example frontend\.env
   ```
2. Configure `.env` with your local/target values:
   - **Database**: `POSTGRES_SERVER`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` (or `DATABASE_URL`).
   - **Security & Debug Defaults**: `SECRET_KEY` (generate a strong 32+ character key via `openssl rand -hex 32`; strictly enforced when `ENVIRONMENT=production`), `DEBUG=False` by default (`DEBUG=True` only in local `.env`), `BACKEND_CORS_ORIGINS` (explicit HTTPS origins in production), `ACCESS_TOKEN_EXPIRE_MINUTES=15`, `REFRESH_TOKEN_EXPIRE_DAYS=7`, `RATE_LIMIT_ENABLED=True`, `SECURITY_HEADERS_ENABLED=True`.
   - **AI Provider**: `AI_PROVIDER=gemini` and `GEMINI_API_KEY` (or `OPENAI_API_KEY`), keeping keys strictly on the backend.
   - **Email**: Set `EMAIL_VERIFICATION_REQUIRED=False` and `PASSWORD_RESET_ENABLED=False` for local dev without SMTP, or configure `EMAIL_PROVIDER=smtp` and valid SMTP credentials for production.
3. Configure `frontend/.env` with `VITE_API_BASE_URL` pointing to your backend `/api/v1` base URL (default: `http://127.0.0.1:8000/api/v1`).

---

## 12. Backend Startup Commands

```powershell
# 1. Create and activate Python virtual environment (workspace root)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install pinned backend dependencies (with reproducible lock constraints)
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -c backend\requirements.lock.txt

# 3. Provision an Administrator account (optional, CLI-only for security)
Set-Location backend
..\.venv\Scripts\python.exe -m app.scripts.create_admin

# 4. Start FastAPI development server
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

---

## 13. Frontend Startup Commands

```powershell
Set-Location frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **`http://127.0.0.1:5173`** in your browser.

---

## 14. Database Migration Instructions

From the `backend/` directory with PostgreSQL running:

```powershell
# Check current Alembic revision
..\.venv\Scripts\python.exe -m alembic current

# Apply all schema and performance index migrations up to head
..\.venv\Scripts\python.exe -m alembic upgrade head
```

Latest head revision: `phase12_performance_indexes_001`.

---

## 15. Automated Testing Commands

Ensure `studyorbit_test_db` exists (`backend/tests/conftest.py` forces `studyorbit_test_db` automatically and leaves `studyorbit_db` untouched). If running `pytest` without a `.env` file (such as in CI), set a dummy `GEMINI_API_KEY` environment variable in memory (e.g., `$env:GEMINI_API_KEY="dummy_ci_key"`) so key-presence tests run cleanly without real credentials:

```powershell
# Backend tests (from workspace root)
.\.venv\Scripts\python.exe -m pytest -q backend/tests

# Frontend unit & integration tests, TypeScript check, build & dependency audit
Set-Location frontend
npx vitest run
npx tsc -b
npm run build
npm audit --omit=dev
```

---

## 16. API Documentation

- **Development (`ENVIRONMENT=development` or `DEBUG=True`)**:
  - Swagger UI: `http://127.0.0.1:8000/docs`
  - ReDoc UI: `http://127.0.0.1:8000/redoc`
  - OpenAPI JSON: `http://127.0.0.1:8000/api/v1/openapi.json`
- **Production Security Lockdown**: When `ENVIRONMENT=production` and `DEBUG=False`, `/docs`, `/redoc`, and `/api/v1/openapi.json` are automatically disabled.
- **Health Endpoints**: `GET /api/v1/health`, `GET /api/v1/health/db`, `GET /api/v1/health/system`.

---

## 17. Project Directory Structure

```text
Multi AI Agent Study-Planner/
├── .env.example                    # Root backend/env configuration template (safe placeholders)
├── .gitignore                      # Excludes secrets, uploads, exports, backups, logs, caches
├── PROJECT_PROGRESS.md             # Sanitized engineering milestones summary (Phases 1–13.5)
├── PHASE_12_1_AUDIT_REPORT.md      # Comprehensive QA & pre-deployment audit report
├── README.md                       # Project documentation and setup manual
├── backend/
│   ├── alembic.ini                 # Alembic database migration configuration
│   ├── alembic/versions/           # Additive schema migrations (through Phase 12 indexes)
│   ├── pytest.ini                  # Backend Pytest configuration
│   ├── requirements.txt            # Direct Python dependencies (security-patched)
│   ├── requirements.lock.txt       # Reproducible frozen Python dependency constraints
│   ├── scripts/create_admin.py     # Admin CLI entrypoint wrapper
│   ├── app/
│   │   ├── main.py                 # FastAPI app factory, CORS, SecurityHeadersMiddleware, scheduler
│   │   ├── core/                   # config.py, security.py (JWT/Argon2), exceptions.py, logging.py
│   │   ├── db/                     # base.py, session.py (SQLAlchemy 2.0 pool & health ping)
│   │   ├── agents/                 # Supervisor + 9 domain agents, llm_factory.py, evaluators/validators
│   │   ├── workflows/              # LangGraph StateGraph (graph.py) & shared state (state.py)
│   │   ├── models/                 # SQLAlchemy ORM models (users, scheduling, learning, assessments, twin, KG, etc.)
│   │   ├── schemas/                # Pydantic v2 request/response contracts
│   │   ├── services/               # Domain services, Hybrid RAG, Gemini adapter, PDF export
│   │   ├── utils/                  # Shared formatting & Mermaid diagram normalization/repair helpers
│   │   ├── scripts/                # create_admin.py, cleanup_test_data.py & CLI diagnostics
│   │   └── api/v1/endpoints/       # Versioned REST & SSE routers (auth, planner, tutor, admin, etc.)
│   └── tests/                      # Automated backend test suite (isolated on studyorbit_test_db)
└── frontend/
    ├── .env.example                # Frontend VITE_API_BASE_URL template
    ├── package.json & lockfile     # Pinned frontend dependencies & katex overrides
    ├── vite.config.ts              # Vite build config + Rollup vendor chunk splitting
    ├── vitest.config.ts            # Vitest + jsdom config
    └── src/
        ├── App.tsx                 # Global shell, lazy route modules & role-guarded routing
        ├── index.css               # Theme tokens, scrollbars, KaTeX & FullCalendar styling
        ├── api/                    # Typed Fetch wrappers + 401 refresh + 429 handling
        ├── context/                # AuthContext, ThemeContext, ToastContext
        ├── pages/                  # Student & Administrator pages
        ├── components/             # Shared UI primitives, layout, planner, learning, admin & assessments
        ├── utils/                  # Mermaid syntax normalization/repair utilities
        └── test/                   # Automated Vitest + RTL test suites
```

---

## 18. Cloud Deployment Configuration Reference

> **Status**: Verified for **single-worker low-traffic cloud deployment** with persistent storage. Not yet deployed to live cloud infrastructure.

| Component / Setting | Exact Command / Value |
| :--- | :--- |
| **Backend Build Command** | `pip install -r backend/requirements.txt` (Python 3.13) |
| **Production Migration Command** | `alembic upgrade head` (run from `backend/` against `DATABASE_URL`) |
| **Backend Startup Command** | `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers` *(run from `backend/`)* |
| **Frontend Build Command** | `npm ci && npm run build` *(run from `frontend/` with `VITE_API_BASE_URL` set)* |
| **Frontend Output Directory** | `frontend/dist` |
| **Health Check Endpoints** | `GET /api/v1/health`, `GET /api/v1/health/db`, `GET /api/v1/health/system` |
| **Persistent Storage Paths** | Mount persistent volume to `/app/backend/uploads` (PDF/DOCX/TXT/past papers/avatars) and `/app/backend/exports` (generated PDFs/MD), or migrate to S3/R2 pre-signed storage |
| **Required Production Env Vars** | `ENVIRONMENT=production`, `DEBUG=False`, `SECRET_KEY` (32+ chars), `DATABASE_URL` (`postgresql+psycopg://...` with `?sslmode=require`), `BACKEND_CORS_ORIGINS` (explicit HTTPS origins JSON list), `GEMINI_API_KEY`, `GEMINI_MODEL`, `VITE_API_BASE_URL`, `ALLOW_UNVERIFIED_REGISTRATION_IN_PRODUCTION` (or `EMAIL_VERIFICATION_REQUIRED=True` + SMTP settings) |

---

## 19. Known Limitations

1. **Single-Worker Rate Limiting & RAG Caching**: `deps.py` sliding-window rate limits and `rag_service.py` caches use process-local memory and reset on backend restarts; a shared Redis store is needed before scaling horizontally across multiple Uvicorn/Gunicorn workers.
2. **Local Disk Persistence for Uploads & Exports**: `backend/uploads/` and `backend/exports/` write to local filesystem paths (and PDF Unicode rendering on Linux expects `NotoSansDevanagari`/`DejaVuSans` fonts); ephemeral containers lose files on restart unless backed by a persistent disk volume or object storage (S3 / Cloudflare R2).
3. **Cloud Sleep & Single-Worker Notification Scheduler**: The `asyncio` notification sync loop in `main.py` runs inside each worker process every `120s` when `ENVIRONMENT` is not `test`/`testing`; reminders do not fire while a free-tier PaaS container is asleep and would duplicate across multiple workers unless externalized to a dedicated scheduler.
4. **Ongoing CI CVE Scanning**: `backend/requirements.txt`, `backend/requirements.lock.txt`, and `frontend/package-lock.json` achieved `0` reported vulnerabilities under `pip-audit` and `npm audit --omit=dev` in Phase 13.5; automated CI scans remain recommended on future dependency updates.
5. **Scanned & Complex Multi-Column PDFs**: Pure-Python `pypdf` extracts standard digital academic PDFs and Unicode formulas cleanly, while image-only scanned PDFs do not perform OCR (reported explicitly as unavailable) and dense multi-column tables may serialize reading order differently than native C PDF engines.
6. **Mermaid Chunk Weight & LAN Mobile Testing**: `mermaid` (`~5.2 MB`) is lazy-loaded dynamically only when rendering diagrams; physical mobile LAN testing was deferred locally due to host network restrictions.

---

## 20. Future Scope

- Cloud deployment with managed PostgreSQL (TLS + automated daily backups), persistent object storage, and Redis-backed rate limiting/caching.
- Live SMTP provider integration for email verification & password resets in production.
- Automated GitHub Actions CI/CD running `pytest`, `vitest`, `tsc -b`, `npm audit --omit=dev`, and `pip-audit`.
- Optional `pgvector` extension activation for large-scale vector similarity search.

---

## 21. Developer & Academic Attribution

- **Developer**: Sudip Kumar Yadav
- **Role**: Full Stack & AI Application Developer
- **GitHub**: https://github.com/Sudip-321
- **LinkedIn**: https://www.linkedin.com/in/sudip-kumar-yadav-ab5163277/
- **Degree**: B.Tech Computer Science and Engineering
- **Institute**: Gulzar Group of Institutions (GGI)
- **Affiliated University**: I.K. Gujral Punjab Technical University (IKGPTU)
- **Location**: Khanna, Ludhiana, Punjab, India
- **Academic Session**: 2026-2027

### Technical Contributions
Independently engineered and verified end-to-end across all system layers:
- Full-stack application development
- Multi-agent AI architecture
- LangGraph orchestration
- RAG implementation
- Database integration
- API development
- UI/UX development
- Security remediation
- Automated testing
- Deployment preparation

---

## 22. Academic Portfolio Status, Copyright & Third-Party Licensing Notices

- **Portfolio & Copyright Notice**: This repository is published as an **academic portfolio project** showcasing independent engineering work (all rights reserved by the author, Sudip Kumar Yadav). **No open-source `LICENSE` has been assigned**, and this codebase is **not open-source licensed software** (`frontend/package.json` remains `"private": true`). Permission to view the source code for academic evaluation and technical portfolio review does not grant third-party redistribution or commercial reuse rights.
- **Third-Party Dependency & Compliance Notices**:
  - Core application frameworks and utilities (`React`, `FastAPI`, `Pydantic`, `SQLAlchemy`, `Alembic`, `LangGraph`, `LangChain`, `pypdf`) are used under permissive licenses (`MIT`, `BSD-3-Clause`, `Apache-2.0`, `ISC`, `0BSD`, `Unlicense`).
  - No `AGPL-3.0` PDF parser (`pymupdf`) remains in the application (`replaced with pypdf BSD-3-Clause`).
  - Weak-copyleft / dual-licensed third-party packages remain declared in manifests (standard source-manifest reference only; no compiled bundles or third-party binaries are redistributed inside this source repository):
    - `fpdf2` (`2.9.0`) and `psycopg` (`3.2.3`) — `LGPL-3.0`.
    - `meteorjson` (`3.13.0`, via `langgraph-sdk` / `langsmith`) — `MPL-2.0 AND (Apache-2.0 OR MIT)`.
    - `elkjs` (`0.12.2`, via `mermaid`) — `EPL-2.0 OR GPL-3.0-or-later`; `dompurify` (`3.5.0`, via `mermaid`) — `MPL-2.0 OR Apache-2.0`.
    - Downstream binary/bundle redistribution or hosted deployment must retain applicable third-party copyright notices and satisfy upstream `LGPL-3.0` / `MPL-2.0` / `EPL-2.0` terms.
