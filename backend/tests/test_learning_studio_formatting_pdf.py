"""
Backend Regression Tests for Learning Studio Improvements:
- Exam-oriented note formats (short_revision, detailed_exam, important_qa, formula_sheet, last_minute)
- Marks formatting (2, 5, 10, 15, custom) and honest non-guarantee framing
- Cascading Subject / Unit / Topic filtering on notes library
- Pin, Edit, Duplicate, Delete, Flashcard creation, and A4 PDF Export preservation
  (headings, bullet/numbered lists, comparison tables, Unicode LaTeX equations, diagram flow summary,
   StudyOrbit AI branding, page numbers) strictly inside studyorbit_test_db.
"""

import io
import uuid
from unittest.mock import MagicMock, patch

from pypdf import PdfReader
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.academic import SubjectTopic, SubjectUnit
from app.models.student_profile import StudentSubject
from app.models.user import User


@pytest.fixture
def ls_student(client: TestClient, db: Session):
    email = f"ls_fmt_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "StudioPassword123!"
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Learning Studio Student", "password": pwd},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    user = db.query(User).filter(User.email == email).first()

    subj = StudentSubject(
        user_id=user.id,
        code="BTCS 704-18",
        name="Deep Learning",
        credits=4,
        syllabus_status="analyzed",
    )
    db.add(subj)
    db.flush()

    unit = SubjectUnit(
        user_id=user.id,
        subject_id=subj.id,
        unit_number=1,
        title="Gradient Optimization",
        estimated_hours=4.0,
    )
    db.add(unit)
    db.flush()

    topic = SubjectTopic(
        user_id=user.id,
        subject_id=subj.id,
        unit_id=unit.id,
        title="Adam Optimizer",
        estimated_minutes=45,
        order_index=1,
    )
    db.add(topic)
    db.commit()

    return {
        "headers": headers,
        "user_id": user.id,
        "subject_id": subj.id,
        "unit_id": unit.id,
        "topic_id": topic.id,
    }


@pytest.mark.parametrize(
    "note_type,exam_marks",
    [
        ("short_revision", 2),
        ("detailed_exam", 5),
        ("important_qa", 10),
        ("formula_sheet", 15),
        ("last_minute", 8),
    ],
)
def test_exam_oriented_note_formats_and_marks_generation(
    client: TestClient, ls_student, note_type: str, exam_marks: int
):
    headers = ls_student["headers"]
    captured_prompts = []

    def _fake_llm_invoke(messages):
        captured_prompts.append("\n".join(str(m.content) for m in messages))
        return MagicMock(
            content=(
                "# Adam Optimizer Notes\n\n"
                "## 1. Overview\n\n"
                "> **Definition — Adam:** Adaptive Moment Estimation combining momentum and RMSProp.\n\n"
                "$$m_t = \\beta_1 m_{t-1} + (1 - \\beta_1) g_t$$\n\n"
                "## Quick Revision Summary\n\n- Adapts learning rate per parameter.\n"
            )
        )

    with patch("app.services.learning_studio_service.get_chat_llm") as mock_get_llm:
        mock_get_llm.return_value.invoke.side_effect = _fake_llm_invoke
        resp = client.post(
            "/api/v1/learning/notes/generate",
            json={
                "note_type": note_type,
                "subject_id": ls_student["subject_id"],
                "unit_id": ls_student["unit_id"],
                "topic_id": ls_student["topic_id"],
                "language": "en",
                "note_length": "standard",
                "exam_marks": exam_marks,
                "include_diagrams": True,
                "include_examples": True,
                "include_formulas": True,
                "include_practice_questions": True,
                "include_revision_summary": True,
                "save_to_notebook": True,
            },
            headers=headers,
        )

    assert resp.status_code == 200, resp.text
    note = resp.json()
    assert note["note_type"] == note_type
    assert f"{exam_marks}_marks" in note["tags"]
    assert captured_prompts
    prompt_blob = captured_prompts[0]
    assert f"{exam_marks} Marks" in prompt_blob
    assert "NOT guaranteed" in prompt_blob or "NEVER claim" in prompt_blob

    # Filter saved notes by subject_id, unit_id, and note_type
    list_resp = client.get(
        f"/api/v1/learning/notes?subject_id={ls_student['subject_id']}&unit_id={ls_student['unit_id']}&note_type={note_type}",
        headers=headers,
    )
    assert list_resp.status_code == 200
    assert any(n["id"] == note["id"] for n in list_resp.json())


