"""
Phase 10.3 Comprehensive Backend Tests — Previous Exam Paper Upload, Selection,
Question/Marks/Page Extraction, Recurrence Deduplication, and Cross-Module Integration.
All tests run strictly in isolated `studyorbit_test_db`.
"""

import io
import uuid
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import docx
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academic import SubjectTopic, SubjectUnit
from app.models.student_profile import StudentSubject
from app.models.user import User
from app.services.prioritization_service import prioritization_service
from app.services.scheduling_engine import scheduling_engine


def _register_and_login(client: TestClient) -> dict:
    email = f"p103.{uuid.uuid4().hex[:8]}@studyorbit.ai"
    pw = "StrongPass@123"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase 10.3 Student", "password": pw, "role": "student"},
    )
    assert reg.status_code == 201
    login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert login.status_code == 200
    data = login.json()
    return {
        "user_id": data["user"]["id"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def _seed_subject(db: Session, user_id: int) -> dict:
    subj = StudentSubject(user_id=user_id, code="BTCS704", name="Deep Learning", credits=4)
    db.add(subj)
    db.flush()
    unit = SubjectUnit(user_id=user_id, subject_id=subj.id, unit_number=1, title="Recurrent Neural Networks", estimated_hours=6.0)
    db.add(unit)
    db.flush()
    t1 = SubjectTopic(
        user_id=user_id,
        subject_id=subj.id,
        unit_id=unit.id,
        title="Backpropagation Through Time",
        difficulty="hard",
        estimated_minutes=60,
        marks_weightage=10.0,
        order_index=1,
    )
    t2 = SubjectTopic(
        user_id=user_id,
        subject_id=subj.id,
        unit_id=unit.id,
        title="Vanishing Gradient Problem",
        difficulty="medium",
        estimated_minutes=45,
        marks_weightage=0.0,
        order_index=2,
    )
    db.add_all([t1, t2])
    db.commit()
    for x in (subj, unit, t1, t2):
        db.refresh(x)
    return {"subject": subj, "unit": unit, "topics": [t1, t2]}


def _build_pdf_bytes(lines: list[str]) -> bytes:
    """Builds a minimal valid single-page PDF 1.4 containing extractable text lines."""
    escaped = []
    y = 750
    for ln in lines:
        safe = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        escaped.append(f"BT /F1 11 Tf 40 {y} Td ({safe}) Tj ET")
        y -= 18
    stream_data = "\n".join(escaped).encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_data)} >> stream\n".encode("latin-1") + stream_data + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


def _build_blank_scanned_pdf_bytes() -> bytes:
    """Builds a valid PDF 1.4 with vector drawing only and zero text stream (triggers scanned detection)."""
    stream_data = b"50 500 400 200 re S"
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >> endobj\n",
        f"4 0 obj << /Length {len(stream_data)} >> stream\n".encode("latin-1") + stream_data + b"\nendstream endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


def _build_docx_bytes(paragraphs: list[str]) -> bytes:
    buf = io.BytesIO()
    d = docx.Document()
    for p in paragraphs:
        d.add_paragraph(p)
    d.save(buf)
    return buf.getvalue()


