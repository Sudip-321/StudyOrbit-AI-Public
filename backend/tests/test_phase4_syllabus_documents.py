"""
Comprehensive Automated Test Suite for StudyOrbit AI Phase 4:
Intelligent AI Syllabus Upload, Document Processing and Academic Knowledge Management.

Strictly runs against isolated test database: studyorbit_test_db.
Development/production database (studyorbit_db) is NEVER touched.
"""

import io
import os
import uuid
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from fpdf import FPDF
import docx

from app.schemas.syllabus import ExtractedSyllabus, ExtractedUnit, ExtractedTopic
from app.agents.syllabus_analyzer import rule_based_fallback_parser, syllabus_analyzer


@pytest.fixture
def student_auth_headers(client: TestClient):
    """Creates a fresh isolated student account and returns JWT auth headers."""
    email = f"student.p4.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "TestPassword123!"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase 4 Student", "password": password},
    )
    assert reg_resp.status_code == 201, reg_resp.text
    token = reg_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def second_student_headers(client: TestClient):
    """Creates a second distinct student to verify strict data isolation."""
    email = f"other.student.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "TestPassword123!"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Other Student", "password": password},
    )
    assert reg_resp.status_code == 201, reg_resp.text
    token = reg_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_auth_headers(client: TestClient):
    """Creates an administrator account and returns JWT auth headers."""
    email = f"admin.p4.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    password = "AdminPassword123!"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase 4 Admin", "password": password},
    )
    assert reg_resp.status_code == 201

    from app.db.session import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    user = db.query(User).filter(User.email == email).first()
    assert user
    user.role = "admin"
    db.commit()
    db.close()

    # Re-login to get admin role token
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_sample_pdf(title: str = "Operating Systems", units_count: int = 2) -> bytes:
    """Helper to generate in-memory valid binary PDF document using FPDF2."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    content = f"""COURSE SYLLABUS: {title}
Course Code: CS401 | Credits: 4 | Semester: 6th Semester

Unit 1: Process Management & Concurrency
- Process Lifecycle and Context Switching
- CPU Scheduling Algorithms: FCFS, Round Robin, Multi-level Feedback Queues
- Inter-Process Communication (IPC) and Shared Memory
- Synchronization Primitives: Mutex, Semaphores, and Monitors

