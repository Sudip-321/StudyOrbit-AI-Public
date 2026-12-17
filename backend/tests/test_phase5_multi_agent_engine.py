"""
Automated Test Suite for Phase 5: Real Multi-Agent AI Engine and Intelligent Agent Orchestration.
Guarantees database isolation in studyorbit_test_db, mocks LLM external calls,
tests all 10 specialized agents, 3 collaborative workflows, state persistence,
cross-student isolation, and administrative telemetry.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agents.supervisor_agent import supervisor_agent
from app.agents.syllabus_agent import syllabus_agent
from app.agents.planner_agent import study_planner_agent
from app.agents.plan_validator_agent import plan_validator_agent
from app.agents.tutor_agent import tutor_agent
from app.agents.quiz_agent import quiz_agent
from app.agents.progress_agent import progress_agent
from app.agents.revision_agent import revision_agent
from app.agents.resource_agent import resource_agent
from app.agents.exam_strategy_agent import exam_strategy_agent
from app.agents.llm_factory import get_chat_llm
from app.models.academic import SubjectUnit, SubjectTopic, TopicPrerequisite, UploadedDocument, DocumentChunk
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.workflow import AIWorkflow, AgentExecutionRecord, WorkflowCheckpoint
from app.models.user import User
from app.workflows.graph import compiled_workflow_graph
from app.workflows.state import StudyOrbitState


# ==============================================================================
# Test Fixtures & Utilities
# ==============================================================================

@pytest.fixture(autouse=True)
def mock_llm_for_tests():
    """Mocks LLM calls in automated tests to prevent external API calls and rate limits."""
    with patch("app.agents.tutor_agent.get_chat_llm") as mock_tutor_llm:
        mock_inst = MagicMock()
        mock_inst.invoke.return_value = MagicMock(
            content=(
                "### Academic Concept Overview\n\n"
                "Deadlock is a state in concurrent systems where multiple processes are blocked waiting for resources held by each other."
            )
        )
        mock_tutor_llm.return_value = mock_inst
        yield


@pytest.fixture
def student_auth(client: TestClient, db: Session):
    """Registers and authenticates a genuine student for test isolation."""
    email = f"student_phase5_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "StudentPhase5Pass123!"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase5 Test Student", "password": pwd},
    )
    assert reg_resp.status_code == 201
    token = reg_resp.json()["access_token"]

    user = db.query(User).filter(User.email == email).first()
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "user_id": user.id,
        "email": email,
    }


@pytest.fixture
def student_b_auth(client: TestClient, db: Session):
    """Second student to test cross-student isolation."""
    email = f"student_b_phase5_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "StudentBPhase5Pass123!"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase5 Student B", "password": pwd},
    )
    assert reg_resp.status_code == 201
    token = reg_resp.json()["access_token"]

    user = db.query(User).filter(User.email == email).first()
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "user_id": user.id,
        "email": email,
    }


@pytest.fixture
def admin_auth(client: TestClient, db: Session):
    """Provisions a test administrator."""
    from app.services.auth_service import hash_password

    email = f"admin_phase5_{uuid.uuid4().hex[:8]}@studyorbit.ai"
    pwd = "AdminPhase5Pass123!"
    admin_user = User(
        email=email,
        full_name="Phase5 Admin",
        hashed_password=hash_password(pwd),
        role="admin",
        is_active=True,
        is_email_verified=True,
    )
    db.add(admin_user)
    db.commit()

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": pwd},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "user_id": admin_user.id,
    }


@pytest.fixture
def populated_academic_data(db: Session, student_auth):
    """Seeds structured subjects, units, topics, and document chunks for the test student."""
    user_id = student_auth["user_id"]

    subject = StudentSubject(
        user_id=user_id,
        name="Operating Systems",
        code=f"CS{uuid.uuid4().hex[:4].upper()}",
        difficulty="hard",
        priority="high",
        syllabus_status="confirmed",
    )
    db.add(subject)
    db.flush()

    unit1 = SubjectUnit(
        subject_id=subject.id,
        user_id=user_id,
        unit_number=1,
        title="Process Management & Concurrency",
        estimated_hours=8.0,
    )
    db.add(unit1)
    db.flush()

    topic1 = SubjectTopic(
        unit_id=unit1.id,
        subject_id=subject.id,
        user_id=user_id,
        title="CPU Scheduling Algorithms",
        estimated_minutes=60,
        difficulty="medium",
        is_completed=True,
        marks_weightage=12.0,
    )
    topic2 = SubjectTopic(
        unit_id=unit1.id,
        subject_id=subject.id,
        user_id=user_id,
        title="Synchronization Primitives & Mutexes",
        estimated_minutes=90,
        difficulty="hard",
        is_completed=False,
        marks_weightage=15.0,
    )
    db.add_all([topic1, topic2])
    db.flush()

    # Topic 2 requires Topic 1
    prereq = TopicPrerequisite(
        topic_id=topic2.id,
        prerequisite_topic_id=topic1.id,
        user_id=user_id,
    )
    db.add(prereq)

    # Add a document chunk for FTS RAG testing
    unique_file = f"os_notes_{uuid.uuid4().hex[:8]}.pdf"
    doc = UploadedDocument(
        user_id=user_id,
        subject_id=subject.id,
        filename="OS_Lecture_Notes.pdf",
        stored_filename=unique_file,
        file_path=f"/tmp/{unique_file}",
        file_size_bytes=1024,
        file_type="pdf",
        mime_type="application/pdf",
        file_hash=uuid.uuid4().hex,
        extracted_text="Virtual Memory uses paging architecture with Page Tables and Translation Lookaside Buffers.",
        extracted_char_count=98,
        page_count=1,
        status="analyzed",
    )
    db.add(doc)
    db.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        user_id=user_id,
        subject_id=subject.id,
        chunk_index=0,
        page_number=1,
        section_title="Paging & TLB",
        content="Virtual Memory uses paging architecture with Page Tables and Translation Lookaside Buffers.",
        char_count=98,
    )
    db.add(chunk)
    db.commit()

    return {
        "subject_id": subject.id,
        "unit_id": unit1.id,
        "topic1_id": topic1.id,
        "topic2_id": topic2.id,
        "doc_id": doc.id,
    }


# ==============================================================================
# Unit & Agent Tests
# ==============================================================================

def test_01_supervisor_intent_classification():
    """Supervisor accurately identifies intents and handles fallbacks."""
    assert supervisor_agent.classify_intent("Please make a study plan for exams") == "study_plan"
    assert supervisor_agent.classify_intent("Can you explain how Virtual Memory works?") == "tutoring"
    assert supervisor_agent.classify_intent("Create a quiz with MCQs on sorting") == "assessment"
    assert supervisor_agent.classify_intent("What is my exam strategy with 20 days left?") == "exam_strategy"
    assert supervisor_agent.classify_intent("Set up spaced repetition revision intervals") == "revision_planning"
    # Explicit workflow override
    assert supervisor_agent.classify_intent("General question", explicit_workflow="assessment") == "assessment"


def test_02_syllabus_agent_fetches_confirmed_curriculum(db: Session, student_auth, populated_academic_data):
    """Syllabus agent retrieves authentic subjects, units, topics, and prerequisites."""
    user_id = student_auth["user_id"]
    res = syllabus_agent.fetch_student_syllabus(db, user_id=user_id)

    assert res["has_curriculum"] is True
    assert res["total_subjects"] >= 1
    assert res["total_topics"] >= 2
    assert res["is_ai_estimate"] is False  # Grounded in confirmed DB records

    sub = res["subjects"][0]
    assert sub["name"] == "Operating Systems"
    topic2 = [t for t in sub["units"][0]["topics"] if t["title"] == "Synchronization Primitives & Mutexes"][0]
    assert populated_academic_data["topic1_id"] in topic2["prerequisite_ids"]


def test_03_progress_analyzer_computes_metrics(db: Session, student_auth, populated_academic_data):
    """Progress agent inspects PostgreSQL completion status without inventing data."""
    user_id = student_auth["user_id"]
    progress = progress_agent.analyze_progress(db, user_id=user_id)

    assert progress["insufficient_evidence"] is False
    assert progress["total_topics"] >= 2
    assert progress["completed_topics"] == 1
    assert progress["pending_topics"] >= 1
    assert progress["completion_percentage"] == 50.0
    assert len(progress["strong_topics"]) == 1
    assert progress["strong_topics"][0]["title"] == "CPU Scheduling Algorithms"
    assert len(progress["weak_topics"]) >= 1


def test_04_progress_analyzer_reports_insufficient_evidence_for_new_student(db: Session, student_b_auth):
    """Progress agent reports insufficient evidence when no academic records exist."""
    user_id = student_b_auth["user_id"]
    progress = progress_agent.analyze_progress(db, user_id=user_id)

    assert progress["insufficient_evidence"] is True
    assert progress["total_topics"] == 0
    assert progress["completion_percentage"] == 0.0


def test_05_resource_agent_fts_retrieval(student_auth, populated_academic_data):
    """Resource agent retrieves chunks via PostgreSQL FTS scoped to user_id."""
    user_id = student_auth["user_id"]
    chunks = resource_agent.retrieve_resources(user_id=user_id, query="Virtual Memory Paging")

    assert len(chunks) >= 1
    assert "OS_Lecture_Notes.pdf" in chunks[0]["document_name"]
    assert "Translation Lookaside Buffers" in chunks[0]["content"]


def test_06_resource_agent_isolation(student_b_auth, populated_academic_data):
    """Student B cannot retrieve Student A's document chunks."""
    user_id_b = student_b_auth["user_id"]
    chunks = resource_agent.retrieve_resources(user_id=user_id_b, query="Virtual Memory")
    assert len(chunks) == 0


