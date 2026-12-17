# StudyOrbit AI — Academic Knowledge Graph & Intelligent Learning Path Guide

The **Academic Knowledge Graph** (`#/graph`) replaces the previous placeholder with an interactive curriculum map connecting your enrolled subjects, units, topics, personal concepts/formulas, uploaded documents, prerequisites, and live Phase 9 Digital Learning Twin evidence.

---

## 1. Visual Language & Navigation Controls

- **Node Categories**:
  - **Subject** (Indigo) -> **Unit / Chapter** (Violet) -> **Topic** (enriched with Digital Learning Twin learning state without ever fabricating percentages when evidence is insufficient) -> **Concept / Formula** (Cyan / Teal) -> **Academic Document** (Emerald).
- **Edge Provenance**:
  - **Solid Indigo Directed Arrows**: Confirmed prerequisite dependencies (`prerequisite_of`, `builds_upon`).
  - **Dashed Amber Arrows**: AI-suggested semantic connections awaiting student review (`pending_review`).
  - **Neutral Gray Lines**: Curriculum hierarchy (`contains`) and conceptual associations (`related_to`, `applies_to`, `explained_by`).
- **Interactive Controls**: Zoom In, Zoom Out, Pan (drag canvas), Fit to Screen, Reset View, Fullscreen, Search filter, Subject filter, Relationship Type filter, **Expand / Collapse** unit subtrees, progressive subgraph loading (max 75 nodes per viewport cleanly), and a full **Accessible Tree View** toggle.

---

## 2. Node Details & One-Click Study Actions

Clicking any topic node opens the right-hand **Node Details Panel**, showing:
- Curriculum description, subject & unit taxonomy, declared prerequisites, downstream topics unlocked, and related concepts.
- Linked documents from your Document Library.
- Phase 9 **Learning Evidence & Confidence** (exact quiz/flashcard/revision counts and plain-English confidence explanation).
- Direct learning shortcuts passing topic context directly to:
  - **Explain with AI Tutor**
  - **Generate Notes** / **Create Flashcards** (Learning Studio)
  - **Practice Questions** (Quiz & Mock Exams)
  - **Start Topic Viva** (AI Viva Simulator)
  - **Add Study Session** (Smart Study Planner)

---

## 3. Graph Editing, AI Suggestion Review & Cycle Protection

- **Review Tab (`Relationship Review`)**:
  - Click **Suggest Concept Links** to ask Gemini to propose semantic connections grounded solely in your confirmed topic list and retrieved document chunks.
  - Every AI suggestion starts in `pending_review` — click **Approve** or **Reject**, or **Regenerate Suggestions** to refresh pending proposals.
- **Add Connection (`+ Add Connection`)**:
  - Add personal Concept / Formula / Chapter nodes or link existing nodes.
  - Attempting to add a cyclic `prerequisite_of` or `builds_upon` link (e.g., `A -> B -> C -> A`) is automatically detected and rejected by the backend DAG validator, while cyclic `related_to` concept associations remain allowed.
  - Confirmed syllabus edges (`origin = confirmed_syllabus`) are protected from accidental deletion.

---

## 4. Intelligent Learning Paths (`Intelligent Learning Path` Tab)

1. Choose **All Enrolled Subjects** or a specific **Subject / Target Topic**.
2. Click **Generate Learning Path** to compute a deterministic topological sequence honoring prerequisites, topic difficulty, Learning Twin needs, and upcoming exam urgency.
3. Inspect each step's plain-English ordering reason, then optionally click:
   - **Suggest Study Sessions** (creates a `pending_approval` timetable draft inside Smart Study Planner without overwriting your active schedule silently).
   - **Export Path PDF** / **Export Concept Map PDF** for printable A4 reference.
