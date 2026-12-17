"""
Phase 13.4.1 Regression Tests for PyMuPDF -> pypdf PDF Processing Compatibility.

Covers:
- Multi-page PDF text extraction, metadata extraction, and exact page-number citations
- Empty (0-page), encrypted/password-protected, corrupted, and scanned/image-only PDFs
- End-to-end syllabus analysis, RAG indexing, AI Tutor context/citations, Study Plan,
  and Quiz generation workflows from uploaded PDFs with mocked AI services
- Strictly executes against isolated studyorbit_test_db without live Gemini requests.
"""

import io
import uuid
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from fpdf import FPDF
from pypdf import PdfWriter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.syllabus_analyzer import syllabus_analyzer
from app.models.academic import DocumentChunk
from app.schemas.syllabus import ExtractedSyllabus, ExtractedTopic, ExtractedUnit
from app.services.document_service import DocumentService


def _register_p1341_student(client: TestClient) -> dict:
    email = f"pypdf.p1341.{uuid.uuid4().hex[:8]}@example.com"
    pwd = "StrongPassword123!"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "PDF Compatibility Student", "password": pwd},
    )
    assert reg.status_code in (200, 201), reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _build_multipage_academic_pdf() -> bytes:
    pdf = FPDF()
    pdf.set_title("CS501 Distributed Consensus Notes")
    pdf.set_author("Academic Systems Lab")
    pdf.set_creator("StudyOrbit Synthetic Generator")

    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    pdf.multi_cell(
        0,
        6,
        "Unit 1: Consensus Protocols\n"
        "Raft divides consensus into leader election, log replication, and safety.\n"
        "Heartbeat timeouts prevent split votes across distributed nodes.\n"
        "Formula reference: Quorum = floor(N / 2) + 1.\n",
    )

    pdf.add_page()
    pdf.multi_cell(
        0,
        6,
        "Unit 2: Vector Clocks and Lamport Timestamps\n"
        "Lamport logical clocks establish happened-before ordering in distributed systems.\n"
        "Vector clocks capture causality and detect concurrent conflicting updates.\n",
    )
    return bytes(pdf.output())


def test_pypdf_multipage_metadata_and_chunk_page_citations(
    client: TestClient, db: Session
) -> None:
    headers = _register_p1341_student(client)
    pdf_bytes = _build_multipage_academic_pdf()

    upload = client.post(
        "/api/v1/documents/upload",
        files={"file": ("cs501_consensus.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert upload.status_code == 201, upload.text
    doc_data = upload.json()
    doc_id = doc_data["id"]

    assert doc_data["file_type"] == "pdf"
    assert doc_data["page_count"] == 2
    assert doc_data["is_scanned"] is False
    assert doc_data["extracted_char_count"] > 150

    chunks = (
        db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == doc_id)
            .order_by(DocumentChunk.chunk_index.asc())
        )
        .scalars()
        .all()
    )
    assert len(chunks) >= 2
    page_numbers = {c.page_number for c in chunks}
    assert page_numbers == {1, 2}

    page2_text = " ".join(c.content for c in chunks if c.page_number == 2)
    assert "Lamport" in page2_text

    # Direct extraction metadata check
    svc = DocumentService()
    _, stored_path = svc.save_file_to_disk(pdf_bytes, "meta_check.pdf")
    try:
        extracted = svc.extract_text(stored_path, "pdf")
        assert extracted["page_count"] == 2
        assert extracted["metadata"]["title"] == "CS501 Distributed Consensus Notes"
        assert extracted["metadata"]["author"] == "Academic Systems Lab"
        assert extracted["metadata"]["creator"] == "StudyOrbit Synthetic Generator"
        assert extracted["metadata"]["total_pages"] == 2
        assert extracted["metadata"]["truncated_pages"] is False
    finally:
        import os

        if os.path.exists(stored_path):
            os.remove(stored_path)


def test_pypdf_encrypted_corrupted_zero_page_and_scanned_pdfs(client: TestClient) -> None:
    headers = _register_p1341_student(client)
    sample = _build_multipage_academic_pdf()

    # 1. Encrypted / password-protected PDF -> clean 422 error
    writer = PdfWriter()
    writer.append(io.BytesIO(sample))
    writer.encrypt("ExamSecret123")
    enc_buf = io.BytesIO()
    writer.write(enc_buf)

    enc_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("locked.pdf", enc_buf.getvalue(), "application/pdf")},
        headers=headers,
    )
    assert enc_resp.status_code == 422
    assert "encrypted" in enc_resp.text.lower() or "password" in enc_resp.text.lower()

    # 2. Corrupted PDF -> clean 422 error
    corrupt_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("corrupt.pdf", b"%PDF-1.4\ncorrupted-stream-data", "application/pdf")},
        headers=headers,
    )
    assert corrupt_resp.status_code == 422

    # 3. 0-page valid PDF structure -> handled without unhandled crash
    empty_writer = PdfWriter()
    zero_buf = io.BytesIO()
    empty_writer.write(zero_buf)
    zero_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("zero_pages.pdf", zero_buf.getvalue(), "application/pdf")},
        headers=headers,
    )
    assert zero_resp.status_code in (201, 422)
    if zero_resp.status_code == 201:
        zdata = zero_resp.json()
        assert zdata["page_count"] == 0
        assert zdata["extracted_char_count"] == 0

    # 4. Scanned vector-only PDF -> honest scanned detection
    scanned_pdf = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R>>endobj\n"
        b"4 0 obj<</Length 21>>stream\n0 0 612 792 re S\nendstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000056 00000 n \n0000000111 00000 n \n0000000190 00000 n \n"
        b"trailer<</Size 5/Root 1 0 R>>\nstartxref\n261\n%%EOF"
    )
    scan_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("scanned_notes.pdf", scanned_pdf, "application/pdf")},
        headers=headers,
    )
    assert scan_resp.status_code == 201
    assert scan_resp.json()["is_scanned"] is True


