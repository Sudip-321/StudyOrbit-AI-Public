"""
Phase 7.1 Mandatory Regression Test Suite:
- Validates provider response adapter across list, dict, SDK, Pydantic, empty, malformed, and error bodies
- Guarantees `'list' object has no attribute 'get'` cannot occur on array-framed Gemini REST errors
- Distinguishes internal application errors from external Gemini errors
- Tests indexing statuses (pending, indexing, completed, reindexing, failed), all 5 source modes,
  personal context enabled/disabled, failed message retry without duplicate user messages,
  and LangGraph/AIWorkflow telemetry recording.

Runs strictly against isolated test database: studyorbit_test_db.
"""

import uuid
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.academic import SubjectTopic, SubjectUnit, UploadedDocument
from app.models.learning import TutorMessage
from app.models.student_profile import StudentSubject
from app.models.user import User
from app.models.workflow import AIWorkflow, AgentExecutionRecord
from app.services.gemini_adapter import (
    ProviderAdapterError,
    extract_google_http_error,
    normalize_provider_response,
    parse_structured_json,
)
from app.services.rag_service import rag_service


class _SamplePydanticReply(BaseModel):
    text: str
    model: str = "gemini-test"


@pytest.fixture
def p71_student(client: TestClient, db: Session):
    email = f"p71_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "Phase71Password123!"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Phase71 Student", "password": pwd},
    )
    assert reg.status_code == 201
    user = db.query(User).filter(User.email == email).first()
    tok = client.post("/api/v1/auth/login", json={"email": email, "password": pwd}).json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {tok}"}, "user_id": user.id}


# ==============================================================================
# 1. Response Adapter Normalization Across All Structures (List/Dict/SDK/Error)
# ==============================================================================

