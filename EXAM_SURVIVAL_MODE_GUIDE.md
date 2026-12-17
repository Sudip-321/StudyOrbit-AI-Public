# StudyOrbit AI — Exam Survival Mode, Past Paper Analysis & Focus Workspace Guide

This guide covers **Exam Survival Mode** (`#/survival`), **Previous Examination Paper Analysis**, **Last-Minute Revision Kits**, and the **Advanced Focus Timer & Productivity Workspace** (`#/timer`).

---

## 1. Exam Survival Mode & Realistic Emergency Scheduling

Accessible from **Progress and Productivity -> Exam Survival Mode** or the Dashboard shortcut **Prepare for Exam**:

- **Saved vs. Hypothetical Deadlines**: Link any saved `Examination` record (using its real date/time and timezone countdown) OR select an emergency window (`24h`, `48h`, `3d`, `7d`, `15d`, or `custom` deadline). Hypothetical deadlines are clearly labeled so students never confuse estimates with confirmed university schedules.
- **Transparent Priority Reasons**: Topics are ranked by exam urgency, explicit curriculum weightage (`Not specified in syllabus` if omitted — never fabricated), recurring past-paper appearances, Phase 9 Digital Learning Twin practice gaps (`Needs Practice` or declining retention), and prerequisite impact. Unattempted topics are never treated as weak automatically.
- **Safe, Non-Alarming Emergency Schedules**:
  - Caps daily study intensity safely (`<= 12h/day`), inserts recovery breaks, preserves all completed and locked `StudySession` entries, and honors holidays/availability constraints.
  - When remaining workload exceeds usable study hours, unscheduled topics and remaining hours are disclosed honestly in **Unscheduled Load & Limitations**.
- **Student Approval & Self-Healing**: Generated schedules queue cleanly as `pending_review`; click **Approve Emergency Plan** to schedule blocks into Smart Study Planner, or **Recalculate (Self-Heal)** whenever availability or topic completion changes.

---

## 2. Previous Exam Paper & Recurring Question Analysis

Open the **Previous Exam Papers** tab inside **Exam Survival Mode**:
1. Choose any PDF, DOCX, or TXT paper from your Document Library, tag its classification (`University Past Paper`, `Internal Assessment`, `Model Question Paper`, `Practice Paper`), and optionally confirm year/session (`unknown` if absent — never guessed).
2. Click **Analyze Paper**: StudyOrbit extracts numbered/interrogative questions alongside page citations, marks (`unknown` if unlisted), and mapped syllabus topics. Scanned PDFs without readable text report an honest extraction limitation instead of inventing sample questions.
3. **Recurring Topics & Repeated Questions**:
   - Identical files (`SHA-256` hash match) are deduplicated automatically so duplicate uploads never inflate frequency counts.
   - Displays exact observed counts and denominators (e.g., *"Binary Trees appeared in 3 of the 3 uploaded examination paper(s)"*), single-paper advisories when `< 2` unique papers exist, and an **Export Past Paper Report PDF** action. Never promises future exam questions.

---

## 3. Last-Minute Revision Kit Studio (`English`, `Hindi`, `Nepali`)

- Generate high-priority topic summaries, definitions, KaTeX-formatted formula sheets, short/long exam answers, worked examples, Mermaid overview diagrams, AI practice questions (clearly distinguished from official past questions), viva prompts, and checklists.
- Optionally auto-save Markdown summaries into your **Academic Notebook**, or download branded A4 PDFs (**Full Kit PDF**, **Formula PDF**, **Practice Q&A PDF**, **Checklist PDF**, **Survival Plan PDF**).

---

## 4. Advanced Focus Timer & Daily Productivity (`#/timer`)

- Select an active **Study Session**, **Subject**, **Topic**, and **Session Objective**, toggle **Fullscreen Focus Mode** when desired, and jot **Quick Study Notes & Learning Reflection** (optionally saving directly into Academic Notebook on completion).
- Active study seconds strictly exclude paused intervals (`paused_total_seconds` tracked separately), recover across browser refreshes, prevent duplicate submissions via `client_session_uuid`, and **never** mark a topic mastered unless explicitly checked by the student.
- Includes zero webcam, microphone, or background application surveillance.
- Switch to **Daily Productivity** to review today's scheduled vs. recorded active minutes, due spaced revisions, upcoming exams, and recent notes in one unified workspace.

---

## 5. Windows PowerShell Startup & Verification Commands

```powershell
cd "./backend"
..\.venv\Scripts\alembic.exe upgrade head
$env:PYTHONPATH = "./backend"
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

```powershell
cd "./frontend"
npm run dev
```

---

## 6. 15-Point Manual Verification Checklist & Viva Demo Flow

1. [ ] Open `#/graph` -> confirm confirmed Subject/Unit/Topic nodes load with zero Phase labels or `Soon` badges.
2. [ ] Click a topic node -> verify prerequisites, documents, Learning Twin evidence, and **Explain with AI Tutor** pass topic context.
3. [ ] Generate an **Intelligent Learning Path** and confirm prerequisite ordering; queue to Planner as `pending_approval`.
4. [ ] Attempt a cyclic `prerequisite_of` edge -> confirm backend rejects with clear cycle diagnostic, while `related_to` cycle is permitted.
5. [ ] Open **Relationship Review** -> review pending AI suggestion (`Approve` / `Reject`) and confirm syllabus edges remain undeletable.
6. [ ] Open `#/survival` -> configure 48h window using `daily_study_hours` cap and inspect Priority Topics & Disclaimers.
7. [ ] Test tight workload overflow -> verify **Unscheduled Load** and limitations display honestly.
8. [ ] Approve emergency plan -> confirm locked study sessions remain untouched; test **Recalculate (Self-Heal)**.
9. [ ] Analyze uploaded previous exam papers -> verify extracted questions, `unknown` fallback for missing marks, and scanned PDF handling.
10. [ ] Upload a duplicate paper copy -> verify `SHA-256` deduplication prevents inflated recurring denominators.
11. [ ] Generate a Hindi or Nepali **Revision Kit**, confirm Notebook save, and download **Revision Kit PDF** + **Formula PDF**.
12. [ ] Start `#/timer`, pause for several seconds, resume, enter quick notes & reflection, stop -> verify paused duration excluded, notes saved, and topic NOT falsely marked mastered.
13. [ ] Verify cross-student `404` on `/knowledge-graph/nodes/{id}` and export downloads in isolated tests.
14. [ ] Verify student navigation excludes AI Agent Center while `#/admin` (`AI System Monitoring`) displays aggregate Phase 10 metrics only.
15. [ ] Toggle Light Mode & Dark Mode across `#/graph`, `#/survival`, and `#/timer` with responsive layout verification.

### 3-Minute Viva Demonstration Flow
1. **Academic Knowledge Graph (`#/graph`)**: Show confirmed curriculum hierarchy + Learning Twin color/evidence states, demonstrate live prerequisite cycle rejection, then generate a topologically sorted **Learning Path** and queue it cleanly for Planner review.
2. **Exam Survival & Past Papers (`#/survival`)**: Analyze uploaded past papers to show real denominator recurrence counts (`X of Y papers`), generate a conflict-free 48-hour emergency schedule reporting unscheduled topics honestly, and download a multilingual Revision Kit / Formula PDF.
3. **Focus Mode & Admin Monitoring (`#/timer` & `#/admin`)**: Run a focus block with Objective & Quick Notes saving to Academic Notebook, then inspect anonymized **Knowledge Graph, Exam Survival & Focus Operations** inside Admin AI System Monitoring.