Unit 2: Memory Management & Virtualization
- Paging Architecture and Page Table Hierarchies
- Virtual Memory and Page Replacement: LRU, FIFO, Clock Algorithm
- Thrashing and Working Set Models
- File Systems: Inodes, FAT, Journaling
"""
    pdf.multi_cell(0, 6, content)
    return bytes(pdf.output())


def create_sample_docx(title: str = "Database Management Systems") -> bytes:
    """Helper to generate in-memory valid binary DOCX document using python-docx."""
    doc = docx.Document()
    doc.add_heading(f"Course Syllabus: {title}", level=1)
    doc.add_paragraph("Course Code: CS302 | Credits: 3")
    doc.add_heading("Unit 1: Relational Model & SQL", level=2)
    doc.add_paragraph("Relational algebra and calculus. Normal forms 1NF to BCNF.")
    doc.add_heading("Unit 2: Indexing & Transactions", level=2)
    doc.add_paragraph("B+ Trees and Hash indexing. ACID properties and serializability.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# =====================================================================
# Module 3 & 4 Tests: Document Upload, Magic Bytes, Security & Extraction
# =====================================================================

class TestPhase4DocumentProcessing:

    def test_01_upload_valid_pdf_extracts_text_and_chunks(
        self, client: TestClient, student_auth_headers: dict
    ):
        pdf_bytes = create_sample_pdf("Distributed Systems")
        files = {"file": ("distributed_systems.pdf", pdf_bytes, "application/pdf")}

        resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp.status_code == 201, resp.text
        data = resp.json()

        assert data["filename"] == "distributed_systems.pdf"
        assert data["file_type"] == "pdf"
        assert data["extracted_char_count"] > 100
        assert data["page_count"] >= 1
        assert data["status"] in ("analyzed", "uploaded", "text_extracted")
        assert not data["is_scanned"]

    def test_02_upload_valid_docx_extracts_paragraphs(
        self, client: TestClient, student_auth_headers: dict
    ):
        docx_bytes = create_sample_docx("Software Engineering")
        files = {
            "file": (
                "software_eng.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        }

        resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["file_type"] == "docx"
        assert data["extracted_char_count"] > 50

    def test_03_upload_valid_txt_file(
        self, client: TestClient, student_auth_headers: dict
    ):
        txt_content = b"Unit 1: Computer Networks Overview\n- OSI Model and TCP/IP Protocol Stack\n- Routing and Switching"
        files = {"file": ("networks.txt", txt_content, "text/plain")}

        resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["file_type"] == "txt"
        assert data["extracted_char_count"] == len(txt_content)

    def test_04_reject_oversized_file_limit_20mb(
        self, client: TestClient, student_auth_headers: dict
    ):
        oversized_bytes = b"0" * (20 * 1024 * 1024 + 1024)  # > 20 MB
        files = {"file": ("large_file.txt", oversized_bytes, "text/plain")}

        resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp.status_code == 400
        err = resp.json().get("error", {}).get("message") or resp.json().get("detail", "")
        assert "exceeds" in err.lower() or "limit" in err.lower()

    def test_05_reject_spoofed_magic_bytes(
        self, client: TestClient, student_auth_headers: dict
    ):
        # A file with .pdf extension but binary content is not a real PDF
        fake_pdf = b"THIS IS NOT A PDF FILE HEADER"
        files = {"file": ("spoofed.pdf", fake_pdf, "application/pdf")}

        resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp.status_code == 400
        err = resp.json().get("error", {}).get("message") or resp.json().get("detail", "")
        assert "magic bytes" in err.lower() or "invalid" in err.lower()

    def test_06_reject_empty_file(
        self, client: TestClient, student_auth_headers: dict
    ):
        files = {"file": ("empty.pdf", b"", "application/pdf")}
        resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp.status_code == 400
        err = resp.json().get("error", {}).get("message") or resp.json().get("detail", "")
        assert "empty" in err.lower()

    def test_07_prevent_path_traversal_in_filename(
        self, client: TestClient, student_auth_headers: dict
    ):
        pdf_bytes = create_sample_pdf("Path Traversal Test")
        malicious_filename = "../../../etc/passwd.pdf"
        files = {"file": (malicious_filename, pdf_bytes, "application/pdf")}

        resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        # Stored filename must NOT contain path traversal sequences
        assert ".." not in data["stored_filename"]
        assert "/" not in data["stored_filename"]
        assert "\\" not in data["stored_filename"]

    def test_08_duplicate_document_detection_returns_existing(
        self, client: TestClient, student_auth_headers: dict
    ):
        pdf_bytes = create_sample_pdf("Duplicate Syllabus Test")
        files = {"file": ("original.pdf", pdf_bytes, "application/pdf")}

        resp1 = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert resp1.status_code == 201
        doc_id_1 = resp1.json()["id"]

        # Upload exact identical binary content again
        files2 = {"file": ("duplicate_upload.pdf", pdf_bytes, "application/pdf")}
        resp2 = client.post("/api/v1/documents/upload", files=files2, headers=student_auth_headers)
        assert resp2.status_code == 201
        doc_id_2 = resp2.json()["id"]

        # Must return the existing document record without duplicating storage
        assert doc_id_1 == doc_id_2


# =====================================================================
# Module 2 Tests: Subject, Unit & Topic Real Management
# =====================================================================

class TestPhase4SubjectManagement:

    def test_09_create_subject_and_prevent_duplicate_code(
        self, client: TestClient, student_auth_headers: dict
    ):
        payload = {
            "code": "CS501",
            "name": "Cloud Computing & DevOps",
            "credits": 4,
            "priority": "high",
            "difficulty": "hard",
            "target_grade": "A",
            "exam_date": "2026-12-20",
        }
        resp = client.post("/api/v1/subjects", json=payload, headers=student_auth_headers)
        assert resp.status_code == 201
        subj = resp.json()
        assert subj["code"] == "CS501"
        assert subj["priority"] == "high"
        assert subj["progress_percentage"] == 0.0

        # Attempt to create duplicate subject with same code
        resp_dup = client.post("/api/v1/subjects", json=payload, headers=student_auth_headers)
        assert resp_dup.status_code == 400
        err = resp_dup.json().get("error", {}).get("message") or resp_dup.json().get("detail", "")
        assert "already exists" in err.lower()

    def test_10_subject_unit_topic_hierarchy_and_progress_calculation(
        self, client: TestClient, student_auth_headers: dict
    ):
        # 1. Create Subject
        subj_resp = client.post(
            "/api/v1/subjects",
            json={"code": "CS601", "name": "Artificial Intelligence", "credits": 4},
            headers=student_auth_headers,
        )
        subj_id = subj_resp.json()["id"]

        # 2. Add Unit 1
        unit_resp = client.post(
            f"/api/v1/subjects/{subj_id}/units",
            json={"unit_number": 1, "title": "Search & Knowledge Representation", "estimated_hours": 12.0},
            headers=student_auth_headers,
        )
        assert unit_resp.status_code == 201
        unit_id = unit_resp.json()["id"]

        # 3. Add 2 Topics to Unit 1
        t1_resp = client.post(
            f"/api/v1/subjects/units/{unit_id}/topics",
            json={"title": "A* Search & Heuristics", "estimated_minutes": 60, "difficulty": "medium"},
            headers=student_auth_headers,
        )
        assert t1_resp.status_code == 201
        t1_id = t1_resp.json()["id"]

        t2_resp = client.post(
            f"/api/v1/subjects/units/{unit_id}/topics",
            json={"title": "Adversarial Search & Alpha-Beta Pruning", "estimated_minutes": 90, "difficulty": "hard"},
            headers=student_auth_headers,
        )
        assert t2_resp.status_code == 201
        t2_id = t2_resp.json()["id"]

        # 4. Check initial progress (0/2 = 0%)
        detail_resp = client.get(f"/api/v1/subjects/{subj_id}", headers=student_auth_headers)
        subj_data = detail_resp.json()
        assert subj_data["total_topics"] == 2
        assert subj_data["completed_topics"] == 0
        assert subj_data["progress_percentage"] == 0.0

        # 5. Toggle Topic 1 to completed
        toggle_resp = client.patch(f"/api/v1/subjects/topics/{t1_id}/complete", headers=student_auth_headers)
        assert toggle_resp.status_code == 200
        assert toggle_resp.json()["is_completed"] is True
        assert toggle_resp.json()["completed_at"] is not None

        # 6. Check updated progress (1/2 = 50%)
        detail_resp_2 = client.get(f"/api/v1/subjects/{subj_id}", headers=student_auth_headers)
        subj_data_2 = detail_resp_2.json()
        assert subj_data_2["completed_topics"] == 1
        assert subj_data_2["progress_percentage"] == 50.0

        # 7. Toggle Topic 1 back to incomplete
        untoggle_resp = client.patch(f"/api/v1/subjects/topics/{t1_id}/complete", headers=student_auth_headers)
        assert untoggle_resp.status_code == 200
        assert untoggle_resp.json()["is_completed"] is False
        assert untoggle_resp.json()["completed_at"] is None


# =====================================================================
# Module 5 & 6 Tests: AI Syllabus Analyzer & Interactive Review Flow
# =====================================================================

class TestPhase4SyllabusAIAndReview:

    def test_11_rule_based_fallback_parser_extracts_units_and_topics(self):
        sample_text = """
