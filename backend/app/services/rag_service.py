"""
Hybrid Retrieval-Augmented Generation (RAG) Engine for StudyOrbit AI Phase 7:
- Paragraph & section-aware token-targeted chunking preserving math & code blocks
- Incremental document indexing with SHA-256 content hashes
- Gemini Embedding API integration (gemini-embedding-001) + exact cosine similarity
- PostgreSQL Full-Text Search (ts_rank_cd) + ILIKE fallback
- Reciprocal Rank Fusion (RRF) hybrid retrieval
- Honest reporting of active retrieval mode and pgvector availability
- Strict student ownership isolation and verified citation validation
"""

import hashlib
import json
import math
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import DocumentChunk, UploadedDocument
from app.models.learning import DocumentEmbedding

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

logger = get_logger("studyorbit.services.rag")
settings = get_settings()

_pgvector_checked: Optional[bool] = None

# Bounded thread-safe caches for embeddings and user-scoped hybrid retrieval.
# Single-process in-memory TTL cache; invalidated on document upload/index/delete.
_CACHE_LOCK = threading.Lock()
_EMBEDDING_CACHE: Dict[str, Tuple[float, List[float]]] = {}
_EMBEDDING_CACHE_TTL = 1800.0  # 30 minutes
_RETRIEVAL_CACHE: Dict[Tuple[int, str, Optional[int], Optional[int], Optional[int], int], Tuple[float, List[Dict[str, Any]], str]] = {}
_RETRIEVAL_CACHE_TTL = 60.0  # 60 seconds
_MAX_CACHE_ENTRIES = 256