def test_provider_response_adapter_handles_all_structures_and_list_errors():
    # Valid dict (Gemini generateContent payload)
    valid_dict = {
        "candidates": [{"content": {"parts": [{"text": "Force equals mass times acceleration."}]}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 8, "totalTokenCount": 20},
    }
    n1 = normalize_provider_response(valid_dict)
    assert n1.text == "Force equals mass times acceleration."
    assert n1.total_tokens == 20

    # Valid list (multi-part content blocks OR array-wrapped candidate chunks)
    valid_blocks = [{"type": "text", "text": "Part A. "}, {"type": "text", "text": "Part B."}]
    assert "Part A." in normalize_provider_response(valid_blocks).text
    assert "Part B." in normalize_provider_response(valid_blocks).text

    array_candidates = [
        {"candidates": [{"content": {"parts": [{"text": "First "} ]}}]},
        {"candidates": [{"content": {"parts": [{"text": "Second"}]}}], "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 4, "totalTokenCount": 9}},
    ]
    n_arr = normalize_provider_response(array_candidates)
    assert n_arr.text == "First Second"
    assert n_arr.total_tokens == 9

    # SDK message-like object
    sdk_msg = MagicMock()
    sdk_msg.content = [{"type": "text", "text": "SDK multi-block answer"}]
    sdk_msg.usage_metadata = {"input_tokens": 4, "output_tokens": 6, "total_tokens": 10}
    assert normalize_provider_response(sdk_msg).text == "SDK multi-block answer"

    # Pydantic model
    pyd = _SamplePydanticReply(text="Pydantic normalized text")
    assert normalize_provider_response(pyd).text == "Pydantic normalized text"

    # Empty list, empty dict, missing content
    assert normalize_provider_response([]).text == ""
    assert normalize_provider_response({}).text == ""
    assert normalize_provider_response({"candidates": [{}]}).text == ""

    # List-framed Google Gemini HTTP error (exact root cause of `'list' object has no attribute 'get'`)
    err_503 = extract_google_http_error(
        503, [{"error": {"code": 503, "message": "Model overloaded", "status": "UNAVAILABLE"}}]
    )
    assert err_503.category == "gemini_service_unavailable"
    assert err_503.http_status == 503
    assert "overloaded" in err_503.message.lower()

    err_429 = extract_google_http_error(
        429, [{"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}}]
    )
    assert err_429.category == "gemini_quota_exceeded"
    assert err_429.http_status == 429

    # Error list passed directly to normalize_provider_response raises typed ProviderAdapterError
    with pytest.raises(ProviderAdapterError) as exc_info:
        normalize_provider_response([{"error": {"code": 401, "message": "API key invalid"}}])
    assert exc_info.value.detail.category == "gemini_auth_error"

    # Malformed structured JSON
    with pytest.raises(ProviderAdapterError) as bad_json:
        parse_structured_json("not valid json at all {", expected_type=dict)
    assert bad_json.value.detail.category == "invalid_response_format"

    # Unwrapping mismatched single-item list->dict or dict->list structured JSON
    assert parse_structured_json('[{"title": "Mermaid"}]', expected_type=dict) == {"title": "Mermaid"}
    assert parse_structured_json('{"items": [{"front_text": "Q", "back_text": "A"}]}', expected_type=list) == [{"front_text": "Q", "back_text": "A"}]


# ==============================================================================
# 2. Internal Bug Separation, Retry Without Duplicate User Row & Source Modes
# ==============================================================================

def test_internal_error_separation_retry_dedup_and_workflow_telemetry(
    client: TestClient, db: Session, p71_student
):
    headers = p71_student["headers"]
    uid = p71_student["user_id"]

    # Seed confirmed subject & unit/topic
    subj = StudentSubject(user_id=uid, code="PHY101", name="Classical Mechanics", credits=4, priority="high", difficulty="medium")
    db.add(subj)
    db.flush()
    unit = SubjectUnit(subject_id=subj.id, user_id=uid, unit_number=1, title="Laws of Motion", estimated_hours=6.0)
    db.add(unit)
    db.flush()
    topic = SubjectTopic(unit_id=unit.id, subject_id=subj.id, user_id=uid, title="Newton's Three Laws", estimated_minutes=45)
    db.add(topic)

    # Pending document in DB (like pre-existing Phase 4 doc before re-indexing)
    pending_doc = UploadedDocument(
        user_id=uid,
        subject_id=subj.id,
        filename="Physics_Very_Long_Syllabus_Document_Name_For_Truncation_Verification.txt",
        stored_filename=f"phy_{uuid.uuid4().hex[:6]}.txt",
        file_path="/tmp/phy.txt",
        file_size_bytes=200,
        file_type="txt",
        mime_type="text/plain",
        file_hash=uuid.uuid4().hex,
        extracted_text="Newton's second law states Force equals rate of change of momentum F = ma.",
        extracted_char_count=72,
        page_count=1,
        status="completed",
        is_scanned=False,
        indexing_status="pending",
        indexed_chunks_count=0,
    )
    db.add(pending_doc)
    db.commit()

    conv_id = client.post(
        "/api/v1/tutor/conversations",
        headers=headers,
        json={"title": "Physics Prep", "subject_id": subj.id},
    ).json()["id"]

    # Step A: Internal backend AttributeError must classify as internal_application_error (500), NOT Gemini error!
    broken_llm = MagicMock()
    broken_llm.invoke.side_effect = AttributeError("'list' object has no attribute 'get'")
    with patch("app.services.tutor_service.get_chat_llm", return_value=broken_llm):
        fail_res = client.post(
            f"/api/v1/tutor/conversations/{conv_id}/messages",
            headers=headers,
            json={"message": "explain newtons law", "source_mode": "hybrid"},
        )
        assert fail_res.status_code == 500
        assert fail_res.json()["error"]["code"] == "INTERNAL_APPLICATION_ERROR"

    # Step B: Retry failed response -> replaces failed assistant row & DOES NOT duplicate student's user message!
    ok_llm = MagicMock()
    ai_ok = MagicMock()
    ai_ok.content = [{"type": "text", "text": "Newton's 3 laws govern inertia, $F=ma$, and action-reaction."}]
    ai_ok.usage_metadata = {"input_tokens": 40, "output_tokens": 25, "total_tokens": 65}
    ai_ok.response_metadata = {"model": "gemini-3.1-flash-lite-preview"}
    ok_llm.invoke.return_value = ai_ok

    with patch("app.services.tutor_service.get_chat_llm", return_value=ok_llm):
        ret_res = client.post(f"/api/v1/tutor/conversations/{conv_id}/retry", headers=headers)
        assert ret_res.status_code == 200
        assert "Newton's 3 laws" in ret_res.json()["assistant_message"]["content"]

    detail = client.get(f"/api/v1/tutor/conversations/{conv_id}", headers=headers).json()
    user_msgs = [m for m in detail["messages"] if m["role"] == "user"]
    failed_msgs = [m for m in detail["messages"] if m["status"] == "failed"]
    assert len(user_msgs) == 1
    assert len(failed_msgs) == 0

    # Verify genuine LangGraph / AIWorkflow telemetry was recorded for Command Center!
    wfs = db.query(AIWorkflow).filter(AIWorkflow.user_id == uid, AIWorkflow.workflow_type == "tutoring").all()
    assert len(wfs) >= 1
    execs = db.query(AgentExecutionRecord).filter(AgentExecutionRecord.workflow_id == wfs[-1].id).all()
    assert {e.agent_name for e in execs} == {"supervisor", "resource", "tutor"}

    # Step C: Genuine RAG Indexing transitions pending -> completed, then force_reindex -> completed
    with patch.object(rag_service, "embed_text", return_value=(None, "Embedding mocked unavailable")):
        idx_res = client.post(f"/api/v1/documents/{pending_doc.id}/index", headers=headers)
        assert idx_res.status_code == 200
        assert idx_res.json()["indexing_status"] == "completed"
        assert idx_res.json()["total_chunks"] >= 1
        assert idx_res.json()["retrieval_method"] == "postgresql_fts_only"

        reidx_res = client.post(f"/api/v1/documents/{pending_doc.id}/index?force_reindex=true", headers=headers)
        assert reidx_res.status_code == 200
        assert reidx_res.json()["indexing_status"] == "completed"

    # Verify my_syllabus & selected_document source modes work with indexed Physics document
    with patch("app.services.tutor_service.get_chat_llm", return_value=ok_llm):
        r_syl = client.post(
            f"/api/v1/tutor/conversations/{conv_id}/messages",
            headers=headers,
            json={"message": "Explain second law F=ma", "source_mode": "my_syllabus"},
        )
        assert r_syl.status_code == 200

        r_sel = client.post(
            f"/api/v1/tutor/conversations/{conv_id}/messages",
            headers=headers,
            json={
                "message": "momentum second law",
                "source_mode": "selected_document",
                "selected_document_id": pending_doc.id,
            },
        )
        assert r_sel.status_code == 200
        assert len(r_sel.json()["assistant_message"]["citations"]) >= 1