def test_07_study_planner_respects_constraints():
    """Planner generates non-overlapping sessions within daily capacity."""
    syllabus = {
        "subjects": [
            {
                "name": "Distributed Systems",
                "units": [
                    {
                        "topics": [
                            {"id": 10, "title": "Raft Consensus", "difficulty": "hard", "prerequisite_ids": [], "estimated_minutes": 60},
                            {"id": 11, "title": "Byzantine Fault Tolerance", "difficulty": "hard", "prerequisite_ids": [10], "estimated_minutes": 90},
                        ]
                    }
                ],
            }
        ]
    }
    progress = {"strong_topics": [], "weak_topics": []}
    plan = study_planner_agent.generate_plan(
        syllabus=syllabus,
        progress=progress,
        profile={},
        parameters={"daily_study_hours": 3.0},
    )

    assert plan["total_sessions"] >= 2
    assert plan["daily_target_hours"] == 3.0
    # Raft Consensus must precede Byzantine Fault Tolerance
    sessions = plan["sessions"]
    raft_idx = next(i for i, s in enumerate(sessions) if s["topic_id"] == 10)
    byz_idx = next(i for i, s in enumerate(sessions) if s["topic_id"] == 11)
    assert raft_idx < byz_idx


def test_08_plan_validator_catches_violations():
    """Plan validator deterministically flags excessive hours and unrealistic durations."""
    bad_plan = {
        "sessions": [
            {"session_id": 1, "day_number": 1, "duration_minutes": 10, "time_slot": "17:00 - 17:10"},  # Too brief
            {"session_id": 2, "day_number": 1, "duration_minutes": 300, "time_slot": "18:00 - 23:00"}, # Exceeds daily limit & 4h max
        ]
    }
    val = plan_validator_agent.validate_plan(
        plan=bad_plan,
        daily_target_hours=2.0,
        syllabus={"subjects": []},
        progress={},
        retry_count=0,
        max_retries=2,
    )
    assert val["is_valid"] is False
    assert len(val["errors"]) >= 2
    assert val["retry_count"] == 1