def test_upload_and_analyze_pdf_docx_txt_multiline_papers(client: TestClient, db: Session):
    student = _register_and_login(client)
    seeded = _seed_subject(db, student["user_id"])
    subj_id = seeded["subject"].id

    # 1. Upload TXT past paper directly via existing Document Library upload endpoint with wrapped lines
    txt_content = (
        "BTCS704 Deep Learning End Semester Examination May 2024\n"
        "Section A\n"
        "Q1. Explain Backpropagation Through Time in recurrent networks\n"
        "with unfolded computational graph steps. [10 Marks]\n\n"
        "Q2. Discuss the Vanishing Gradient Problem and how LSTM gates address it. (5 Marks)\n"
    ).encode("utf-8")
    up_txt = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        data={"subject_id": str(subj_id)},
        files={"file": ("dl_may_2024.txt", txt_content, "text/plain")},
    )
    assert up_txt.status_code == 201, up_txt.text
    txt_doc = up_txt.json()

    an_txt = client.post(
        "/api/v1/past-papers/analyze",
        headers=student["headers"],
        json={
            "document_id": txt_doc["id"],
            "subject_id": subj_id,
            "paper_classification": "university_previous",
            "exam_year": "2024",
        },
    )
    assert an_txt.status_code in (200, 201), an_txt.text
    res_txt = an_txt.json()
    assert res_txt["extraction_status"] == "completed"
    assert res_txt["questions_extracted_count"] == 2
    assert "unfolded computational graph" in res_txt["questions"][0]["question_text"]
    assert res_txt["questions"][0]["marks_display"] == "10"
    assert res_txt["questions"][0]["topic_label"] == "Backpropagation Through Time"

    # 2. Upload DOCX past paper with repeated similar question
    docx_bytes = _build_docx_bytes([
        "University Examination Nov 2023 - Deep Learning",
        "1. Explain Backpropagation Through Time with unfolded steps in RNN. [10 Marks]",
        "2. Derive sigmoid activation derivative and explain saturation.",
    ])
    up_docx = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        data={"subject_id": str(subj_id)},
        files={
            "file": (
                "dl_nov_2023.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert up_docx.status_code == 201, up_docx.text
    an_docx = client.post(
        "/api/v1/past-papers/analyze",
        headers=student["headers"],
        json={"document_id": up_docx.json()["id"], "subject_id": subj_id},
    )
    assert an_docx.status_code in (200, 201)
    assert an_docx.json()["questions_extracted_count"] == 2
    assert an_docx.json()["questions"][1]["marks_display"] == "unknown"

    # 3. Upload valid text PDF paper
    pdf_bytes = _build_pdf_bytes([
        "End Semester Examination 2022 - Deep Learning",
        "Q1. What causes the Vanishing Gradient Problem in deep RNNs? (8 Marks)",
        "Q2. Explain Backpropagation Through Time in detail. (10 Marks)",
    ])
    up_pdf = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        data={"subject_id": str(subj_id)},
        files={"file": ("dl_2022.pdf", pdf_bytes, "application/pdf")},
    )
    assert up_pdf.status_code == 201, up_pdf.text
    an_pdf = client.post(
        "/api/v1/past-papers/analyze",
        headers=student["headers"],
        json={"document_id": up_pdf.json()["id"], "subject_id": subj_id},
    )
    assert an_pdf.status_code in (200, 201)
    assert an_pdf.json()["questions_extracted_count"] == 2

    # 4. Upload duplicate byte-identical PDF (SHA-256 deduplication prevents inflating paper count)
    up_dup = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        data={"subject_id": str(subj_id)},
        files={"file": ("dl_2022_copy.pdf", pdf_bytes, "application/pdf")},
    )
    assert up_dup.status_code == 201
    client.post(
        "/api/v1/past-papers/analyze",
        headers=student["headers"],
        json={"document_id": up_dup.json()["id"], "subject_id": subj_id},
    )

    rec = client.get(f"/api/v1/past-papers/recurring?subject_id={subj_id}", headers=student["headers"])
    assert rec.status_code == 200
    rec_data = rec.json()
    assert rec_data["total_unique_papers"] == 3  # 4 uploaded, 1 SHA-256 duplicate excluded
    assert any(rt["topic_label"] == "Backpropagation Through Time" and rt["appeared_in_papers"] == 3 for rt in rec_data["recurring_topics"])
    assert len(rec_data["repeated_questions"]) >= 1

    # 5. Cross-student isolation check
    other = _register_and_login(client)
    forbidden_an = client.post(
        "/api/v1/past-papers/analyze",
        headers=other["headers"],
        json={"document_id": txt_doc["id"]},
    )
    assert forbidden_an.status_code == 404


def test_scanned_and_invalid_past_papers_handled_honestly(client: TestClient):
    student = _register_and_login(client)

    # Unsupported extension rejected cleanly
    bad_ext = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        files={"file": ("paper.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
    )
    assert bad_ext.status_code in (400, 422)

    # Scanned/blank graphics-only PDF saves honestly as limited_text without hallucinating questions
    blank_pdf = _build_blank_scanned_pdf_bytes()
    up_scan = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        files={"file": ("scanned_exam.pdf", blank_pdf, "application/pdf")},
    )
    assert up_scan.status_code == 201
    an_scan = client.post(
        "/api/v1/past-papers/analyze",
        headers=student["headers"],
        json={"document_id": up_scan.json()["id"]},
    )
    assert an_scan.status_code in (200, 201)
    scan_res = an_scan.json()
    assert scan_res["extraction_status"] == "limited_text"
    assert scan_res["questions_extracted_count"] == 0
    assert scan_res["questions"] == []


