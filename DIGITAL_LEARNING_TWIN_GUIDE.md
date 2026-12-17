# StudyOrbit AI — Digital Learning Twin & Analytics User Guide

This guide explains how students and administrators use StudyOrbit AI's **Digital Learning Twin** (`#/twin`), **Learning Analytics** (`#/analytics`), and **Admin Operational Monitoring** (`#/admin`) introduced in Phase 9, alongside Windows PowerShell verification commands and an examination viva walkthrough.

---

## 1. Honest Empty-State Behavior for New Accounts

When a new student account has no recorded study sessions, quizzes, flashcards, or syllabus topics yet:
- Readiness shows **`Not enough data`** with an explicit disclaimer that preparation indicators never predict official marks.
- Memory retention shows `"Complete revision sessions and flashcard reviews to build your retention insights."` rather than showing synthetic `100%` or `0%` forgetting curves.
- Consistency streaks start at `0 days` with empty active calendar days — zero historical study data is ever invented.

---

## 2. Digital Learning Twin Workspace (`#/twin`)

Accessible from the student sidebar (**Progress and Productivity -> Digital Learning Twin**) or `Ctrl+K` Command Palette:

1. **Learning Profile Overview & Refresh**: Displays observed totals (study hours/minutes, completed quizzes/mocks, AI viva sessions, flashcard reviews, revisions completed), algorithm version (`9.0.0`), last updated timestamp, and a **Recompute Twin** button.
2. **Personalized Recommendations**: Prioritized action cards backed by explicit observed evidence (e.g., missed objective questions, due revisions, or declining retention) with direct deep links to **AI Tutor**, **Quiz & Mock Studio**, **Flashcards**, **AI Viva**, or **Suggest Study Session** (which queues a Study Planner proposal for student approval — never overwriting an approved schedule silently) plus **Complete** / **Dismiss** controls.
3. **Subject -> Unit -> Topic Mastery Map**: Cascading drilldown separating **Observed Metrics** (`completed_study_minutes`, objective accuracy, flashcard recall, viva score) from **Calculated Indicators** (`estimated_mastery_percent`, `evidence_confidence_level`, `strength_gap_label`) and clickable supporting evidence counts.
4. **Memory Retention & Revision Window**: Per-topic $R(t) = e^{-t / S}$ stability days, estimated current retention, and suggested next spaced revision date with direct Flashcard / Revision Studio links.
5. **Exam Readiness & Workload Feasibility**: 5-factor breakdown (`Syllabus Coverage`, `Assessment Performance`, `Revision Preparation`, `Available Preparation Time`, `Workload Feasibility`) paired with 7-day demand vs. available study capacity.
6. **What-If Academic Workload Simulator**: Isolated sandbox allowing students to adjust hypothetical daily hours, weekly revision minutes, extra subject hours, or a hypothetical exam date. Results display **`Hypothetical simulation — schedule unchanged`**; only an explicit click on **Apply Daily Hours to My Profile** updates availability settings.
7. **Historical Snapshots & Optional AI Summary**: Chronological timeline recorded only on meaningful changes (`study_session_completed`, `assessment_completed`, etc.), plus an on-demand **AI Coaching Explanation** strictly gated by the student's privacy controls.
8. **A4 PDF Export**: Downloads a clean student-owned PDF Digital Learning Twin summary (`comprehensive`, `subject`, `assessment`, `revision`, or `readiness`).

---

## 3. Upgraded Learning Analytics (`#/analytics`)

- **Date-Range Filtering & Timezone Clarity**: Switch between **Today**, **Last 7 Days**, **Last 30 Days**, **Academic Term**, and **Custom Range**, labeled with the student's configured local timezone.
- **Four Strictly Separated Performance Lenses**:
  1. **Objective Assessments** (Quiz & Mock averages computed deterministically)
  2. **AI Viva Practice** (marked **AI-Estimated Practice Evaluation**)
  3. **Flashcard SM-2 Recall**
  4. **Self-Reported Confidence** (never blended into objective grades)
- **Visualizations**: Daily Planned vs. Recorded Study Minutes, Subject Study Distribution, Assessment Accuracy Trend, Syllabus Coverage by Subject, Topic Learning State Breakdown, Flashcard & Revision Progress, and a **30-Day Study Consistency Calendar** showing active days vs. protected planned rest days.