def test_09_plan_validator_bounded_retries_graceful_exit():
    """Plan validator terminates with warnings after max retries are exhausted."""
    bad_plan = {
        "sessions": [
            {"session_id": 1, "day_number": 1, "duration_minutes": 10, "time_slot": "17:00 - 17:10"},
        ]
    }
    val = plan_validator_agent.validate_plan(
        plan=bad_plan,
        daily_target_hours=2.0,
        syllabus={"subjects": []},
        progress={},
        retry_count=2,  # Max retries reached
        max_retries=2,
    )
    assert val["is_valid"] is True  # Terminated safely
    assert len(val["warnings"]) >= 1


def test_10_quiz_agent_protects_answer_keys():
    """Quiz agent generates structured items with answer keys separated and protected."""
    quiz = quiz_agent.generate_quiz(topic_title="Dynamic Memory Allocation", difficulty="medium")

    assert quiz["total_questions"] >= 5
    assert len(quiz["questions"]) == len(quiz["answer_keys_protected"])
    # Public question item must not contain the answer
    assert "correct_answer" not in quiz["questions"][0]
    assert "correct_option_index" not in quiz["questions"][0]
    # Server protected key contains explanation
    assert "explanation" in quiz["answer_keys_protected"][0]


def test_11_revision_agent_spaced_repetition_intervals():
    """Revision agent schedules Day 1 to Day 30 cognitive retention checkpoints."""
    progress = {
        "weak_topics": [{"title": "Deadlock Detection & Avoidance"}],
        "strong_topics": [{"title": "Process States"}],
    }
    rev = revision_agent.generate_revision_plan(progress=progress, syllabus={"subjects": []})

    assert rev["total_review_items"] >= 2
    assert len(rev["spaced_repetition_schedule"]) == 5
    checkpoints = [c["checkpoint"] for c in rev["spaced_repetition_schedule"]]
    assert checkpoints == ["Day 1", "Day 3", "Day 7", "Day 14", "Day 30"]


