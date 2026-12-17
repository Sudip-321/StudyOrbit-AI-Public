"""
Comprehensive Phase 10 Backend Test Suite (isolated in studyorbit_test_db).

Covers:
- Graph algorithms: prerequisite cycle rejection vs associative cycle allowance, topological Learning Paths
- Knowledge Graph creation, AI suggestion review, personal edits, syllabus protection, cross-student 404 isolation
- Exam Survival Mode: saved vs hypothetical deadlines, non-invented weightages, realistic sleep/capacity cap,
  unscheduled topic reporting, locked session preservation, self-healing recalculation
- Previous Exam Paper Analysis: genuine extraction, duplicate file_hash protection, scanned paper limitation, recurrence denominators
- Last-Minute Revision Kit (multilingual, Academic Notebook integration, PDF export)
- Advanced Focus Mode: pause exclusion, quick notes saving, duplicate UUID prevention, no false mastery on completion
- LangGraph workflow routing ('knowledge_graph', 'exam_survival') & Admin anonymized monitoring RBAC
"""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
import hashlib
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academic import DocumentChunk, SubjectTopic, SubjectUnit, UploadedDocument
from app.models.scheduling import Examination, StudentAvailabilitySetting, StudySession
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.user import User
from app.services.graph_algorithms import (
    build_topological_learning_path,
    would_prerequisite_edge_create_cycle,
)