---

## 4. Privacy & Student Ownership Controls

- Every `/api/v1/learning-twin/*` request resolves `current_user.id` strictly from the authenticated JWT token — client-supplied user IDs are ignored.
- Under **Settings -> Privacy & Data / AI Learning Preferences**, toggling off **Personalization** or **AI Insights** disables optional Gemini narrative generation (`403` / disabled notice when requested) while continuing deterministic self-tracking cleanly.
- Administrators viewing **AI System Monitoring -> Aggregate Learning Twin & Analytics Operations** see strictly anonymized platform counts (`total_learning_events`, `total_student_twins`, `job_runs_completed`, average calculation latency) with zero access to individual student profiles or chat text.

---

## 5. Windows PowerShell Startup & Verification Commands

### Backend Development Server
```powershell
cd "./"
.\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
$env:PYTHONPATH = "./backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Frontend Development Server
```powershell
cd "./frontend"
npm run dev
```

### Automated Test & Audit Verification
```powershell
cd "./"
.\.venv\Scripts\python.exe -m pytest backend\tests -q -o log_cli=false
cd "./frontend"
npx vitest run
npm run build
npm audit --omit=dev
```

---

## 6. Manual Acceptance Checklist & Viva Walkthrough Script

### 16-Point Acceptance Checklist
1. [ ] Log in as student; confirm `#/twin` loads with zero console errors and no Phase/debug badges.
2. [ ] Verify empty-account state displays `Not enough data` instead of fake `100%` scores or fake 7-day streaks.
3. [ ] Verify a topic with logged study time only (`0` quizzes/flashcards) shows `Learning` / `Insufficient evidence` and `None` mastery.
4. [ ] Attempt `1` single quiz question; confirm topic does **not** become `Strong Performance`.
5. [ ] Complete multi-source practice (`>= 5` questions across quizzes/flashcards); verify confidence upgrades and mastery appears.
6. [ ] Verify AI Viva score renders separately from Objective Quiz accuracy on `#/analytics`.
7. [ ] Switch `#/analytics` across `Today`, `Last 7 Days`, `Last 30 Days`, `Academic Term`, and `Custom Range`.
8. [ ] Check configured timezone and planned rest day bridging on the 30-day streak calendar.
9. [ ] Click **AI Tutor** / **Quiz Practice** / **Suggest Study Session** from a Twin recommendation card; confirm proposal awaits approval in Planner.
10. [ ] Run a **What-If** capacity simulation; verify live schedule remains unchanged until **Apply** is clicked.
11. [ ] Export and open a Phase 9 A4 PDF report; confirm student-only download ownership (`404` on foreign export IDs).
12. [ ] Toggle AI Insights / Personalization privacy off in Settings and verify Gemini narrative is blocked cleanly.
13. [ ] Switch Theme between Light Mode and Dark Mode across `#/twin` and `#/analytics`.
14. [ ] Test responsive desktop and narrow/mobile viewport layouts with zero overlapping charts.
15. [ ] Log in as student and confirm `#/admin` and `/api/v1/admin/learning-twin-monitoring` return `403`.
16. [ ] Log in as admin and verify aggregate Learning Twin operational metrics contain zero student PII.

### 3-Minute Viva Demonstration Script
1. **Start at `#/dashboard`**: Point out the live `Digital Learning Twin Highlights` card summarizing readiness, current streak, and active recommendations.
2. **Navigate to `#/twin`**: Show the clean split between **Observed Evidence** and **Deterministic Estimates**, open a Subject -> Unit -> Topic drilldown to display its evidence confidence reason and $R(t) = e^{-t/S}$ retention forecast, then run a **What-If** daily hours adjustment without altering the approved schedule.
3. **Switch to `#/analytics` & Download PDF**: Toggle `Last 7 Days` -> `Last 30 Days`, highlight separated Objective Quiz vs. AI Viva vs. Self-Confidence metrics, export the A4 PDF report, and briefly switch to an Admin session (`#/admin` -> `AI System Monitoring`) to demonstrate privacy-safe aggregate telemetry.