def test_12_tutor_agent_multilingual_modes():
    """Tutor agent responds in requested mode and language with document citation support."""
    doc_chunks = [
        {"document_name": "OS_Notes.pdf", "page_number": 3, "content": "Deadlock requires mutual exclusion and hold & wait."}
    ]
    tutor_res = tutor_agent.explain(
        query="Explain Deadlock in Operating Systems",
        mode="viva",
        language="english",
        document_chunks=doc_chunks,
    )

    assert tutor_res["mode"] == "viva"
    assert tutor_res["language"] == "english"
    assert tutor_res["grounded_in_documents"] is True
    assert len(tutor_res["citations"]) == 1
    assert "OS_Notes.pdf" in tutor_res["citations"][0]["source"]


# ==============================================================================
# End-to-End Multi-Agent Collaborative Workflows
# ==============================================================================

def test_13_workflow_a_study_plan_end_to_end(client: TestClient, student_auth, populated_academic_data):
    """Workflow A: Supervisor -> Syllabus -> Progress -> Planner -> Revision -> Plan Validator -> Finalize."""
    payload = {
        "workflow_type": "study_plan",
        "request_text": "Create an optimized multi-day study schedule for Operating Systems",
        "subject_id": populated_academic_data["subject_id"],
        "parameters": {"daily_study_hours": 3.0},
    }
    res = client.post("/api/v1/workflows/start", json=payload, headers=student_auth["headers"])
    assert res.status_code == 201
    data = res.json()

    assert data["status"] == "completed"
    assert data["workflow_type"] == "study_plan"
    assert len(data["execution_steps"]) >= 5

    agents_invoked = [s["agent_name"] for s in data["execution_steps"]]
    assert "supervisor" in agents_invoked
    assert "syllabus" in agents_invoked
    assert "progress" in agents_invoked
    assert "planner" in agents_invoked
    assert "revision" in agents_invoked
    assert "plan_validator" in agents_invoked

    # Final result structure verification
    final_res = data["final_result"]
    assert "study_plan" in final_res
    assert len(final_res["study_plan"]["sessions"]) >= 1


def test_14_workflow_b_tutoring_end_to_end(client: TestClient, student_auth, populated_academic_data):
    """Workflow B: Supervisor -> Resource RAG -> Tutor -> Finalize."""
    payload = {
        "workflow_type": "tutoring",
        "request_text": "Explain Virtual Memory Paging and Address Translation",
        "parameters": {"mode": "detailed", "language": "english", "search_query": "Virtual Memory Paging"},
    }
    res = client.post("/api/v1/workflows/start", json=payload, headers=student_auth["headers"])
    assert res.status_code == 201
    data = res.json()

    assert data["status"] == "completed"
    assert data["workflow_type"] == "tutoring"

    agents_invoked = [s["agent_name"] for s in data["execution_steps"]]
    assert "supervisor" in agents_invoked
    assert "resource" in agents_invoked
    assert "tutor" in agents_invoked

    final_res = data["final_result"]
    assert "answer" in final_res
    assert final_res["grounded_in_documents"] is True


