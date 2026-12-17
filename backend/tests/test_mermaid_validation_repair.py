"""
Backend Regression Tests for Mermaid Extraction, Normalization, Bounded Repair,
Gemini Prompt Hardening, Question Validator, AI Tutor, Exam Survival & PDF Export.
Strictly uses studyorbit_test_db.
"""

import io
import uuid
from unittest.mock import MagicMock, patch

from pypdf import PdfReader
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agents.question_validator import question_validator
from app.models.student_profile import StudentSubject
from app.models.user import User
from app.utils.mermaid_utils import (
    extract_and_normalize_mermaid,
    normalize_and_repair_mermaid,
    sanitize_markdown_mermaid_blocks,
)


def test_mermaid_utils_extracts_exact_reported_rnn_caption_and_quotes_labels():
    reported_broken = "\n".join(
        [
            "flowchart TD",
            "    X[Input x_t] --> H[Hidden State h_t]",
            "    H_prev[Hidden State h_t-1] --> H",
            "    H --> Y[Output y_t]",
            "    H --> H_next[Hidden State h_t+1]",
            "",
            "    *Figure: The recurrent loop where the hidden",
            "    state is updated based on current input and previous state.*",
        ]
    )

    ok, clean, err, cap = normalize_and_repair_mermaid(reported_broken)
    assert ok is True, f"Expected RNN diagram to repair cleanly, got error: {err}"
    assert err is None
    assert "*Figure:" not in clean
    assert 'X["Input x_t"]' in clean
    assert 'H_prev["Hidden State h_t-1"]' in clean
    assert 'H_next["Hidden State h_t+1"]' in clean
    assert cap is not None and "recurrent loop" in cap.lower()


def test_mermaid_utils_preserves_valid_comments_and_blocks_xss():
    valid_with_comment = "\n".join(
        [
            "flowchart TD",
            "    %% Keep this valid Mermaid comment",
            "    A[\"Input\"] --> B[\"Conv2D\"]",
            "    B --> C[\"Pool\"]",
        ]
    )
    res = extract_and_normalize_mermaid(valid_with_comment)
    assert "%% Keep this valid Mermaid comment" in res["mermaid_syntax"]
    assert res["security_error"] is None

    malicious = "flowchart TD\n  A[\"<script>alert(1)</script>\"] --> B[\"javascript:void(0)\"]"
    ok, _clean, err, _cap = normalize_and_repair_mermaid(malicious)
    assert ok is False
    assert err is not None and "security" in err.lower()


def test_sanitize_markdown_mermaid_blocks_handles_unclosed_fence_and_captions():
    md = "\n".join(
        [
            "# CNN Architecture",
            "",
            "```mermaid",
            "flowchart TD",
            "  I[Input Image 28x28] --> C[Convolution 3x3]",
            "  C --> P[MaxPooling 2x2]",
            "  *Figure: Basic CNN feature extraction flow.*",
            "",
            "## Complexity Analysis",
            "Runtime depends on kernel dimensions.",
        ]
    )
    sanitized = sanitize_markdown_mermaid_blocks(md)
    assert "```mermaid\nflowchart TD" in sanitized
    assert "*Figure: Basic CNN feature extraction flow.*" in sanitized
    # Caption appears AFTER closing fence, never inside
    mermaid_seg = sanitized.split("```mermaid", 1)[1].split("```", 1)[0]
    assert "*Figure:" not in mermaid_seg
    assert "## Complexity Analysis" in sanitized


def test_question_validator_handles_diagram_questions_without_unpack_error():
    q = {
        "question_type": "diagram",
        "prompt_text": "Draw the RNN recurrent feedback cell.",
        "diagram_mermaid": "flowchart TD\n  X[Input x_t] --> H[Hidden State h_t]\n  *Figure: RNN loop*",
        "correct_answer": {"model_answer": "Hidden state receives both x_t and h_{t-1}."},
        "answer_explanation": "Recurrent links preserve temporal state.",
        "marks": 5.0,
    }
    ok, norm_q, errs = question_validator.validate_single_question(q)
    assert ok is True, errs
    assert norm_q is not None
    assert norm_q["diagram_mermaid"] is not None
    assert "*Figure:" not in norm_q["diagram_mermaid"]


@pytest.fixture
def mmd_student(client: TestClient, db: Session):
    email = f"mmd_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "MermaidPassword123!"
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Mermaid Test Student", "password": pwd},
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
    db.commit()
    return {"headers": headers, "user_id": user.id, "subject_id": subj.id}


def test_notes_generation_sanitizes_embedded_figure_caption_and_pdf_renders_summary(
    client: TestClient, mmd_student
):
    headers = mmd_student["headers"]
    captured_prompts = []

    def _fake_note_llm(msgs):
        captured_prompts.append("\n".join(str(m.content) for m in msgs))
        return MagicMock(
            content="\n".join(
                [
                    "# RNN Notes",
                    "",
                    "```mermaid",
                    "flowchart TD",
                    "    X[Input x_t] --> H[Hidden State h_t]",
                    "    H_prev[Hidden State h_t-1] --> H",
                    "    H --> Y[Output y_t]",
                    "",
                    "    *Figure: Recurrent loop with hidden state*",
                    "```",
                ]
            )
        )

    with patch("app.services.learning_studio_service.get_chat_llm") as mock_llm:
        mock_llm.return_value.invoke.side_effect = _fake_note_llm
        gen = client.post(
            "/api/v1/learning/notes/generate",
            json={
                "note_type": "detailed_exam",
                "subject_id": mmd_student["subject_id"],
                "custom_topic": "RNN Architecture",
                "language": "en",
                "include_diagrams": True,
                "save_to_notebook": True,
            },
            headers=headers,
        )

    assert gen.status_code == 200
    note = gen.json()
    # Prompt explicitly prohibits captions inside mermaid fence
    assert "NEVER place headings, bullet points" in captured_prompts[0]
    # Persisted note moved *Figure:...* cleanly outside closing ```
    m_block = note["content_markdown"].split("```mermaid", 1)[1].split("```", 1)[0]
    assert "*Figure:" not in m_block
    assert "Recurrent loop with hidden state" in note["content_markdown"]

    # Export A4 PDF of note containing malformed/repaired RNN block
    exp = client.post(
        "/api/v1/learning/exports",
        json={"source_type": "note", "source_id": note["id"], "export_format": "pdf"},
        headers=headers,
    )
    assert exp.status_code == 201
    dl = client.get(f"/api/v1/learning/exports/{exp.json()['id']}/download", headers=headers)
    assert dl.status_code == 200
    reader = PdfReader(io.BytesIO(dl.content))
    txt = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert "Diagram Flow Summary" in txt
    assert "Hidden State h_t" in txt