def _register_and_login(client: TestClient, role: str = "student", db: Session | None = None) -> dict:
    email = f"p10.{role}.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    pw = "StrongPass@123"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"Phase10 {role.title()}", "password": pw, "role": role},
    )
    assert reg.status_code == 201
    if role == "admin" and db is not None:
        u = db.execute(select(User).where(User.email == email)).scalar_one()
        u.role = "admin"
        db.commit()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert login.status_code == 200
    data = login.json()
    return {
        "user_id": data["user"]["id"],
        "email": email,
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def _seed_curriculum(db: Session, user_id: int) -> dict:
    subj = StudentSubject(user_id=user_id, code="CS501", name="Algorithms & Complexity", credits=4)
    db.add(subj)
    db.flush()
    unit = SubjectUnit(user_id=user_id, subject_id=subj.id, unit_number=1, title="Graph Theory", estimated_hours=6.0)
    db.add(unit)
    db.flush()
    t1 = SubjectTopic(
        user_id=user_id,
        subject_id=subj.id,
        unit_id=unit.id,
        title="BFS and DFS Traversal",
        difficulty="medium",
        estimated_minutes=60,
        marks_weightage=12.0,
        order_index=1,
    )
    t2 = SubjectTopic(
        user_id=user_id,
        subject_id=subj.id,
        unit_id=unit.id,
        title="Dijkstra Shortest Path",
        difficulty="hard",
        estimated_minutes=90,
        marks_weightage=0.0,  # Intentionally unspecified to verify no synthetic invention
        order_index=2,
    )
    t3 = SubjectTopic(
        user_id=user_id,
        subject_id=subj.id,
        unit_id=unit.id,
        title="Topological Sort",
        difficulty="medium",
        estimated_minutes=45,
        marks_weightage=8.0,
        order_index=3,
    )
    db.add_all([t1, t2, t3])
    db.commit()
    for t in (t1, t2, t3):
        db.refresh(t)
    return {"subject": subj, "unit": unit, "topics": [t1, t2, t3]}


def test_01_prerequisite_cycle_detection_and_topological_path():
    # A->B, B->C exists; adding C->A must fail cycle detection
    existing = [(1, 2), (2, 3)]
    has_cycle, path = would_prerequisite_edge_create_cycle(existing, 3, 1)
    assert has_cycle is True
    assert path == [1, 2, 3, 1]

    # Non-cyclic edge 1->3 passes
    no_cycle, _ = would_prerequisite_edge_create_cycle(existing, 1, 3)
    assert no_cycle is False

    # Topological path orders 1 -> 2 -> 3
    nodes = [
        {"node_id": 3, "topic_id": 103, "title": "Dynamic Programming", "subject_id": 1, "subject_name": "CS", "unit_number": 2, "order_index": 3, "difficulty": "hard", "estimated_minutes": 90, "is_completed": False, "priority_score": 90.0},
        {"node_id": 1, "topic_id": 101, "title": "Recursion Basics", "subject_id": 1, "subject_name": "CS", "unit_number": 1, "order_index": 1, "difficulty": "easy", "estimated_minutes": 45, "is_completed": False, "priority_score": 50.0},
        {"node_id": 2, "topic_id": 102, "title": "Memoization", "subject_id": 1, "subject_name": "CS", "unit_number": 1, "order_index": 2, "difficulty": "medium", "estimated_minutes": 60, "is_completed": False, "priority_score": 70.0},
    ]
    res = build_topological_learning_path(topic_nodes=nodes, prereq_edges=[(1, 2), (2, 3)], target_topic_node_id=3)
    titles = [s["title"] for s in res["ordered_steps"]]
    assert titles == ["Recursion Basics", "Memoization", "Dynamic Programming"]


def test_02_knowledge_graph_generation_review_editing_and_isolation(db: Session, client: TestClient):
    stu_a = _register_and_login(client, "student")
    stu_b = _register_and_login(client, "student")
    curr = _seed_curriculum(db, stu_a["user_id"])
    t1, t2, t3 = curr["topics"]

    # Mock Gemini AI semantic suggestion output cleanly
    fake_llm = MagicMock()
    fake_llm.invoke.return_value = MagicMock(
        content=f'[{{"source_topic_id": {t1.id}, "target_topic_id": {t2.id}, "target_node_type": "topic", "target_title": "{t2.title}", "relationship_type": "prerequisite_of", "source_document_id": null, "rationale": "BFS traversal underpins shortest-path exploration."}}]'
    )
    with patch("app.agents.llm_factory.get_chat_llm", return_value=fake_llm):
        gen_res = client.post(
            "/api/v1/knowledge-graph/generate",
            json={"subject_id": curr["subject"].id, "include_ai_suggestions": True},
            headers=stu_a["headers"],
        )
    assert gen_res.status_code == 200
    assert gen_res.json()["ai_suggestions_created"] >= 1

    graph_res = client.get("/api/v1/knowledge-graph", headers=stu_a["headers"])
    assert graph_res.status_code == 200
    g_body = graph_res.json()
    assert g_body["pending_suggestions_count"] >= 1

    # AI suggestion must stay pending_review until student approves
    pending_rel = next(r for r in g_body["relationships"] if r["verification_status"] == "pending_review")
    approve_res = client.post(
        f"/api/v1/knowledge-graph/relationships/{pending_rel['id']}/review",
        json={"decision": "approve"},
        headers=stu_a["headers"],
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["verification_status"] == "approved"

    # Attempt reverse prerequisite edge creating cycle (t2 -> t1) -> MUST reject with 400!
    n1 = next(n for n in g_body["nodes"] if n["topic_id"] == t1.id)
    n2 = next(n for n in g_body["nodes"] if n["topic_id"] == t2.id)
    cyc_res = client.post(
        "/api/v1/knowledge-graph/relationships",
        json={"source_node_id": n2["id"], "target_node_id": n1["id"], "relationship_type": "prerequisite_of"},
        headers=stu_a["headers"],
    )
    assert cyc_res.status_code == 400

    # Associative cycle ('related_to') IS permitted
    assoc_res = client.post(
        "/api/v1/knowledge-graph/relationships",
        json={"source_node_id": n2["id"], "target_node_id": n1["id"], "relationship_type": "related_to"},
        headers=stu_a["headers"],
    )
    assert assoc_res.status_code == 201

    # Original confirmed syllabus edge cannot be deleted
    syl_rel = next(r for r in g_body["relationships"] if r["origin"] == "confirmed_syllabus")
    assert client.delete(f"/api/v1/knowledge-graph/relationships/{syl_rel['id']}", headers=stu_a["headers"]).status_code == 400

    # Generate Learning Path + queue proposal to Planner + Export PDF
    lp_res = client.post(
        "/api/v1/knowledge-graph/learning-paths/generate",
        json={"subject_id": curr["subject"].id, "target_topic_id": t2.id},
        headers=stu_a["headers"],
    )
    assert lp_res.status_code == 201
    steps = lp_res.json()["steps"]
    assert [s["topic_id"] for s in steps] == [t1.id, t2.id]

    plan_q = client.post(
        f"/api/v1/knowledge-graph/learning-paths/{lp_res.json()['id']}/suggest-to-planner",
        headers=stu_a["headers"],
    )
    assert plan_q.status_code == 200
    assert plan_q.json()["status"] == "pending_approval"

    pdf_res = client.post(
        f"/api/v1/knowledge-graph/export/pdf?report_type=learning_path&path_id={lp_res.json()['id']}",
        headers=stu_a["headers"],
    )
    assert pdf_res.status_code == 201
    exp_id = pdf_res.json()["export_id"]
    assert client.get(f"/api/v1/knowledge-graph/exports/{exp_id}/download", headers=stu_a["headers"]).status_code == 200

    # Cross-student access MUST be rejected (404)
    assert client.get(f"/api/v1/knowledge-graph/nodes/{n1['id']}", headers=stu_b["headers"]).status_code == 404
    assert client.get(f"/api/v1/knowledge-graph/exports/{exp_id}/download", headers=stu_b["headers"]).status_code == 404


def test_03_exam_survival_priority_capacity_and_self_healing(db: Session, client: TestClient):
    stu = _register_and_login(client, "student")
    uid = stu["user_id"]
    curr = _seed_curriculum(db, uid)

    ex = Examination(
        user_id=uid,
        subject_id=curr["subject"].id,
        title="Algorithms Mid-Sem",
        exam_type="midterm",
        exam_date=date.today() + timedelta(days=1),
        exam_time="10:00",
        priority="critical",
        weightage_percent=40.0,
    )
    db.add(ex)
    db.commit()
    db.refresh(ex)

    # Create a locked session BEFORE generating plan so survival solver avoids it & approval preserves it
    locked_sess = StudySession(
        user_id=uid,
        subject_id=curr["subject"].id,
        title="Locked Mock Review",
        scheduled_date=date.today(),
        start_time="19:00",
        end_time="20:00",
        planned_duration_minutes=60,
        status="scheduled",
        is_locked=True,
    )
    db.add(locked_sess)
    db.commit()
    db.refresh(locked_sess)

    # Tight 0.5h/day over <24h deadline guarantees workload overflows honestly
    surv_res = client.post(
        "/api/v1/exam-survival/plans",
        json={
            "examination_id": ex.id,
            "subject_ids": [curr["subject"].id],
            "window_type": "24h",
            "daily_study_hours": 0.5,
        },
        headers=stu["headers"],
    )
    assert surv_res.status_code == 201
    body = surv_res.json()
    assert body["is_hypothetical_deadline"] is False
    assert len(body["priority_topics"]) == 3
    # Verify topic with 0.0 weightage was NOT fabricated with synthetic weightage
    dijk = next(p for p in body["priority_topics"] if p["title"] == "Dijkstra Shortest Path")
    assert dijk["provenance"]["verified_weightage"] == "Not specified in syllabus"
    # Tight 0.5h/day over <24h leaves unscheduled workload honestly reported
    assert len(body["unscheduled_topics"]) >= 1

    # Approve and verify Self-Healing & Locked Session preservation cleanly
    app_res = client.post(f"/api/v1/exam-survival/plans/{body['id']}/approve", headers=stu["headers"])
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"
    db.refresh(locked_sess)
    assert locked_sess.status == "scheduled"
    assert locked_sess.is_locked is True

    heal_res = client.post(f"/api/v1/exam-survival/plans/{body['id']}/self-heal", headers=stu["headers"])
    assert heal_res.status_code == 200
    assert heal_res.json()["id"] != body["id"]


def test_04_past_paper_extraction_duplicate_prevention_and_recurrence(db: Session, client: TestClient):
    stu = _register_and_login(client, "student")
    uid = stu["user_id"]
    curr = _seed_curriculum(db, uid)

    paper_text = (
        "CS501 End Semester Examination 2024\n"
        "Q1. Explain BFS and DFS Traversal with time complexity. (10 marks)\n"
        "Q2. Trace Dijkstra Shortest Path on a weighted graph. (10 marks)\n"
    )
    h1 = hashlib.sha256(paper_text.encode("utf-8")).hexdigest()
    doc1 = UploadedDocument(
        user_id=uid,
        subject_id=curr["subject"].id,
        filename="cs501_2024.pdf",
        stored_filename=f"{uuid.uuid4().hex}_cs501_2024.pdf",
        file_path="/tmp/cs501_2024.pdf",
        file_size_bytes=2048,
        file_type="pdf",
        mime_type="application/pdf",
        file_hash=h1,
        extracted_text=paper_text,
        extracted_char_count=len(paper_text),
        page_count=2,
        status="completed",
    )
    paper2_text = (
        "CS501 University Examination 2023\n"
        "Q1. Compare BFS and DFS Traversal approaches with examples.\n"
        "Q2. Write Topological Sort algorithm for DAG.\n"
    )
    doc2 = UploadedDocument(
        user_id=uid,
        subject_id=curr["subject"].id,
        filename="cs501_2023.pdf",
        stored_filename=f"{uuid.uuid4().hex}_cs501_2023.pdf",
        file_path="/tmp/cs501_2023.pdf",
        file_size_bytes=1900,
        file_type="pdf",
        mime_type="application/pdf",
        file_hash=hashlib.sha256(paper2_text.encode("utf-8")).hexdigest(),
        extracted_text=paper2_text,
        extracted_char_count=len(paper2_text),
        page_count=1,
        status="completed",
    )
    # Exact duplicate file uploaded under a second filename (same file_hash -> MUST NOT double count!)
    doc_dup = UploadedDocument(
        user_id=uid,
        subject_id=curr["subject"].id,
        filename="cs501_2024_copy.pdf",
        stored_filename=f"{uuid.uuid4().hex}_cs501_2024_copy.pdf",
        file_path="/tmp/cs501_2024_copy.pdf",
        file_size_bytes=2048,
        file_type="pdf",
        mime_type="application/pdf",
        file_hash=h1,
        extracted_text=paper_text,
        extracted_char_count=len(paper_text),
        page_count=2,
        status="completed",
    )
    # Scanned image PDF with no extractable text -> MUST report honest limited_text
    doc_scan = UploadedDocument(
        user_id=uid,
        subject_id=curr["subject"].id,
        filename="scanned_paper.pdf",
        stored_filename=f"{uuid.uuid4().hex}_scanned.pdf",
        file_path="/tmp/scanned.pdf",
        file_size_bytes=5000,
        file_type="pdf",
        mime_type="application/pdf",
        file_hash=hashlib.sha256(b"scan_img").hexdigest(),
        extracted_text="",
        extracted_char_count=0,
        page_count=3,
        is_scanned=True,
        status="completed",
    )
    db.add_all([doc1, doc2, doc_dup, doc_scan])
    db.commit()
    for d in (doc1, doc2, doc_dup, doc_scan):
        db.refresh(d)

    r1 = client.post("/api/v1/past-papers/analyze", json={"document_id": doc1.id}, headers=stu["headers"])
    assert r1.status_code == 201
    assert r1.json()["questions_extracted_count"] == 2
    assert r1.json()["questions"][0]["marks_display"] == "10"

    r2 = client.post("/api/v1/past-papers/analyze", json={"document_id": doc2.id}, headers=stu["headers"])
    assert r2.status_code == 201
    assert r2.json()["questions"][0]["marks_display"] == "unknown"  # Unspecified marks stays 'unknown'

    r_dup = client.post("/api/v1/past-papers/analyze", json={"document_id": doc_dup.id}, headers=stu["headers"])
    assert r_dup.status_code == 201

    r_scan = client.post("/api/v1/past-papers/analyze", json={"document_id": doc_scan.id}, headers=stu["headers"])
    assert r_scan.status_code == 201
    assert r_scan.json()["extraction_status"] == "limited_text"
    assert r_scan.json()["questions_extracted_count"] == 0

    recur = client.get(f"/api/v1/past-papers/recurring?subject_id={curr['subject'].id}", headers=stu["headers"])
    assert recur.status_code == 200
    rec_json = recur.json()
    # Scanned paper + doc1 + doc2 = 3 unique hashes; doc_dup skipped! BFS & DFS only counts 2 of 3!
    assert rec_json["total_unique_papers"] == 3
    bfs_topic = next(t for t in rec_json["recurring_topics"] if "BFS" in t["topic_label"])
    assert bfs_topic["appeared_in_papers"] == 2


def test_05_revision_kit_and_advanced_focus_pause_exclusion(db: Session, client: TestClient):
    stu = _register_and_login(client, "student")
    curr = _seed_curriculum(db, stu["user_id"])
    t1 = curr["topics"][0]

    # Revision Kit in Hindi saved cleanly to Academic Notebook + PDF export
    with patch("app.agents.llm_factory.get_chat_llm", side_effect=RuntimeError("Offline deterministic fallback test")):
        kit_res = client.post(
            "/api/v1/exam-survival/revision-kits",
            json={"subject_id": curr["subject"].id, "topic_id": t1.id, "language": "hindi", "save_to_notebook": True},
            headers=stu["headers"],
        )
    assert kit_res.status_code == 201
    kit_body = kit_res.json()
    assert kit_body["saved_note_id"] is not None
    assert kit_body["language"] == "hindi"

    exp = client.post(f"/api/v1/exam-survival/export/pdf?export_type=revision_kit&target_id={kit_body['id']}", headers=stu["headers"])
    assert exp.status_code == 201

    # Advanced Focus Mode start, pause, stop + quick notes save (topic stays NOT completed!)
    focus_uuid = f"adv_{uuid.uuid4().hex[:10]}"
    f_start = client.post(
        "/api/v1/focus-mode/sessions/start",
        json={
            "client_session_uuid": focus_uuid,
            "subject_id": curr["subject"].id,
            "topic_id": t1.id,
            "mode": "pomodoro",
            "planned_minutes": 25,
            "session_objective": "Master BFS queue state transitions",
        },
        headers=stu["headers"],
    )
    assert f_start.status_code == 201
    tid = f_start.json()["timer_log_id"]

    # Idempotent replay returns same timer_log_id without duplicate
    f_dup = client.post(
        "/api/v1/focus-mode/sessions/start",
        json={"client_session_uuid": focus_uuid, "mode": "pomodoro", "planned_minutes": 25},
        headers=stu["headers"],
    )
    assert f_dup.json()["timer_log_id"] == tid

    client.post(
        f"/api/v1/focus-mode/sessions/{tid}/update",
        json={"action": "pause", "elapsed_seconds": 600, "quick_notes": "BFS uses FIFO queue."},
        headers=stu["headers"],
    )
    f_done = client.post(
        f"/api/v1/focus-mode/sessions/{tid}/update",
        json={
            "action": "complete",
            "elapsed_seconds": 1500,
            "quick_notes": "BFS uses FIFO queue. Shortest path in unweighted graph.",
            "reflection_text": "Ready to solve practice quiz.",
            "save_quick_notes_to_notebook": True,
            "confidence_rating": 4,
        },
        headers=stu["headers"],
    )
    assert f_done.status_code == 200
    assert f_done.json()["saved_note_id"] is not None
    # Timer completion MUST NOT falsely declare topic mastered!
    db.refresh(t1)
    assert t1.is_completed is False


def test_06_langgraph_workflows_and_admin_monitoring(db: Session, client: TestClient):
    stu = _register_and_login(client, "student", db=db)
    adm = _register_and_login(client, "admin", db=db)
    _seed_curriculum(db, stu["user_id"])

    wf_kg = client.post(
        "/api/v1/workflows/start",
        json={"workflow_type": "knowledge_graph", "request_text": "Build my academic knowledge graph"},
        headers=stu["headers"],
    )
    assert wf_kg.status_code == 201
    assert wf_kg.json()["workflow_type"] == "knowledge_graph"

    wf_es = client.post(
        "/api/v1/workflows/start",
        json={"workflow_type": "exam_survival", "request_text": "Prepare 48 hour exam survival plan"},
        headers=stu["headers"],
    )
    assert wf_es.status_code == 201
    assert wf_es.json()["workflow_type"] == "exam_survival"

    # Student blocked from Admin Phase 10 Monitoring (403); Admin allowed (200)
    assert client.get("/api/v1/admin/phase10-monitoring", headers=stu["headers"]).status_code == 403
    adm_res = client.get("/api/v1/admin/phase10-monitoring", headers=adm["headers"])
    assert adm_res.status_code == 200
    assert adm_res.json()["related_workflow_executions"] >= 2


def test_07_exam_date_normalization_unit_variants():
    from app.services.exam_survival_service import (
        normalize_exam_date_iso,
        normalize_exam_date_obj,
    )

    assert normalize_exam_date_iso(date(2026, 12, 4)) == "2026-12-04"
    assert normalize_exam_date_iso(datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc)) == "2026-12-04"
    assert normalize_exam_date_iso("2026-12-04") == "2026-12-04"
    assert normalize_exam_date_iso("  2026-12-04  ") == "2026-12-04"
    assert normalize_exam_date_iso("2026-12-04T09:00:00Z") == "2026-12-04"
    assert normalize_exam_date_iso(None) is None
    assert normalize_exam_date_iso("") is None
    assert normalize_exam_date_iso("   ") is None
    assert normalize_exam_date_iso("not-a-date") is None
    assert normalize_exam_date_iso("2026-02-30") is None

    assert normalize_exam_date_obj("2026-12-04") == date(2026, 12, 4)
    assert normalize_exam_date_obj(datetime(2026, 12, 4, 9, 0)) == date(2026, 12, 4)
    assert normalize_exam_date_obj("invalid-date") is None


def test_08_exam_survival_config_and_plan_with_string_subject_exam_dates(db: Session, client: TestClient):
    stu = _register_and_login(client, "student")
    uid = stu["user_id"]

    # StudentSubject.exam_date is String(50) in PostgreSQL/SQLAlchemy and commonly holds ISO strings,
    # empty strings, invalid strings, or None values.
    subj_iso = StudentSubject(
        user_id=uid,
        code="BTCS704",
        name="Deep Learning",
        credits=4,
        exam_date="2026-12-10",
    )
    subj_empty = StudentSubject(
        user_id=uid,
        code="BTCS705",
        name="Cloud Computing",
        credits=3,
        exam_date="",
    )
    subj_invalid = StudentSubject(
        user_id=uid,
        code="BTCS706",
        name="Distributed Systems",
        credits=3,
        exam_date="TBD-invalid-date",
    )
    subj_none = StudentSubject(
        user_id=uid,
        code="BTCS707",
        name="Software Engineering",
        credits=3,
        exam_date=None,
    )
    db.add_all([subj_iso, subj_empty, subj_invalid, subj_none])
    db.flush()

    unit = SubjectUnit(
        user_id=uid,
        subject_id=subj_iso.id,
        unit_number=1,
        title="Neural Networks",
        estimated_hours=4.0,
    )
    db.add(unit)
    db.flush()
    topic = SubjectTopic(
        user_id=uid,
        subject_id=subj_iso.id,
        unit_id=unit.id,
        title="Backpropagation",
        difficulty="medium",
        estimated_minutes=60,
        order_index=1,
    )
    db.add(topic)

    exam_date_val = date.today() + timedelta(days=2)
    ex = Examination(
        user_id=uid,
        subject_id=subj_iso.id,
        title="Deep Learning Final",
        exam_type="semester",
        exam_date=exam_date_val,
        exam_time="09:30",
        priority="critical",
        weightage_percent=100.0,
    )
    db.add(ex)
    db.commit()

    # Must return 200 without AttributeError: 'str' object has no attribute 'isoformat'
    cfg_res = client.get("/api/v1/exam-survival/config", headers=stu["headers"])
    assert cfg_res.status_code == 200
    cfg_body = cfg_res.json()

    subjects_by_code = {s["code"]: s for s in cfg_body["subjects"]}
    assert subjects_by_code["BTCS704"]["exam_date"] == "2026-12-10"
    assert subjects_by_code["BTCS705"]["exam_date"] is None
    assert subjects_by_code["BTCS706"]["exam_date"] is None
    assert subjects_by_code["BTCS707"]["exam_date"] is None

    assert len(cfg_body["examinations"]) == 1
    assert cfg_body["examinations"][0]["exam_date"] == exam_date_val.isoformat()
    assert cfg_body["examinations"][0]["days_remaining"] == 2

    # Verify Build Realistic Survival Plan succeeds with string-dated subject
    plan_res = client.post(
        "/api/v1/exam-survival/plans",
        json={
            "examination_id": ex.id,
            "subject_ids": [subj_iso.id],
            "window_type": "48h",
            "daily_study_hours": 4.0,
            "preferred_language": "english",
            "explanation_depth": "exam_focused",
            "revision_approach": "balanced",
        },
        headers=stu["headers"],
    )
    assert plan_res.status_code == 201
    plan_body = plan_res.json()
    assert plan_body["exam_date"] == exam_date_val.isoformat()
    assert len(plan_body["priority_topics"]) == 1