def test_15_workflow_c_assessment_end_to_end(client: TestClient, student_auth, populated_academic_data):
    """Workflow C: Supervisor -> Syllabus -> Progress -> Quiz -> Finalize."""
    payload = {
        "workflow_type": "assessment",
        "request_text": "Generate a practice quiz for Synchronization Primitives",
        "parameters": {"difficulty": "medium"},
    }
    res = client.post("/api/v1/workflows/start", json=payload, headers=student_auth["headers"])
    assert res.status_code == 201
    data = res.json()

    assert data["status"] == "completed"
    assert data["workflow_type"] == "assessment"

    agents_invoked = [s["agent_name"] for s in data["execution_steps"]]
    assert "supervisor" in agents_invoked
    assert "quiz" in agents_invoked

    final_res = data["final_result"]
    assert "questions" in final_res
    assert len(final_res["questions"]) >= 5


# ==============================================================================
# Database Persistence, Isolation & Admin Security Tests
# ==============================================================================

def test_16_workflow_persistence_in_test_db(db: Session, student_auth, client: TestClient):
    """Verifies workflow, step execution records, and checkpoints are persisted in PostgreSQL."""
    payload = {
        "workflow_type": "tutoring",
        "request_text": "Explain Mutex vs Semaphore",
    }
    res = client.post("/api/v1/workflows/start", json=payload, headers=student_auth["headers"])
    assert res.status_code == 201
    wf_id = res.json()["workflow_id"]

    db_wf = db.query(AIWorkflow).filter(AIWorkflow.id == wf_id).first()
    assert db_wf is not None
    assert db_wf.status == "completed"

    records = db.query(AgentExecutionRecord).filter(AgentExecutionRecord.workflow_id == wf_id).all()
    assert len(records) >= 3

    checkpoints = db.query(WorkflowCheckpoint).filter(WorkflowCheckpoint.workflow_id == wf_id).all()
    assert len(checkpoints) >= 1


def test_17_cross_student_workflow_isolation(client: TestClient, student_auth, student_b_auth):
    """Student B cannot view or cancel Student A's workflow."""
    payload = {"workflow_type": "tutoring", "request_text": "Private topic query"}
    res = client.post("/api/v1/workflows/start", json=payload, headers=student_auth["headers"])
    assert res.status_code == 201
    wf_id = res.json()["workflow_id"]

    # Student B queries Student A's workflow -> 404 Not Found
    get_res = client.get(f"/api/v1/workflows/{wf_id}", headers=student_b_auth["headers"])
    assert get_res.status_code == 404

    # Student B attempts cancellation -> 404 Not Found
    cancel_res = client.post(f"/api/v1/workflows/{wf_id}/cancel", headers=student_b_auth["headers"])
    assert cancel_res.status_code == 404


def test_18_live_agent_status_endpoint(client: TestClient, student_auth):
    """GET /workflows/agents/status returns all 10 specialized agents."""
    res = client.get("/api/v1/workflows/agents/status", headers=student_auth["headers"])
    assert res.status_code == 200
    agents = res.json()

    assert len(agents) == 10
    agent_ids = [a["agent_id"] for a in agents]
    expected_ids = [
        "supervisor", "syllabus", "planner", "tutor", "quiz",
        "progress", "revision", "resource", "exam_strategy", "plan_validator"
    ]
    for expected in expected_ids:
        assert expected in agent_ids


def test_19_admin_ai_monitoring_authorization(client: TestClient, student_auth, admin_auth):
    """Non-admin students receive 403 Forbidden; administrators receive aggregate telemetry."""
    # Student attempt -> 403 Forbidden
    student_res = client.get("/api/v1/admin/ai-monitoring", headers=student_auth["headers"])
    assert student_res.status_code == 403

    # Admin attempt -> 200 OK
    admin_res = client.get("/api/v1/admin/ai-monitoring", headers=admin_auth["headers"])
    assert admin_res.status_code == 200
    telemetry = admin_res.json()

    assert "total_workflows" in telemetry
    assert "agent_telemetry" in telemetry
    assert len(telemetry["agent_telemetry"]) == 10
    assert telemetry["provider_connectivity"] in ("healthy", "offline")