Course: B.Tech Computer Science & Engineering
Subject: Data Structures & Algorithms
Code: CS201

Unit 1: Linear Data Structures
- Arrays and Dynamic Sizing
- Singly and Doubly Linked Lists
- Stacks, Queues, and Deques

Unit 2: Non-Linear Data Structures
- Binary Search Trees (BST) and AVL Trees
- Heaps and Priority Queues
- Graph Representations: Adjacency Matrix and Lists
"""
        extracted = rule_based_fallback_parser(sample_text, "CS201_Syllabus.pdf")
        assert extracted.subject_code == "CS201"
        assert len(extracted.units) >= 2
        assert extracted.units[0].unit_number == 1
        assert len(extracted.units[0].topics) >= 2
        assert extracted.is_ai_estimate is True

    def test_12_analyze_and_confirm_syllabus_end_to_end(
        self, client: TestClient, student_auth_headers: dict
    ):
        # 1. Upload Syllabus PDF
        pdf_bytes = create_sample_pdf("Compiler Design")
        files = {"file": ("compiler_design.pdf", pdf_bytes, "application/pdf")}
        upload_resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        assert upload_resp.status_code == 201
        doc_id = upload_resp.json()["id"]

        # 2. Trigger AI Syllabus Analysis (mocked to test deterministic workflow)
        mock_extracted = ExtractedSyllabus(
            course="B.Tech Computer Science",
            subject_name="Compiler Design & Construction",
            subject_code="CS402",
            semester="6th Semester",
            academic_year="Final Year",
            total_credits=4,
            overall_difficulty="hard",
            estimated_total_study_hours=45.0,
            confidence_score=0.95,
            is_ai_estimate=True,
            units=[
                ExtractedUnit(
                    unit_number=1,
                    title="Lexical & Syntax Analysis",
                    description="Tokens and parsing techniques",
                    estimated_hours=12.0,
                    topics=[
                        ExtractedTopic(
                            title="Finite Automata & Lexers",
                            description="DFA, NFA, and token recognition",
                            estimated_minutes=60,
                            difficulty="medium",
                            marks_weightage=10.0,
                        )
                    ],
                )
            ],
        )

        with patch.object(syllabus_analyzer, "analyze", return_value=mock_extracted):
            analyze_resp = client.post(f"/api/v1/documents/{doc_id}/analyze-syllabus", headers=student_auth_headers)
            assert analyze_resp.status_code == 200
            analysis_data = analyze_resp.json()
            assert "units" in analysis_data
            assert len(analysis_data["units"]) >= 1

        # 3. Retrieve reviewed syllabus proposal
        review_resp = client.get(f"/api/v1/documents/{doc_id}/syllabus-review", headers=student_auth_headers)
        assert review_resp.status_code == 200
        proposal = review_resp.json()

        # 4. Confirm and Commit Syllabus into PostgreSQL
        confirm_payload = {
            "code": "CS402",
            "name": "Compiler Design & Construction",
            "credits": 4,
            "priority": "high",
            "difficulty": "hard",
            "units": proposal["units"],
        }
        confirm_resp = client.post(
            f"/api/v1/documents/{doc_id}/syllabus-confirm",
            json=confirm_payload,
            headers=student_auth_headers,
        )
        assert confirm_resp.status_code == 200
        saved_subject = confirm_resp.json()

        assert saved_subject["code"] == "CS402"
        assert saved_subject["syllabus_status"] == "analyzed"
        assert saved_subject["total_units"] >= 1
        assert saved_subject["total_topics"] >= 1

        # 5. Verify document status updated to completed or syllabus_saved
        doc_resp = client.get(f"/api/v1/documents/{doc_id}", headers=student_auth_headers)
        assert doc_resp.json()["status"] in ("completed", "syllabus_saved")
        assert doc_resp.json()["subject_id"] == saved_subject["id"]

    def test_17_gemini_agent_mock_structured_parsing(self):
        """Tests the Gemini LLM invocation and Pydantic validation with mocked chat model."""
        import json
        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.content = json.dumps({
            "course": "B.Tech Computer Science",
            "subject_name": "Distributed Systems",
            "subject_code": "CS503",
            "semester": "7th Semester",
            "academic_year": "2026",
            "total_credits": 4,
            "overall_difficulty": "hard",
            "estimated_total_study_hours": 40.0,
            "confidence_score": 0.95,
            "is_ai_estimate": True,
            "prerequisites_summary": ["Operating Systems"],
            "recommended_textbooks": ["Distributed Systems: Principles and Paradigms"],
            "units": [
                {
                    "unit_number": 1,
                    "title": "Architectures & Communication",
                    "description": "RPC, RMI, and message queues",
                    "estimated_hours": 10.0,
                    "topics": [
                        {
                            "title": "Remote Procedure Calls (RPC)",
                            "description": "Stub generation, marshaling, semantics",
                            "estimated_minutes": 60,
                            "difficulty": "medium",
                            "marks_weightage": 10.0,
                            "learning_objectives": ["Understand RPC semantics"],
                            "prerequisites": [],
                            "source_page_ref": "Page 1"
                        }
                    ]
                }
            ]
        })
        mock_llm.invoke.return_value = mock_response

        with patch("app.agents.syllabus_analyzer.get_chat_llm", return_value=mock_llm):
            with patch("app.agents.syllabus_analyzer.settings.GEMINI_API_KEY", "mock-test-key-12345"):
                res = syllabus_analyzer.analyze("Sample raw syllabus content...", "test.pdf")
                assert res.subject_code == "CS503"
                assert len(res.units) == 1
                assert res.units[0].topics[0].title == "Remote Procedure Calls (RPC)"


# =====================================================================
# Module 8 Tests: PostgreSQL Full-Text Search (FTS) & Student Isolation
# =====================================================================

class TestPhase4SearchAndIsolation:

    def test_13_fts_search_and_student_isolation(
        self,
        client: TestClient,
        student_auth_headers: dict,
        second_student_headers: dict,
    ):
        # Student A uploads syllabus containing unique keyword
        unique_term = f"QuantumAlgorithm_{uuid.uuid4().hex[:6]}"
        txt_content = f"Unit 1: Quantum Computing Fundamentals\n- Discussion of {unique_term} and superposition.".encode()

        files = {"file": ("quantum.txt", txt_content, "text/plain")}
        client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)

        # Student A searches for their unique term -> MUST find match
        search_a = client.get(f"/api/v1/documents/search?q={unique_term}", headers=student_auth_headers)
        assert search_a.status_code == 200
        results_a = search_a.json()
        assert len(results_a) >= 1
        assert unique_term in results_a[0]["content"]

        # Student B searches for Student A's term -> MUST return 0 results (Strict Isolation)
        search_b = client.get(f"/api/v1/documents/search?q={unique_term}", headers=second_student_headers)
        assert search_b.status_code == 200
        results_b = search_b.json()
        assert len(results_b) == 0

    def test_14_student_cannot_access_or_delete_other_student_document(
        self,
        client: TestClient,
        student_auth_headers: dict,
        second_student_headers: dict,
    ):
        pdf_bytes = create_sample_pdf("Private Student Notes")
        files = {"file": ("private_notes.pdf", pdf_bytes, "application/pdf")}
        upload_resp = client.post("/api/v1/documents/upload", files=files, headers=student_auth_headers)
        doc_id = upload_resp.json()["id"]

        # Student B attempts to get Student A's document -> 404 Not Found
        get_resp = client.get(f"/api/v1/documents/{doc_id}", headers=second_student_headers)
        assert get_resp.status_code == 404

        # Student B attempts to delete Student A's document -> 404 Not Found
        del_resp = client.delete(f"/api/v1/documents/{doc_id}", headers=second_student_headers)
        assert del_resp.status_code == 404


# =====================================================================
# Module 12 Tests: Administrator Document Telemetry
# =====================================================================

class TestPhase4AdminTelemetry:

    def test_15_admin_document_telemetry_aggregates_without_leaking_content(
        self,
        client: TestClient,
        admin_auth_headers: dict,
        student_auth_headers: dict,
    ):
        # Student uploads a document
        pdf_bytes = create_sample_pdf("Telemetry Test Syllabus")
        client.post("/api/v1/documents/upload", files={"file": ("telemetry.pdf", pdf_bytes, "application/pdf")}, headers=student_auth_headers)

        # Admin queries telemetry
        admin_resp = client.get("/api/v1/admin/document-telemetry", headers=admin_auth_headers)
        assert admin_resp.status_code == 200
        telemetry = admin_resp.json()

        assert telemetry["total_documents_uploaded"] >= 1
        assert "pdf" in telemetry["documents_by_type"]
        assert telemetry["total_storage_bytes"] > 0
        # Telemetry schema should not contain raw text or student emails
        assert "extracted_text" not in telemetry
        assert "content" not in telemetry

    def test_16_non_admin_student_cannot_access_document_telemetry(
        self, client: TestClient, student_auth_headers: dict
    ):
        resp = client.get("/api/v1/admin/document-telemetry", headers=student_auth_headers)
        assert resp.status_code == 403