def test_note_crud_flashcards_and_rich_a4_pdf_export(client: TestClient, ls_student):
    headers = ls_student["headers"]
    rich_markdown = "\n".join(
        [
            "# Backpropagation & Optimization",
            "",
            "## 1. Chain Rule Foundations",
            "",
            "> **Definition — Backpropagation:** Exact reverse-mode automatic differentiation for neural weights.",
            "",
            "1. Compute forward activations $a^{(l)}$.",
            "2. Propagate error $\\delta^{(l)}$ backward.",
            "",
            "- **Bold keyword:** Gradient $\\nabla L = \\frac{\\partial L}{\\partial W}$",
            "- Learning rate $\\alpha \\le 0.01$ avoids divergence.",
            "",
            "| Optimizer | Update Rule | Memory Overhead |",
            "| :--- | :--- | :--- |",
            "| SGD | $w - \\alpha g$ | Low |",
            "| Adam | Adaptive moments | Medium |",
            "",
            "```mermaid",
            "flowchart TD",
            "  A[Forward Pass] --> B[Compute Loss]",
            "  B --> C[Backward Gradients]",
            "```",
            "",
            "*Figure: Forward and backward training pass.*",
            "",
            "$$\\sum_{i=1}^{n} (y_i - \\hat{y}_i)^2 \\approx 0$$",
        ]
    )

    create_resp = client.post(
        "/api/v1/learning/notes",
        json={
            "title": "Backpropagation Master Sheet",
            "note_type": "detailed_exam",
            "subject_id": ls_student["subject_id"],
            "unit_id": ls_student["unit_id"],
            "content_markdown": rich_markdown,
            "language": "en",
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    note_id = create_resp.json()["id"]

    # Pin, Edit, Duplicate
    pin_resp = client.patch(f"/api/v1/learning/notes/{note_id}", json={"is_pinned": True}, headers=headers)
    assert pin_resp.status_code == 200
    assert pin_resp.json()["is_pinned"] is True

    dup_resp = client.post(f"/api/v1/learning/notes/{note_id}/duplicate", headers=headers)
    assert dup_resp.status_code == 201
    dup_id = dup_resp.json()["id"]
    assert "(Copy)" in dup_resp.json()["title"]

    # Flashcard generation from note
    with patch("app.services.learning_studio_service.get_chat_llm") as mock_fc_llm:
        mock_fc_llm.return_value.invoke.return_value = MagicMock(
            content='[{"card_type":"concept","front_text":"What is Backprop?","back_text":"Reverse-mode differentiation.","difficulty":"medium"}]'
        )
        fc_resp = client.post(
            "/api/v1/learning/flashcards/generate",
            json={"note_id": note_id, "count": 1, "language": "en"},
            headers=headers,
        )
    assert fc_resp.status_code == 200
    assert fc_resp.json()["cards_count"] >= 1

    # Export A4 PDF and inspect extracted PDF structure & branding
    exp_resp = client.post(
        "/api/v1/learning/exports",
        json={"source_type": "note", "source_id": note_id, "export_format": "pdf"},
        headers=headers,
    )
    assert exp_resp.status_code == 201
    export_id = exp_resp.json()["id"]

    dl_resp = client.get(f"/api/v1/learning/exports/{export_id}/download", headers=headers)
    assert dl_resp.status_code == 200
    assert dl_resp.headers["content-type"] == "application/pdf"
    assert dl_resp.content.startswith(b"%PDF")

    reader = PdfReader(io.BytesIO(dl_resp.content))
    full_text = "\n".join((page.extract_text() or "") for page in reader.pages)
    assert "StudyOrbit AI" in full_text
    assert "Page 1" in full_text
    assert "Chain Rule Foundations" in full_text
    assert "Optimizer" in full_text and "Adaptive moments" in full_text
    assert "Diagram Flow Summary" in full_text
    assert "Forward Pass" in full_text and "Backward Gradients" in full_text
    assert "∑" in full_text or "≈" in full_text

    # Delete duplicate cleanly
    del_resp = client.delete(f"/api/v1/learning/notes/{dup_id}", headers=headers)
    assert del_resp.status_code == 204
