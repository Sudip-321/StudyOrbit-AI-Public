# Hybrid RAG Implementation Guide – StudyOrbit AI Phase 7

## 1. Transparent Retrieval Architecture

StudyOrbit AI inspects the live PostgreSQL server at runtime (`SELECT installed_version FROM pg_available_extensions WHERE name = 'vector'`).
- On the current Windows PostgreSQL server, `pgvector` is **not installed** (`pg_available_extensions` returns empty for `'vector'`).
- Accordingly, StudyOrbit AI **honestly detects and reports**:
  - `retrieval_method = "hybrid_fts_plus_cosine_embedding"` when real `gemini-embedding-001` vectors (`3072` dimensions) are indexed and fused with PostgreSQL FTS.
  - `retrieval_method = "postgresql_fts_only"` when documents have chunks indexed without vectors or embeddings are unavailable.
  - Never falsely claims `"pgvector"` is active when `pgvector_available=False`.

---

## 2. Smart Token-Targeted Chunking (`rag_service.chunk_pages_smart`)

1. **Page-Boundary Preservation**: Splits extracted text along `\n\n--- PAGE BREAK ---\n\n` markers so citations always map back to exact page numbers.
2. **Heading & Chapter Detection**: Detects patterns such as `Chapter X:`, `Unit X:`, `Module X:`, and numbered section headings (`1.2 ...`), populating `chapter_heading` and `section_title`.
3. **Configurable Window & Overlap**:
   - `RAG_CHUNK_TOKENS = 750` (~3000 characters)
   - `RAG_CHUNK_OVERLAP_TOKENS = 110` (~440 characters)
4. **Content Hashing & Incremental Caching**: Computes SHA-256 `content_hash` per chunk so unchanged chunks reuse existing `DocumentEmbedding` rows without wasting Gemini Embedding API quota.

---

## 3. Three-Stage Hybrid Retrieval + Reciprocal Rank Fusion (RRF)

1. **Stage 1 – PostgreSQL Full-Text Search & Natural-Question Fallback**:
   - Pass 1A: `to_tsvector('english', dc.content) @@ plainto_tsquery('english', :query)` ranked by `ts_rank_cd`.
   - Pass 1B: For natural conversational questions (e.g., `"How does Dijkstra algorithm work?"`), strips conversational filler (`how`, `does`, `what`, `explain`, `work`) and queries meaningful tokens with OR `to_tsquery('english', 'tok1 | tok2 | ...')`.
   - Pass 1C: Longest-keyword `ILIKE` safety fallback if stemming misses identifiers or code terms.
2. **Stage 2 – Real Vector Semantic Similarity**:
   - Encodes query via Google Gemini `gemini-embedding-001` REST endpoint (`3072`-dim floats, Windows SSL via `truststore`).
   - Computes exact normalized cosine similarity against student-owned `DocumentEmbedding` rows matching filters (`subject_id`, `document_id`), retaining chunks with similarity $\ge 0.35$.
3. **Stage 3 – Reciprocal Rank Fusion (RRF)**:
   - Combines lexical rank position $r_{fts}$ and vector rank position $r_{vec}$:
     $$\text{score}(d) = \frac{1}{60 + r_{fts}(d)} + \frac{1}{60 + r_{vec}(d)}$$

---

## 4. Citation Validation & Grounded Refusal

- Before persisting `MessageCitation` rows, `rag_service.validate_citations()` queries `DocumentChunk` joined with `UploadedDocument` strictly filtered by `DocumentChunk.user_id == user_id`.
- Unverified filenames, hallucinated URLs, or foreign chunk IDs are dropped automatically.
- In `my_documents` or `selected_document` source modes, if zero matching student chunks exist, `tutor_service.py` short-circuits honestly with an explanation rather than invoking Gemini to fabricate document coverage.

---

## 5. Key API Endpoints

- `POST /api/v1/documents/{document_id}/index?force_reindex=false`
- `GET /api/v1/documents/hybrid-search?q=...&subject_id=...&document_id=...`
- `GET /api/v1/documents/{document_id}/preview?page=1`
- `POST /api/v1/tutor/conversations/{id}/stream` (real SSE frames: `user_saved`, `retrieval_done`, `token`, `done`, `cancelled`, `error`)
- `GET /api/v1/admin/tutor-monitoring` (`require_role(["admin"])`)