def test_repair_or_regenerate_diagram_endpoint_bounded_paths(client: TestClient, mmd_student):
    headers = mmd_student["headers"]

    # 1. Deterministic repair path works without invoking AI
    det_resp = client.post(
        "/api/v1/learning/diagrams/repair",
        json={
            "mermaid_syntax": "flowchart TD\n  A[Input x_t] --> B[Hidden h_t-1]\n  *Figure: Deterministic fix*",
            "allow_ai_regeneration": True,
        },
        headers=headers,
    )
    assert det_resp.status_code == 200
    det_data = det_resp.json()
    assert det_data["is_valid"] is True
    assert det_data["repaired"] is True
    assert det_data["repair_mode"] == "deterministic_repair"
    assert "*Figure:" not in det_data["mermaid_syntax"]

    # 2. Bounded single-shot AI regeneration fallback when deterministic repair fails
    with patch("app.services.learning_studio_service.get_chat_llm") as mock_ai:
        mock_ai.return_value.invoke.return_value = MagicMock(
            content='{"mermaid_syntax":"flowchart TD\\n  S[\\"Start\\"] --> E[\\"End\\"]","text_alternative":"Start to End"}'
        )
        ai_resp = client.post(
            "/api/v1/learning/diagrams/repair",
            json={
                "mermaid_syntax": "not_a_mermaid_header",
                "context_hint": "RNN Process Flow",
                "allow_ai_regeneration": True,
            },
            headers=headers,
        )
        assert mock_ai.return_value.invoke.call_count == 1
    assert ai_resp.status_code == 200
    ai_data = ai_resp.json()
    assert ai_data["is_valid"] is True
    assert ai_data["repaired"] is True
    assert ai_data["repair_mode"] == "ai_regenerated"

    # 3. Unrepairable input without AI returns honest unrepairable status
    fail_resp = client.post(
        "/api/v1/learning/diagrams/repair",
        json={
            "mermaid_syntax": "invalid_header_only",
            "allow_ai_regeneration": False,
        },
        headers=headers,
    )
    assert fail_resp.status_code == 200
    assert fail_resp.json()["is_valid"] is False
    assert fail_resp.json()["repaired"] is False
    assert fail_resp.json()["repair_mode"] == "unrepairable"


def test_mermaid_repairs_nested_nn_parens_and_system_subgraphs_and_tutor_regenerate_sanitizes(
    client: TestClient, mmd_student
):
    nn_raw = "\n".join(
        [
            "flowchart LR",
            "  x1((x1)) -->|w1, b1| h1(Hidden Neuron a=f(z))",
            "  subgraph Backend Layer (FastAPI + LangGraph)",
            "    API[FastAPI API] --> DB[(PostgreSQL)]",
            "  end",
        ]
    )
    ok, clean, err, _cap = normalize_and_repair_mermaid(nn_raw)
    assert ok is True, err
    assert 'h1("Hidden Neuron a=f(z)")' in clean
    assert 'subgraph "Backend Layer (FastAPI + LangGraph)"' in clean

    headers = mmd_student["headers"]
    conv_res = client.post(
        "/api/v1/tutor/conversations",
        json={"title": "CNN Architecture Chat", "subject_id": mmd_student["subject_id"]},
        headers=headers,
    )
    assert conv_res.status_code == 201
    cid = conv_res.json()["id"]

    cnn_reply = "\n".join(
        [
            "### CNN Overview",
            "",
            "```mermaid",
            "flowchart TD",
            "  I[Input Image 28x28] --> C1[Conv2D (3x3, ReLU)]",
            "  C1 --> P1[MaxPool (2x2)]",
            "  *Figure: CNN layers*",
            "```",
        ]
    )
    with patch("app.services.tutor_service.get_chat_llm") as mock_llm:
        mock_llm.return_value.invoke.return_value = MagicMock(content=cnn_reply)
        send_res = client.post(
            f"/api/v1/tutor/conversations/{cid}/messages",
            json={"message": "Explain CNN architecture with a diagram", "include_diagram": True},
            headers=headers,
        )
        assert send_res.status_code == 200

        regen_res = client.post(
            f"/api/v1/tutor/conversations/{cid}/regenerate",
            headers=headers,
        )
        assert regen_res.status_code == 200
        regen_content = regen_res.json()["assistant_message"]["content"]
        mermaid_seg = regen_content.split("```mermaid", 1)[1].split("```", 1)[0]
        assert "*Figure:" not in mermaid_seg
        assert 'C1["Conv2D (3x3, ReLU)"]' in mermaid_seg