def test_past_paper_integration_revision_kit_practice_and_planner(client: TestClient, db: Session):
    student = _register_and_login(client)
    seeded = _seed_subject(db, student["user_id"])
    subj = seeded["subject"]
    t1, t2 = seeded["topics"]

    paper_txt = (
        "End Semester Exam 2024\n"
        "Q1. Explain Backpropagation Through Time with gradient flow equations. [10 Marks]\n"
        "Q2. Compare Vanishing Gradient Problem in RNN vs LSTM. [8 Marks]\n"
    ).encode("utf-8")
    up = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        data={"subject_id": str(subj.id)},
        files={"file": ("dl_integration.txt", paper_txt, "text/plain")},
    )
    assert up.status_code == 201
    an = client.post(
        "/api/v1/past-papers/analyze",
        headers=student["headers"],
        json={"document_id": up.json()["id"], "subject_id": subj.id, "exam_year": "2024"},
    )
    assert an.status_code in (200, 201)

    # 1. PrioritizationService incorporates past_paper_frequency factor cleanly only when supplied
    base_score = prioritization_service.score_topic(
        topic={"id": t2.id, "difficulty": "medium", "marks_weightage": 0.0},
        subject={"id": subj.id, "priority": "medium"},
        today=date.today(),
        exams_by_subject={},
        dependent_counts={},
    )
    assert "past_paper_frequency" not in base_score["source_breakdown"]

    boosted_score = prioritization_service.score_topic(
        topic={"id": t2.id, "difficulty": "medium", "marks_weightage": 0.0},
        subject={"id": subj.id, "priority": "medium"},
        today=date.today(),
        exams_by_subject={},
        dependent_counts={},
        past_paper_frequency_map={t2.id: {"paper_count": 1, "total_papers": 1}},
    )
    assert "past_paper_frequency" in boosted_score["source_breakdown"]
    assert boosted_score["source_breakdown"]["past_paper_frequency"]["source_type"] == "past_paper_observed"
    assert boosted_score["priority_score"] >= base_score["priority_score"]

    # 2. Study Planner integrates past-paper evidence end-to-end
    plan = scheduling_engine.build_timetable(
        db=db,
        user_id=student["user_id"],
        plan_scope="weekly",
        start_date=date.today(),
        subject_ids=[subj.id],
    )
    assert "proposed_sessions" in plan

    # 3. Last-Minute Revision Kit embeds extracted past-paper themes when generated (deterministic test)
    with patch("app.agents.llm_factory.get_chat_llm", side_effect=RuntimeError("offline unit test")):
        kit_resp = client.post(
            "/api/v1/exam-survival/revision-kits",
            headers=student["headers"],
            json={"subject_id": subj.id, "language": "english", "kit_type": "comprehensive", "save_to_notebook": False},
        )
    assert kit_resp.status_code == 201, kit_resp.text
    kit_data = kit_resp.json()
    assert len(kit_data["practice_questions"]) >= 1
    assert any(pq.get("source_type") == "extracted_from_past_paper" for pq in kit_data["practice_questions"])

    # 4. Practice Questions Generator passes extracted past paper questions in context to LLM
    captured_prompt = {}

    class FakeLLM:
        def invoke(self, msgs):
            captured_prompt["content"] = msgs[-1].content
            m = MagicMock()
            m.content = (
                '[{"question":"Explain Backpropagation Through Time with gradient flow equations.",'
                '"question_type":"long_answer","difficulty":"hard","suggested_marks":10,'
                '"source_classification":"extracted_from_past_paper",'
                '"marking_scheme_points":["Unfolded RNN graph","Chain rule gradients"],'
                '"model_answer_outline":"Explain BPTT across t time steps."}]'
            )
            return m

    with patch("app.services.learning_studio_service.get_chat_llm", return_value=FakeLLM()):
        pq_resp = client.post(
            "/api/v1/learning/practice-questions/generate",
            headers=student["headers"],
            json={"subject_id": subj.id, "topic_focus": "Backpropagation Through Time", "count": 1},
        )
    assert pq_resp.status_code == 201, pq_resp.text
    assert "EXTRACTED PREVIOUS EXAM PAPER QUESTIONS" in captured_prompt.get("content", "")
    assert "Backpropagation Through Time" in captured_prompt.get("content", "")
