"""
Phase 12 Security, Rate Limiting, RAG Caching & Performance Test Suite.

Covers:
- Global HTTP security headers
- Expired/invalid JWT rejection & Admin 403 RBAC isolation
- Cross-student ownership isolation (documents, AI tutor, notifications)
- Validation error secret/input scrubbing
- Document upload magic-byte & path-traversal containment
- IP-scoped (/auth/login) and User-scoped (/documents/upload, /tutor/.../messages) rate limiting (HTTP 429 + Retry-After)
- User-scoped RAG retrieval cache isolation & invalidation on ingest/delete
- Batched admin endpoints & deterministic StudentProfile.subjects ordering
- Production SECRET_KEY hardening validation
"""

from datetime import datetime, timedelta, timezone
import uuid
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.api.deps import reset_rate_limits
from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models.academic import DocumentChunk, UploadedDocument
from app.models.scheduling import Notification
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.user import User
from app.services.document_service import document_service
from app.services.rag_service import rag_service


def _create_user_and_login(
    client: TestClient, *, role: str = "student", onboarding_completed: bool = True
) -> dict:
    hx = uuid.uuid4().hex[:8]
    email = f"p12.{role}.{hx}@studyorbit.ai"
    password = "StrongPassword123!"
    db = SessionLocal()
    try:
        user = User(
            email=email,
            full_name=f"P12 {role.title()} {hx}",
            hashed_password=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        if role == "student":
            prof = StudentProfile(
                user_id=user.id,
                course="B.Tech CSE",
                university="Test University",
                semester="Semester 7",
                onboarding_completed=onboarding_completed,
            )
            db.add(prof)
            db.commit()
            db.refresh(prof)
            db.add_all(
                [
                    StudentSubject(
                        user_id=user.id,
                        profile_id=prof.id,
                        code="CS401",
                        name="Distributed Systems",
                        credits=4,
                        difficulty="hard",
                    ),
                    StudentSubject(
                        user_id=user.id,
                        profile_id=prof.id,
                        code="CS402",
                        name="Compiler Design",
                        credits=4,
                        difficulty="medium",
                    ),
                ]
            )
            db.commit()

        user_id = user.id
    finally:
        db.close()

    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    reset_rate_limits()
    return {
        "user_id": user_id,
        "email": email,
        "headers": {"Authorization": f"Bearer {token}"},
    }


def test_security_headers_and_validation_input_redaction(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in (res.headers.get("Permissions-Policy") or "")
    assert res.headers.get("Cross-Origin-Opener-Policy") == "same-origin"

    # Invalid payload must never echo back raw password/secret input inside validation details
    sentinel = "SUPER_SECRET_SENTINEL_999"
    bad_res = client.post(
        "/api/v1/auth/login",
        json={"email": "not-an-email", "password": sentinel},
    )
    assert bad_res.status_code == 422
    assert sentinel not in bad_res.text


def test_jwt_validation_rbac_and_cross_student_ownership(client: TestClient):
    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": "1",
            "role": "student",
            "type": "access",
            "iss": "studyorbit-auth",
            "iat": datetime.now(timezone.utc) - timedelta(hours=2),
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
        },
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert client.get(
        "/api/v1/documents", headers={"Authorization": f"Bearer {expired_token}"}
    ).status_code == 401
    assert client.get(
        "/api/v1/documents", headers={"Authorization": "Bearer invalid.jwt.token"}
    ).status_code == 401

    student_a = _create_user_and_login(client, role="student")
    student_b = _create_user_and_login(client, role="student")

    # Strict RBAC: student cannot call admin endpoints
    assert client.get("/api/v1/admin/users", headers=student_a["headers"]).status_code == 403
    assert (
        client.get("/api/v1/admin/dashboard-analytics", headers=student_a["headers"]).status_code
        == 403
    )

    # Student A uploads TXT document; Student B cannot download or delete it
    up_res = client.post(
        "/api/v1/documents/upload",
        headers=student_a["headers"],
        files={"file": ("notes.txt", b"Distributed Consensus Raft Paxos Study Guide", "text/plain")},
    )
    assert up_res.status_code == 201, up_res.text
    doc_id = up_res.json()["id"]

    assert (
        client.get(f"/api/v1/documents/{doc_id}/download", headers=student_b["headers"]).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/documents/{doc_id}", headers=student_b["headers"]).status_code
        == 404
    )

    # Student A creates Tutor conversation; Student B cannot read it
    conv_res = client.post(
        "/api/v1/tutor/conversations",
        headers=student_a["headers"],
        json={"title": "Private Study Session"},
    )
    assert conv_res.status_code == 201, conv_res.text
    conv_id = conv_res.json()["id"]
    assert (
        client.get(f"/api/v1/tutor/conversations/{conv_id}", headers=student_b["headers"]).status_code
        == 404
    )

    # Student B cannot read/modify Student A's notification
    db = SessionLocal()
    try:
        notif = Notification(
            user_id=student_a["user_id"],
            notification_type="study_reminder",
            title="Study Session Due",
            message="Private reminder",
            is_read=False,
        )
        db.add(notif)
        db.commit()
        db.refresh(notif)
        notif_id = notif.id
    finally:
        db.close()

    assert (
        client.post(f"/api/v1/notifications/{notif_id}/read", headers=student_b["headers"]).status_code
        == 404
    )


def test_document_upload_security_magic_bytes_and_path_traversal(client: TestClient):
    student = _create_user_and_login(client, role="student")

    # Path traversal resolution must be blocked
    with pytest.raises(AppException) as exc_info:
        document_service.resolve_safe_file_path("../../etc/passwd")
    assert exc_info.value.status_code in (400, 403)

    # Disallowed extension (.exe) must fail
    bad_ext = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Spoofed PDF magic bytes must fail
    spoof_pdf = client.post(
        "/api/v1/documents/upload",
        headers=student["headers"],
        files={"file": ("fake.pdf", b"NOT_A_REAL_PDF_HEADER", "application/pdf")},
    )
    assert spoof_pdf.status_code == 400


def test_rate_limiting_ip_and_user_scoped_isolation(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    # 1. IP-scoped /auth/login limit (15 requests/60s)
    reset_rate_limits()
    for _ in range(15):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent.rate@studyorbit.ai", "password": "WrongPassword123!"},
        )
        assert r.status_code == 401
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent.rate@studyorbit.ai", "password": "WrongPassword123!"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers.get("Retry-After", "0")) >= 1

    # 2. User-scoped /documents/upload limit (User A hitting 429 must not block User B)
    reset_rate_limits()
    user_a = _create_user_and_login(client, role="student")
    user_b = _create_user_and_login(client, role="student")

    for i in range(15):
        r = client.post(
            "/api/v1/documents/upload",
            headers=user_a["headers"],
            files={"file": (f"note_{i}.txt", f"Unique content #{i} {uuid.uuid4().hex}".encode(), "text/plain")},
        )
        assert r.status_code == 201, r.text

    blocked_a = client.post(
        "/api/v1/documents/upload",
        headers=user_a["headers"],
        files={"file": ("note_16.txt", b"Sixteenth upload", "text/plain")},
    )
    assert blocked_a.status_code == 429
    assert int(blocked_a.headers.get("Retry-After", "0")) >= 1

    # User B should still succeed cleanly
    ok_b = client.post(
        "/api/v1/documents/upload",
        headers=user_b["headers"],
        files={"file": ("user_b.txt", b"User B separate quota", "text/plain")},
    )
    assert ok_b.status_code == 201, ok_b.text

    # 3. Tutor send message rate limit (25/60s) fires before handler execution on 26th call
    reset_rate_limits()
    conv = client.post(
        "/api/v1/tutor/conversations",
        headers=user_b["headers"],
        json={"title": "Rate Limit Tutor"},
    ).json()
    from app.services.tutor_service import tutor_service

    monkeypatch.setattr(
        tutor_service,
        "send_message",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("should stop at 429")),
    )
    # Trigger 25 lightweight mocked calls using a clean stub first
    monkeypatch.setattr(
        tutor_service,
        "send_message",
        lambda **kwargs: {
            "conversation": {
                "id": conv["id"],
                "user_id": user_b["user_id"],
                "title": "Rate Limit Tutor",
                "teaching_mode": "concept_learning",
                "preferred_language": "en",
                "source_mode": "hybrid",
                "use_personal_context": True,
                "is_pinned": False,
                "is_archived": False,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
            "user_message": {
                "id": 1,
                "conversation_id": conv["id"],
                "role": "user",
                "content": "hi",
                "status": "completed",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "duration_ms": 1,
                "created_at": datetime.now(timezone.utc),
                "citations": [],
            },
            "assistant_message": {
                "id": 2,
                "conversation_id": conv["id"],
                "role": "assistant",
                "content": "hello",
                "status": "completed",
                "prompt_tokens": 1,
                "completion_tokens": 1,
                "total_tokens": 2,
                "duration_ms": 1,
                "created_at": datetime.now(timezone.utc),
                "citations": [],
            },
        },
    )
    for _ in range(25):
        ok_msg = client.post(
            f"/api/v1/tutor/conversations/{conv['id']}/messages",
            headers=user_b["headers"],
            json={"message": "Explain Raft"},
        )
        assert ok_msg.status_code == 200, ok_msg.text

    blocked_tutor = client.post(
        f"/api/v1/tutor/conversations/{conv['id']}/messages",
        headers=user_b["headers"],
        json={"message": "26th call"},
    )
    assert blocked_tutor.status_code == 429
    assert int(blocked_tutor.headers.get("Retry-After", "0")) >= 1


def test_rag_cache_isolation_and_invalidation(monkeypatch: pytest.MonkeyPatch):
    db = SessionLocal()
    try:
        hx = uuid.uuid4().hex[:8]
        u1 = User(email=f"rag1.{hx}@studyorbit.ai", full_name="Rag One", hashed_password="h", role="student", is_active=True)
        u2 = User(email=f"rag2.{hx}@studyorbit.ai", full_name="Rag Two", hashed_password="h", role="student", is_active=True)
        db.add_all([u1, u2])
        db.commit()
        db.refresh(u1)
        db.refresh(u2)

        doc1 = UploadedDocument(
            user_id=u1.id,
            filename="u1_raft.txt",
            stored_filename=f"u1_{hx}.txt",
            file_path=f"u1_{hx}.txt",
            file_type="txt",
            mime_type="text/plain",
            file_size_bytes=120,
            file_hash=uuid.uuid4().hex,
            status="indexed",
        )
        doc2 = UploadedDocument(
            user_id=u2.id,
            filename="u2_security.txt",
            stored_filename=f"u2_{hx}.txt",
            file_path=f"u2_{hx}.txt",
            file_type="txt",
            mime_type="text/plain",
            file_size_bytes=120,
            file_hash=uuid.uuid4().hex,
            status="indexed",
        )
        db.add_all([doc1, doc2])
        db.commit()
        db.refresh(doc1)
        db.refresh(doc2)

        db.add_all(
            [
                DocumentChunk(
                    document_id=doc1.id,
                    user_id=u1.id,
                    chunk_index=0,
                    page_number=1,
                    content="Raft consensus leader election heartbeat timeout term.",
                    char_count=55,
                    token_count=7,
                ),
                DocumentChunk(
                    document_id=doc2.id,
                    user_id=u2.id,
                    chunk_index=0,
                    page_number=1,
                    content="RSA asymmetric cryptography public key modulus.",
                    char_count=47,
                    token_count=6,
                ),
            ]
        )
        db.commit()

        # Disable remote Gemini embedding HTTP call during deterministic unit test
        monkeypatch.setattr(rag_service, "embed_text", lambda text: (None, "postgresql_fts_only"))
        rag_service.invalidate_user_cache(u1.id)
        rag_service.invalidate_user_cache(u2.id)

        rows1, method1 = rag_service.hybrid_retrieve(db=db, user_id=u1.id, query="Raft consensus", limit=4)
        assert len(rows1) == 1
        assert "Raft consensus" in rows1[0]["content"]

        # Second identical call hits user_id=u1 cache with zero SQL queries
        query_count = 0

        def _count_sql(*_args, **_kwargs):
            nonlocal query_count
            query_count += 1

        event.listen(engine, "before_cursor_execute", _count_sql)
        try:
            rows1_cached, method1_cached = rag_service.hybrid_retrieve(
                db=db, user_id=u1.id, query="Raft consensus", limit=4
            )
        finally:
            event.remove(engine, "before_cursor_execute", _count_sql)

        assert query_count == 0
        assert method1_cached == method1
        assert rows1_cached == rows1

        # Cross-user cache isolation: User 2 querying the same string gets [] not User 1's docs
        rows2, _ = rag_service.hybrid_retrieve(db=db, user_id=u2.id, query="Raft consensus", limit=4)
        assert rows2 == []

        # Invalidation clears u1 cache cleanly
        rag_service.invalidate_user_cache(u1.id)
        event.listen(engine, "before_cursor_execute", _count_sql)
        try:
            rag_service.hybrid_retrieve(db=db, user_id=u1.id, query="Raft consensus", limit=4)
        finally:
            event.remove(engine, "before_cursor_execute", _count_sql)
        assert query_count >= 1
    finally:
        db.close()


def test_admin_batched_queries_and_deterministic_subject_ordering(client: TestClient):
    admin = _create_user_and_login(client, role="admin")
    s1 = _create_user_and_login(client, role="student")
    _create_user_and_login(client, role="student")

    # Verify StudentProfile.subjects returns deterministic ID-ascending order
    db = SessionLocal()
    try:
        prof = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == s1["user_id"])
        ).scalar_one()
        codes = [sub.code for sub in prof.subjects]
        assert codes == ["CS401", "CS402"]
    finally:
        db.close()

    # Verify /admin/users and /admin/dashboard-analytics execute with bounded SQL query counts
    q_count = 0

    def _track_sql(*_args, **_kwargs):
        nonlocal q_count
        q_count += 1

    event.listen(engine, "before_cursor_execute", _track_sql)
    try:
        users_res = client.get("/api/v1/admin/users?limit=25", headers=admin["headers"])
        assert users_res.status_code == 200, users_res.text
        users_sql = q_count
        q_count = 0
        dash_res = client.get("/api/v1/admin/dashboard-analytics?days=30", headers=admin["headers"])
        assert dash_res.status_code == 200, dash_res.text
        dash_sql = q_count
    finally:
        event.remove(engine, "before_cursor_execute", _track_sql)

    assert users_sql <= 8, f"Expected batched user listing SQL count, saw {users_sql}"
    assert dash_sql <= 28, f"Expected aggregated dashboard analytics SQL count, saw {dash_sql}"


def test_production_secret_key_validation():
    with pytest.raises(ValueError):
        Settings(ENVIRONMENT="production", SECRET_KEY="change-this-default-secret")

    with pytest.raises(ValueError):
        Settings(ENVIRONMENT="production", SECRET_KEY="too-short-secret")

    cfg = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="a" * 48,
        EMAIL_VERIFICATION_REQUIRED=True,
    )
    assert cfg.SECRET_KEY == "a" * 48