def test_pypdf_uploaded_pdf_end_to_end_syllabus_tutor_planner_and_quiz(
    client: TestClient,
) -> None:
    headers = _register_p1341_student(client)
    pdf_bytes = _build_multipage_academic_pdf()

    upload = client.post(
        "/api/v1/documents/upload",
        files={"file": ("consensus_syllabus.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert upload.status_code == 201
    doc_id = upload.json()["id"]

    mock_extracted = ExtractedSyllabus(
        course="B.Tech CSE",
        subject_name="Distributed Systems",
        subject_code="CS501",
        total_credits=4,
        overall_difficulty="hard",
        estimated_total_study_hours=30.0,
        confidence_score=0.92,
        is_ai_estimate=False,
        units=[
            ExtractedUnit(
                unit_number=1,
                title="Consensus Protocols",
                description="Raft leader election and log replication",
                estimated_hours=10.0,
                topics=[
                    ExtractedTopic(
                        title="Raft Consensus & Quorum",
                        description="Leader election and heartbeat timeouts",
                        estimated_minutes=60,
                        difficulty="hard",
                        marks_weightage=15.0,
                    )
                ],
            )
        ],
    )
    with patch.object(syllabus_analyzer, "analyze", return_value=mock_extracted):
        an = client.post(f"/api/v1/documents/{doc_id}/analyze-syllabus", headers=headers)
        assert an.status_code == 200

    review = client.get(f"/api/v1/documents/{doc_id}/syllabus-review", headers=headers)
    assert review.status_code == 200
    confirm = client.post(
        f"/api/v1/documents/{doc_id}/syllabus-confirm",
        json={
            "code": "CS501",
            "name": "Distributed Systems",
            "credits": 4,
            "priority": "high",
            "difficulty": "hard",
            "units": review.json()["units"],
        },
        headers=headers,
    )
    assert confirm.status_code == 200
    subject_id = confirm.json()["id"]

    # Workflow B: AI Tutor grounded in uploaded pypdf chunks with page citations (mocked LLM)
    with patch("app.agents.tutor_agent.get_chat_llm") as mock_tutor_llm:
        mock_tutor_llm.return_value.invoke.return_value = MagicMock(
            content='{"answer":"Raft uses leader election and Quorum = floor(N/2) + 1 [Source: consensus_syllabus.pdf, Page 1].","summary":"Consensus protocol overview."}'
        )
        tutor_wf = client.post(
            "/api/v1/workflows/start",
            json={
                "workflow_type": "tutoring",
                "request_text": "Explain Raft consensus and Lamport timestamps",
                "subject_id": subject_id,
                "parameters": {"mode": "detailed", "language": "english", "search_query": "Raft consensus Lamport"},
            },
            headers=headers,
        )
    assert tutor_wf.status_code == 201, tutor_wf.text
    tutor_res = tutor_wf.json()["final_result"]
    assert "answer" in tutor_res
    assert len(tutor_res.get("citations", [])) >= 1
    assert any("consensus_syllabus.pdf" in c.get("source", "") for c in tutor_res["citations"])

    # Workflow A: Study Plan workflow from extracted PDF syllabus
    plan_wf = client.post(
        "/api/v1/workflows/start",
        json={
            "workflow_type": "study_plan",
            "request_text": "Plan study sessions for Distributed Systems",
            "subject_id": subject_id,
            "parameters": {"daily_study_hours": 3.0},
        },
        headers=headers,
    )
    assert plan_wf.status_code == 201, plan_wf.text
    assert plan_wf.json()["status"] == "completed"
    assert len(plan_wf.json()["final_result"]["study_plan"]["sessions"]) >= 1

    # Workflow C: Quiz generation workflow grounded in uploaded PDF curriculum (mocked LLM)
    with patch("app.agents.quiz_agent.get_chat_llm") as mock_quiz_llm:
        mock_quiz_llm.return_value.invoke.return_value = MagicMock(
            content='{"questions":[{"question_text":"What establishes happened-before ordering?","question_type":"mcq","options":["Lamport clocks","B-Trees","DNS","ARP"],"correct_answer":"Lamport clocks","explanation":"Grounded in Unit 2 notes."}]}'
        )
        quiz_wf = client.post(
            "/api/v1/workflows/start",
            json={
                "workflow_type": "assessment",
                "request_text": "Generate a quiz on Consensus Protocols",
                "subject_id": subject_id,
                "parameters": {"question_count": 1, "difficulty": "medium"},
            },
            headers=headers,
        )
    assert quiz_wf.status_code == 201, quiz_wf.text
    assert quiz_wf.json()["status"] == "completed"
    assert len(quiz_wf.json()["final_result"]["questions"]) >= 1