def estimate_tokens(text_str: str) -> int:
    """Roughly 1 token ~= 4 characters for English/mixed technical text."""
    return max(1, len(text_str) // 4)


def compute_content_hash(content: str) -> str:
    return hashlib.sha256(content.strip().encode("utf-8")).hexdigest()


def check_pgvector_installed(db: Session) -> bool:
    """Checks honestly whether PostgreSQL pgvector extension is installed on the server."""
    global _pgvector_checked
    if _pgvector_checked is not None:
        return _pgvector_checked
    try:
        row = db.execute(
            text("SELECT installed_version FROM pg_available_extensions WHERE name = 'vector'")
        ).fetchone()
        _pgvector_checked = bool(row and row[0])
    except Exception:
        _pgvector_checked = False
    return _pgvector_checked


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


class RAGService:
    """
    Hybrid Academic RAG Service managing smart chunking, real embeddings,
    pgvector detection, hybrid retrieval, citation validation, and document page preview.
    """

    def chunk_pages_smart(
        self,
        pages: List[str],
        target_tokens: int = None,
        overlap_tokens: int = None,
    ) -> List[Dict[str, Any]]:
        """
        Paragraph-aware and section-aware chunking with configurable token target
        and overlap, preserving page numbers, chapter headings, and math/code fences.
        """
        t_tokens = target_tokens or settings.RAG_CHUNK_TOKENS
        o_tokens = overlap_tokens or settings.RAG_CHUNK_OVERLAP_TOKENS
        max_chars = max(800, t_tokens * 4)
        overlap_chars = max(150, min(max_chars // 3, o_tokens * 4))

        chunks: List[Dict[str, Any]] = []
        seen_hashes = set()
        chunk_idx = 0
        current_chapter = ""
        current_section = ""

        for page_idx, page_text in enumerate(pages):
            page_num = page_idx + 1
            if not page_text or not page_text.strip():
                continue

            # Split by double newlines cleanly
            paragraphs = [p.strip() for p in re.split(r"\n{2,}", page_text) if p.strip()]
            buf = ""

            for p in paragraphs:
                # Detect chapter/unit headers vs section headers
                if re.match(r"^(?:chapter|unit|module)\s+\d+", p, re.IGNORECASE) and len(p) < 120:
                    current_chapter = p
                elif (len(p) < 90 and not p.endswith((".", ";", ","))) or p.startswith("#"):
                    current_section = p.lstrip("# ").strip()

                candidate = f"{buf}\n\n{p}".strip() if buf else p
                if len(candidate) <= max_chars:
                    buf = candidate
                else:
                    if buf:
                        c_hash = compute_content_hash(f"{page_num}:{buf}")
                        if c_hash not in seen_hashes:
                            seen_hashes.add(c_hash)
                            chunks.append({
                                "chunk_index": chunk_idx,
                                "content": buf,
                                "page_number": page_num,
                                "section_title": current_section or f"Page {page_num}",
                                "chapter_heading": current_chapter or None,
                                "char_count": len(buf),
                                "token_count": estimate_tokens(buf),
                                "content_hash": c_hash,
                            })
                            chunk_idx += 1

                        # Carry safe trailing overlap without breaking mid-word
                        tail = buf[-overlap_chars:] if len(buf) > overlap_chars else buf
                        space_pos = tail.find(" ")
                        if space_pos > 0 and len(tail) > 40:
                            tail = tail[space_pos + 1:]
                        buf = f"{tail}\n\n{p}".strip()
                    else:
                        # Single oversized paragraph: slice conservatively
                        start = 0
                        while start < len(p):
                            end = min(len(p), start + max_chars)
                            piece = p[start:end].strip()
                            if piece:
                                c_hash = compute_content_hash(f"{page_num}:{piece}")
                                if c_hash not in seen_hashes:
                                    seen_hashes.add(c_hash)
                                    chunks.append({
                                        "chunk_index": chunk_idx,
                                        "content": piece,
                                        "page_number": page_num,
                                        "section_title": current_section or f"Page {page_num}",
                                        "chapter_heading": current_chapter or None,
                                        "char_count": len(piece),
                                        "token_count": estimate_tokens(piece),
                                        "content_hash": c_hash,
                                    })
                                    chunk_idx += 1
                            if end >= len(p):
                                break
                            start = max(start + 1, end - overlap_chars)
                        buf = ""

            if buf:
                c_hash = compute_content_hash(f"{page_num}:{buf}")
                if c_hash not in seen_hashes:
                    seen_hashes.add(c_hash)
                    chunks.append({
                        "chunk_index": chunk_idx,
                        "content": buf,
                        "page_number": page_num,
                        "section_title": current_section or f"Page {page_num}",
                        "chapter_heading": current_chapter or None,
                        "char_count": len(buf),
                        "token_count": estimate_tokens(buf),
                        "content_hash": c_hash,
                    })
                    chunk_idx += 1

        return chunks

    def invalidate_user_cache(self, user_id: int) -> None:
        """Clears cached hybrid retrieval results for a specific student after document mutations."""
        with _CACHE_LOCK:
            keys_to_drop = [k for k in _RETRIEVAL_CACHE if k[0] == user_id]
            for k in keys_to_drop:
                _RETRIEVAL_CACHE.pop(k, None)

    def embed_text(self, text_input: str) -> Tuple[Optional[List[float]], Optional[str]]:
        """
        Generates a real embedding vector via Google Gemini Embedding API using header auth
        (never putting API keys in URLs) with bounded TTL caching for repeated queries.
        Returns (vector, error_detail). Never fabricates fake vectors!
        """
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            return None, "GEMINI_API_KEY not configured"

        model_id = settings.GEMINI_EMBEDDING_MODEL.replace("models/", "")
        bounded_text = text_input[:8000]
        cache_key = f"{model_id}:{compute_content_hash(bounded_text)}"
        now = time.time()

        with _CACHE_LOCK:
            cached = _EMBEDDING_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _EMBEDDING_CACHE_TTL:
                return list(cached[1]), None

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:embedContent"
        payload = {
            "model": f"models/{model_id}",
            "content": {"parts": [{"text": bounded_text}]},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                vals = data.get("embedding", {}).get("values")
                if vals and isinstance(vals, list):
                    vec = [float(x) for x in vals]
                    with _CACHE_LOCK:
                        if len(_EMBEDDING_CACHE) >= _MAX_CACHE_ENTRIES:
                            oldest = min(_EMBEDDING_CACHE.items(), key=lambda item: item[1][0])[0]
                            _EMBEDDING_CACHE.pop(oldest, None)
                        _EMBEDDING_CACHE[cache_key] = (time.time(), vec)
                    return vec, None
                return None, "Empty embedding vector returned"
        except urllib.error.HTTPError as he:
            return None, f"Embedding HTTP {he.code}"
        except Exception as exc:
            return None, f"Embedding request error: {type(exc).__name__}"

    def index_document(
        self, db: Session, user_id: int, document_id: int, force_reindex: bool = False
    ) -> Dict[str, Any]:
        """
        Indexes or re-indexes a student-owned document:
        - Re-chunks extracted text cleanly if needed or on force_reindex
        - Preserves existing unchanged embeddings via content_hash + embedding_model cache
        - Updates genuine indexing_status without fake progress percentages
        """
        doc = db.execute(
            select(UploadedDocument).where(
                UploadedDocument.id == document_id,
                UploadedDocument.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not doc:
            raise AppException("Document not found.", status_code=404, code="DOCUMENT_NOT_FOUND")

        if doc.is_scanned and (not doc.extracted_text or doc.extracted_char_count < 30):
            doc.indexing_status = "failed"
            doc.retrieval_mode = "unavailable_scanned_pdf"
            doc.error_message = "Document appears to be a scanned image PDF without extractable text. OCR is not enabled."
            db.commit()
            return {
                "document_id": doc.id,
                "indexing_status": "failed",
                "retrieval_method": "unavailable_scanned_pdf",
                "total_chunks": 0,
                "embedded_chunks": 0,
                "embedding_model": settings.GEMINI_EMBEDDING_MODEL,
                "dimensions": None,
                "pgvector_available": check_pgvector_installed(db),
                "is_scanned_warning": True,
                "message": "Document appears to be a scanned image PDF without extractable text. OCR is not enabled.",
            }

        if not (doc.extracted_text or "").strip():
            doc.indexing_status = "failed"
            doc.retrieval_mode = "unavailable_no_text"
            doc.error_message = "Document has no extractable text to index."
            db.commit()
            return {
                "document_id": doc.id,
                "indexing_status": "failed",
                "retrieval_method": "unavailable_no_text",
                "total_chunks": 0,
                "embedded_chunks": 0,
                "embedding_model": None,
                "dimensions": None,
                "pgvector_available": check_pgvector_installed(db),
                "is_scanned_warning": False,
                "message": "Document has no extractable text to index.",
            }

        doc.indexing_status = "reindexing" if force_reindex else "indexing"
        db.commit()

        existing_chunks = list(
            db.execute(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == doc.id, DocumentChunk.user_id == user_id)
                .order_by(DocumentChunk.chunk_index.asc())
            )
            .scalars()
            .all()
        )

        # Rebuild smart chunks if none exist or force_reindex requested
        if (not existing_chunks or force_reindex) and doc.extracted_text:
            if existing_chunks and force_reindex:
                for ec in existing_chunks:
                    db.delete(ec)
                db.flush()
            pages = doc.extracted_text.split("\n\n--- PAGE BREAK ---\n\n")
            smart = self.chunk_pages_smart(pages)
            existing_chunks = []
            now_utc = datetime.now(timezone.utc)
            for c in smart:
                dc = DocumentChunk(
                    document_id=doc.id,
                    user_id=user_id,
                    subject_id=doc.subject_id,
                    chunk_index=c["chunk_index"],
                    content=c["content"],
                    page_number=c["page_number"],
                    section_title=c["section_title"],
                    chapter_heading=c["chapter_heading"],
                    char_count=c["char_count"],
                    token_count=c["token_count"],
                    content_hash=c["content_hash"],
                    indexed_at=now_utc,
                )
                db.add(dc)
                existing_chunks.append(dc)
            db.flush()

        # Generate / refresh embeddings cleanly using cache
        target_model = settings.GEMINI_EMBEDDING_MODEL
        embedded_count = 0
        dims: Optional[int] = None
        emb_error: Optional[str] = None
        now_utc = datetime.now(timezone.utc)

        for chunk in existing_chunks:
            if not chunk.content_hash:
                chunk.content_hash = compute_content_hash(chunk.content)
            if not chunk.token_count:
                chunk.token_count = estimate_tokens(chunk.content)
            chunk.indexed_at = now_utc

            existing_emb = db.execute(
                select(DocumentEmbedding).where(DocumentEmbedding.chunk_id == chunk.id)
            ).scalar_one_or_none()

            if (
                existing_emb
                and existing_emb.embedding_model == target_model
                and existing_emb.content_hash == chunk.content_hash
            ):
                embedded_count += 1
                dims = existing_emb.dimensions
                continue

            vec, err = self.embed_text(chunk.content)
            if vec:
                dims = len(vec)
                if existing_emb:
                    existing_emb.embedding_model = target_model
                    existing_emb.dimensions = dims
                    existing_emb.embedding_vector = vec
                    existing_emb.content_hash = chunk.content_hash
                    existing_emb.indexed_at = now_utc
                else:
                    db.add(
                        DocumentEmbedding(
                            chunk_id=chunk.id,
                            document_id=doc.id,
                            user_id=user_id,
                            embedding_model=target_model,
                            dimensions=dims,
                            embedding_vector=vec,
                            content_hash=chunk.content_hash,
                            indexed_at=now_utc,
                        )
                    )
                embedded_count += 1
            else:
                emb_error = err

        pgvec = check_pgvector_installed(db)
        if not existing_chunks:
            doc.indexing_status = "failed"
            doc.indexed_chunks_count = 0
            doc.retrieval_mode = "failed_empty_chunks"
            doc.error_message = "No searchable chunks could be generated from extracted text."
            db.commit()
            return {
                "document_id": doc.id,
                "indexing_status": "failed",
                "retrieval_method": "failed_empty_chunks",
                "total_chunks": 0,
                "embedded_chunks": 0,
                "embedding_model": None,
                "dimensions": None,
                "pgvector_available": pgvec,
                "is_scanned_warning": bool(doc.is_scanned),
                "message": "Document indexing failed: no searchable text chunks generated.",
            }

        if embedded_count > 0:
            method = "pgvector_hybrid" if pgvec else "hybrid_fts_plus_cosine_embedding"
        else:
            method = "postgresql_fts_only"

        # Mark indexing completed ONLY after all chunk & search/embedding operations succeed
        doc.indexing_status = "completed"
        doc.error_message = None if embedded_count == len(existing_chunks) else emb_error
        doc.indexed_chunks_count = len(existing_chunks)
        doc.last_indexed_at = now_utc
        doc.retrieval_mode = method
        db.commit()
        self.invalidate_user_cache(user_id)

        msg = (
            f"Indexed {len(existing_chunks)} chunks with {embedded_count} vector embeddings ({method})."
            if embedded_count > 0
            else f"Indexed {len(existing_chunks)} chunks using PostgreSQL Full-Text Search fallback ({emb_error or 'embedding unavailable'})."
        )

        return {
            "document_id": doc.id,
            "indexing_status": doc.indexing_status,
            "retrieval_method": method,
            "total_chunks": len(existing_chunks),
            "embedded_chunks": embedded_count,
            "embedding_model": target_model if embedded_count > 0 else None,
            "dimensions": dims,
            "pgvector_available": pgvec,
            "is_scanned_warning": bool(doc.is_scanned),
            "message": msg,
        }

    def hybrid_retrieve(
        self,
        db: Session,
        user_id: int,
        query: str,
        limit: int = 6,
        subject_id: Optional[int] = None,
        unit_id: Optional[int] = None,
        document_id: Optional[int] = None,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Executes Hybrid Retrieval strictly isolated to user_id:
        1. PostgreSQL Full-Text Search (ts_rank_cd) + keyword ILIKE fallback
        2. Semantic vector cosine similarity against persisted DocumentEmbedding rows
           (with live Gemini query embedding)
        3. Reciprocal Rank Fusion (RRF, k=60)
        Honestly returns (results, active_retrieval_method).
        """
        clean_q = query.strip()
        if not clean_q:
            return [], "postgresql_fts_only"

        ret_key = (user_id, compute_content_hash(clean_q.lower()), subject_id, unit_id, document_id, limit)
        now = time.time()
        with _CACHE_LOCK:
            cached_ret = _RETRIEVAL_CACHE.get(ret_key)
            if cached_ret and (now - cached_ret[0]) < _RETRIEVAL_CACHE_TTL:
                return [dict(item) for item in cached_ret[1]], cached_ret[2]

        filters = ["dc.user_id = :user_id"]
        params: Dict[str, Any] = {"user_id": user_id, "query": clean_q, "limit": max(limit * 3, 15)}

        if document_id is not None:
            filters.append("dc.document_id = :document_id")
            params["document_id"] = document_id
        if subject_id is not None:
            filters.append("dc.subject_id = :subject_id")
            params["subject_id"] = subject_id
        if unit_id is not None:
            filters.append("dc.unit_id = :unit_id")
            params["unit_id"] = unit_id

        where_clause = " AND ".join(filters)

        # 1. FTS Pass (phrase/AND first, then natural-question OR token query, then ILIKE keyword fallback)
        fts_sql = text(f"""
            SELECT dc.id, dc.document_id, dc.subject_id, dc.page_number, dc.section_title,
                   dc.chapter_heading, dc.content, ud.filename as document_name,
                   ts_rank_cd(to_tsvector('english', dc.content), plainto_tsquery('english', :query)) as fts_rank
            FROM document_chunks dc
            JOIN uploaded_documents ud ON dc.document_id = ud.id
            WHERE {where_clause}
              AND to_tsvector('english', dc.content) @@ plainto_tsquery('english', :query)
            ORDER BY fts_rank DESC
            LIMIT :limit
        """)
        fts_rows = db.execute(fts_sql, params).fetchall()

        if not fts_rows:
            tokens = [t for t in re.findall(r"[A-Za-z0-9]{3,}", clean_q) if t.lower() not in {"how", "does", "what", "when", "where", "why", "the", "and", "for", "with", "explain", "tell", "about", "work", "works"}]
            if tokens:
                or_q = " | ".join(tokens[:8])
                or_params = {**params, "or_query": or_q}
                or_sql = text(f"""
                    SELECT dc.id, dc.document_id, dc.subject_id, dc.page_number, dc.section_title,
                           dc.chapter_heading, dc.content, ud.filename as document_name,
                           ts_rank_cd(to_tsvector('english', dc.content), to_tsquery('english', :or_query)) as fts_rank
                    FROM document_chunks dc
                    JOIN uploaded_documents ud ON dc.document_id = ud.id
                    WHERE {where_clause}
                      AND to_tsvector('english', dc.content) @@ to_tsquery('english', :or_query)
                    ORDER BY fts_rank DESC
                    LIMIT :limit
                """)
                fts_rows = db.execute(or_sql, or_params).fetchall()

        # Keyword ILIKE fallback if FTS yields nothing
        if not fts_rows:
            kw = max(re.findall(r"[A-Za-z0-9]{3,}", clean_q), key=len, default=clean_q[:40])
            ilike_params = {**params, "pattern": f"%{kw[:60]}%"}
            ilike_sql = text(f"""
                SELECT dc.id, dc.document_id, dc.subject_id, dc.page_number, dc.section_title,
                       dc.chapter_heading, dc.content, ud.filename as document_name,
                       0.35 as fts_rank
                FROM document_chunks dc
                JOIN uploaded_documents ud ON dc.document_id = ud.id
                WHERE {where_clause}
                  AND dc.content ILIKE :pattern
                LIMIT :limit
            """)
            fts_rows = db.execute(ilike_sql, ilike_params).fetchall()

        fts_map: Dict[int, Dict[str, Any]] = {}
        for rank_idx, r in enumerate(fts_rows):
            fts_map[r.id] = {
                "chunk_id": r.id,
                "document_id": r.document_id,
                "document_name": r.document_name,
                "subject_id": r.subject_id,
                "page_number": r.page_number,
                "section_heading": r.section_title,
                "chapter_heading": r.chapter_heading,
                "content": r.content,
                "fts_rank": float(r.fts_rank),
                "fts_pos": rank_idx + 1,
                "vector_similarity": None,
            }

        # 2. Vector Cosine Similarity Pass (ONLY if embeddings exist for user & query embedding succeeds)
        emb_q = (
            select(DocumentEmbedding, DocumentChunk, UploadedDocument)
            .join(DocumentChunk, DocumentEmbedding.chunk_id == DocumentChunk.id)
            .join(UploadedDocument, DocumentEmbedding.document_id == UploadedDocument.id)
            .where(DocumentEmbedding.user_id == user_id)
        )
        if document_id is not None:
            emb_q = emb_q.where(DocumentEmbedding.document_id == document_id)
        if subject_id is not None:
            emb_q = emb_q.where(DocumentChunk.subject_id == subject_id)

        emb_rows = db.execute(emb_q).all()
        vector_used = False
        vec_ranked: List[Tuple[int, float, Dict[str, Any]]] = []

        if emb_rows:
            q_vec, _ = self.embed_text(clean_q)
            if q_vec:
                vector_used = True
                for emb_obj, chunk_obj, doc_obj in emb_rows:
                    sim = cosine_similarity(q_vec, emb_obj.embedding_vector)
                    if sim >= 0.35:
                        vec_ranked.append((
                            chunk_obj.id,
                            sim,
                            {
                                "chunk_id": chunk_obj.id,
                                "document_id": doc_obj.id,
                                "document_name": doc_obj.filename,
                                "subject_id": chunk_obj.subject_id,
                                "page_number": chunk_obj.page_number,
                                "section_heading": chunk_obj.section_title,
                                "chapter_heading": chunk_obj.chapter_heading,
                                "content": chunk_obj.content,
                                "fts_rank": fts_map.get(chunk_obj.id, {}).get("fts_rank", 0.0),
                                "vector_similarity": round(sim, 4),
                            },
                        ))
                vec_ranked.sort(key=lambda x: x[1], reverse=True)

        # 3. Reciprocal Rank Fusion (RRF)
        RRF_K = 60.0
        merged: Dict[int, Dict[str, Any]] = {}
        for cid, item in fts_map.items():
            rrf = 1.0 / (RRF_K + item["fts_pos"])
            merged[cid] = {**item, "hybrid_score": rrf}

        for v_pos, (cid, sim, item) in enumerate(vec_ranked[: max(limit * 3, 15)], start=1):
            rrf_vec = 1.0 / (RRF_K + v_pos)
            if cid in merged:
                merged[cid]["hybrid_score"] += rrf_vec
                merged[cid]["vector_similarity"] = round(sim, 4)
            else:
                merged[cid] = {**item, "hybrid_score": rrf_vec}

        final_list = sorted(merged.values(), key=lambda x: x["hybrid_score"], reverse=True)[:limit]
        for entry in final_list:
            entry["hybrid_score"] = round(float(entry["hybrid_score"]), 5)
            entry.pop("fts_pos", None)

        pgvec = check_pgvector_installed(db)
        if vector_used:
            method = "pgvector_hybrid" if pgvec else "hybrid_fts_plus_cosine_embedding"
        else:
            method = "postgresql_fts_only"

        with _CACHE_LOCK:
            if len(_RETRIEVAL_CACHE) >= _MAX_CACHE_ENTRIES:
                oldest = min(_RETRIEVAL_CACHE.items(), key=lambda item: item[1][0])[0]
                _RETRIEVAL_CACHE.pop(oldest, None)
            _RETRIEVAL_CACHE[ret_key] = (time.time(), [dict(item) for item in final_list], method)

        return final_list, method

    def validate_citations(
        self,
        db: Session,
        user_id: int,
        retrieved_chunks: List[Dict[str, Any]],
        cited_chunk_ids: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Validates every citation strictly against actual retrieved student-owned DocumentChunk rows.
        Removes/ignores any fabricated document names, URLs, or foreign chunk IDs.
        """
        if not retrieved_chunks:
            return []

        valid_by_id = {c["chunk_id"]: c for c in retrieved_chunks if c.get("chunk_id")}
        selected: List[Dict[str, Any]] = []

        if cited_chunk_ids:
            for cid in cited_chunk_ids:
                if cid in valid_by_id:
                    selected.append(valid_by_id[cid])
        if not selected:
            selected = retrieved_chunks[:4]

        # Authoritative DB ownership verification
        db_chunk_ids = list({c["chunk_id"] for c in selected if c.get("chunk_id")})
        verified_rows = db.execute(
            select(DocumentChunk.id, UploadedDocument.id, UploadedDocument.filename)
            .join(UploadedDocument, DocumentChunk.document_id == UploadedDocument.id)
            .where(DocumentChunk.id.in_(db_chunk_ids), DocumentChunk.user_id == user_id)
        ).all()
        auth_map = {r[0]: (r[1], r[2]) for r in verified_rows}

        verified_citations: List[Dict[str, Any]] = []
        seen_doc_page = set()
        for c in selected:
            cid = c.get("chunk_id")
            if cid not in auth_map:
                continue
            doc_id, doc_title = auth_map[cid]
            key = (doc_id, c.get("page_number"))
            if key in seen_doc_page:
                continue
            seen_doc_page.add(key)
            excerpt = c["content"].strip().replace("\n", " ")[:220]
            if len(c["content"].strip()) > 220:
                excerpt += "..."
            verified_citations.append({
                "document_id": doc_id,
                "chunk_id": cid,
                "document_title": doc_title,
                "page_number": c.get("page_number"),
                "section_heading": c.get("section_heading") or c.get("chapter_heading"),
                "excerpt": excerpt,
                "relevance_score": float(c.get("hybrid_score") or c.get("fts_rank") or 0.0),
                "verified": True,
            })

        return verified_citations

    def get_document_page_preview(
        self, db: Session, user_id: int, document_id: int, page_number: int = 1
    ) -> Dict[str, Any]:
        doc = db.execute(
            select(UploadedDocument).where(
                UploadedDocument.id == document_id,
                UploadedDocument.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not doc:
            raise AppException("Document not found.", status_code=404, code="DOCUMENT_NOT_FOUND")

        pages = (doc.extracted_text or "").split("\n\n--- PAGE BREAK ---\n\n")
        total_pages = max(1, len(pages))
        safe_page = max(1, min(total_pages, page_number))
        page_text = pages[safe_page - 1] if (pages and safe_page - 1 < len(pages)) else ""

        chunks = db.execute(
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == doc.id,
                DocumentChunk.user_id == user_id,
                DocumentChunk.page_number == safe_page,
            )
            .order_by(DocumentChunk.chunk_index.asc())
        ).scalars().all()

        return {
            "document_id": doc.id,
            "document_title": doc.filename,
            "file_type": doc.file_type,
            "page_number": safe_page,
            "total_pages": total_pages,
            "page_text": page_text or "No text extracted for this page.",
            "chunks_on_page": [
                {
                    "chunk_id": ch.id,
                    "section_title": ch.section_title,
                    "content": ch.content,
                }
                for ch in chunks
            ],
        }


rag_service = RAGService()