def test_20_phase_8_3_2_rbac_isolation_and_privacy_filtering(client: TestClient, student_auth, admin_auth):
    """
    Phase 8.3.2 Security & Isolation Check:
    - Students receive 403 Forbidden on /workflows/provider/health and all /admin/workflows/* routes.
    - Administrators receive 200/201 with student private request_text / summaries redacted,
      while curated demonstration workflows execute genuinely via LangGraph.
    - Graph layout nodes avoid overlapping widths (>=230px horizontal gap on shared rows).
    """
    secret_student_phrase = "CONFIDENTIAL_STUDENT_SECRET_NOTES_XYZ"
    start_res = client.post(
        "/api/v1/workflows/start",
        json={"workflow_type": "tutoring", "request_text": secret_student_phrase},
        headers=student_auth["headers"],
    )
    assert start_res.status_code == 201
    wf_id = start_res.json()["workflow_id"]
    assert start_res.json()["total_duration_ms"] is None or start_res.json()["total_duration_ms"] >= 0

    # Student blocked from internal provider health & all Admin Command Center endpoints
    forbidden_gets = [
        "/api/v1/workflows/provider/health",
        "/api/v1/admin/workflows/agents/status",
        "/api/v1/admin/workflows",
        "/api/v1/admin/workflows/provider/health",
        f"/api/v1/admin/workflows/{wf_id}/graph",
    ]
    for path in forbidden_gets:
        r = client.get(path, headers=student_auth["headers"])
        assert r.status_code == 403, f"Expected 403 for student GET {path}, got {r.status_code}"

    r_post = client.post(
        "/api/v1/admin/workflows/demonstrate",
        json={"workflow_type": "study_plan", "request_text": "Demo"},
        headers=student_auth["headers"],
    )
    assert r_post.status_code == 403
    r_retry = client.post(f"/api/v1/admin/workflows/{wf_id}/retry", headers=student_auth["headers"])
    assert r_retry.status_code == 403

    # Admin receives 200 on provider health, agent cards, workflow list (privacy-redacted), and graph
    assert client.get("/api/v1/workflows/provider/health", headers=admin_auth["headers"]).status_code == 200
    assert client.get("/api/v1/admin/workflows/provider/health", headers=admin_auth["headers"]).status_code == 200

    cards_res = client.get("/api/v1/admin/workflows/agents/status", headers=admin_auth["headers"])
    assert cards_res.status_code == 200
    cards = cards_res.json()
    assert len(cards) == 10
    for c in cards:
        assert secret_student_phrase not in c["action_summary"]
        assert c["status"] in ("idle", "running", "queued")
        assert c["last_execution_status"] in ("never_run", "completed", "failed", "cancelled", "running")

    admin_list_res = client.get("/api/v1/admin/workflows", headers=admin_auth["headers"])
    assert admin_list_res.status_code == 200
    assert secret_student_phrase not in str(admin_list_res.json())
    matched = [w for w in admin_list_res.json() if w["workflow_id"] == wf_id]
    assert len(matched) == 1
    assert matched[0]["final_result"] is None

    graph_res = client.get(f"/api/v1/admin/workflows/{wf_id}/graph", headers=admin_auth["headers"])
    assert graph_res.status_code == 200
    g_data = graph_res.json()
    assert secret_student_phrase not in str(g_data)

    # Verify non-overlapping graph layout on nodes at shared Y coordinates
    by_y = {}
    for n in g_data["nodes"]:
        by_y.setdefault(n["position"]["y"], []).append(n["position"]["x"])
    for y_val, xs in by_y.items():
        xs_sorted = sorted(xs)
        for i in range(len(xs_sorted) - 1):
            assert xs_sorted[i + 1] - xs_sorted[i] >= 250, f"Nodes overlap horizontally at y={y_val}: {xs_sorted}"

    # Admin curated non-sensitive demonstration workflow runs genuinely and returns output
    demo_res = client.post(
        "/api/v1/admin/workflows/demonstrate",
        json={
            "workflow_type": "study_plan",
            "request_text": "Create a 5-day Data Structures & Algorithms review schedule.",
            "parameters": {"is_admin_demo": True},
        },
        headers=admin_auth["headers"],
    )
    assert demo_res.status_code == 201
    assert demo_res.json()["final_result"] is not None
    assert len(demo_res.json()["execution_steps"]) >= 2
