"""
Document Processing & Ingestion Service for StudyOrbit AI Phase 4:
Intelligent AI Syllabus Upload, Document Processing and Academic Knowledge Management.

Features:
- Multi-format ingestion: PDF, DOCX, TXT
- 20 MB file size limit and magic-byte inspection
- Secure isolated filesystem storage with UUID naming and path-traversal prevention
- pypdf text extraction with scanned/image PDF detection
- python-docx text & table extraction
- Semantic text chunking with page number and section tracking
- PostgreSQL Full-Text Search (FTS) querying with tsvector, ts_rank_cd, and strict student isolation
"""

import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pypdf import PdfReader
import docx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import DocumentChunk, UploadedDocument

logger = get_logger("studyorbit.document_service")

# Storage constants & resource-exhaustion bounds
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_PDF_PAGES = 500
MAX_EXTRACTED_CHARS = 1_500_000
BASE_DIR = Path(__file__).resolve().parent.parent.parent
UPLOAD_DIR = BASE_DIR / "uploads" / "documents"


class DocumentService:
    """
    Handles secure academic document uploads, validations, extractions,
    chunking, and full-text searches.
    """

    def __init__(self, upload_dir: Optional[Path] = None):
        self.upload_dir = upload_dir or UPLOAD_DIR
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """
        Strips path traversal elements, directory separators, and unsafe characters.
        """
        clean = os.path.basename(filename.strip().replace("\\", "/"))
        clean = re.sub(r"[^\w\.\-\_]", "_", clean)
        return clean or "document"

    @staticmethod
    def compute_sha256(content: bytes) -> str:
        """Computes SHA-256 hash of document binary content."""
        return hashlib.sha256(content).hexdigest()

    def validate_file(
        self,
        content: bytes,
        original_filename: str,
        max_file_size_bytes: int = MAX_FILE_SIZE_BYTES,
        allowed_extensions: Optional[List[str]] = None,
    ) -> Tuple[str, str, str]:
        """
        Validates file size, extension, and binary magic bytes.
        Returns: (safe_filename, file_type, mime_type)
        """
        file_size = len(content)
        if file_size == 0:
            raise AppException("Uploaded file is completely empty.", status_code=400)

        if file_size > max_file_size_bytes:
            max_mb = round(max_file_size_bytes / (1024 * 1024), 2)
            actual_mb = round(file_size / (1024 * 1024), 2)
            raise AppException(
                f"File size exceeds the {max_mb} MB limit (uploaded file is {actual_mb} MB).",
                status_code=400,
            )

        allowed = {e.lower().lstrip(".") for e in (allowed_extensions or ["pdf", "docx", "txt"])}
        safe_filename = self.sanitize_filename(original_filename)
        lower_name = safe_filename.lower()

        # Magic byte and extension verification
        if lower_name.endswith(".pdf"):
            if "pdf" not in allowed:
                raise AppException(
                    "PDF uploads are currently disabled by platform settings.",
                    status_code=400,
                )
            if not content.startswith(b"%PDF-"):
                raise AppException(
                    "Invalid PDF file: Missing standard %PDF- header magic bytes.",
                    status_code=400,
                )
            return safe_filename, "pdf", "application/pdf"

        elif lower_name.endswith(".docx"):
            if "docx" not in allowed:
                raise AppException(
                    "DOCX uploads are currently disabled by platform settings.",
                    status_code=400,
                )
            if not content.startswith(b"PK\x03\x04"):
                raise AppException(
                    "Invalid DOCX file: Missing standard ZIP/DOCX header signature.",
                    status_code=400,
                )
            return (
                safe_filename,
                "docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )

        elif lower_name.endswith(".txt"):
            if "txt" not in allowed:
                raise AppException(
                    "TXT uploads are currently disabled by platform settings.",
                    status_code=400,
                )
            # Ensure text does not contain NUL bytes (which indicate binary payloads)
            if b"\x00" in content:
                raise AppException(
                    "Invalid TXT file: File contains binary NUL bytes.",
                    status_code=400,
                )
            return safe_filename, "txt", "text/plain"

        else:
            raise AppException(
                "Unsupported file format. Only PDF (.pdf), Microsoft Word (.docx), and Plain Text (.txt) are allowed.",
                status_code=400,
            )

    def save_file_to_disk(
        self, content: bytes, safe_filename: str
    ) -> Tuple[str, str]:
        """
        Saves binary payload to a secure directory with a unique UUID prefix.
        Returns: (stored_filename, absolute_file_path)
        """
        unique_prefix = uuid.uuid4().hex
        stored_filename = f"{unique_prefix}_{safe_filename}"
        destination_path = self.upload_dir / stored_filename

        with open(destination_path, "wb") as f:
            f.write(content)

        return stored_filename, str(destination_path.resolve())

    def resolve_safe_file_path(self, file_path: str) -> Path:
        """Verifies stored file path stays strictly inside upload_dir (path-traversal defense)."""
        if not file_path:
            raise AppException("Document file path is missing.", status_code=404, code="FILE_NOT_FOUND")
        resolved_root = self.upload_dir.resolve()
        resolved_target = Path(file_path).resolve()
        if not resolved_target.is_relative_to(resolved_root):
            logger.warning(f"Blocked out-of-root document path access attempt: {file_path}")
            raise AppException("Access to file path denied.", status_code=403, code="FORBIDDEN_PATH")
        return resolved_target

    def extract_text(
        self, file_path: str, file_type: str
    ) -> Dict[str, Any]:
        """
        Extracts raw textual content and structural metadata from the document.
        Detects scanned/image-only PDFs where OCR is advised and enforces bounded limits.
        """
        extracted_pages: List[str] = []
        is_scanned = False
        doc_metadata: Dict[str, Any] = {}
        total_chars_accum = 0

        try:
            if file_type == "pdf":
                with open(file_path, "rb") as pdf_file:
                    reader = PdfReader(pdf_file)
                    if reader.is_encrypted:
                        try:
                            decrypt_status = reader.decrypt("")
                        except Exception as decrypt_exc:
                            raise AppException(
                                "Encrypted or password-protected PDF files are not supported. Please upload an unlocked PDF.",
                                status_code=422,
                            ) from decrypt_exc
                        if decrypt_status == 0:
                            raise AppException(
                                "Encrypted or password-protected PDF files are not supported. Please upload an unlocked PDF.",
                                status_code=422,
                            )

                    total_pages_in_pdf = len(reader.pages)
                    pages_to_read = min(total_pages_in_pdf, MAX_PDF_PAGES)
                    raw_meta = reader.metadata or {}
                    doc_metadata = {
                        "title": str(getattr(raw_meta, "title", None) or raw_meta.get("/Title") or ""),
                        "author": str(getattr(raw_meta, "author", None) or raw_meta.get("/Author") or ""),
                        "creator": str(getattr(raw_meta, "creator", None) or raw_meta.get("/Creator") or ""),
                        "total_pages": total_pages_in_pdf,
                        "truncated_pages": total_pages_in_pdf > MAX_PDF_PAGES,
                    }

                    for page_num in range(pages_to_read):
                        page = reader.pages[page_num]
                        page_text = (page.extract_text() or "").strip()
                        if total_chars_accum + len(page_text) > MAX_EXTRACTED_CHARS:
                            remaining = max(0, MAX_EXTRACTED_CHARS - total_chars_accum)
                            if remaining > 0:
                                extracted_pages.append(page_text[:remaining])
                            doc_metadata["truncated_chars"] = True
                            break
                        extracted_pages.append(page_text)
                        total_chars_accum += len(page_text)

                total_chars = sum(len(p) for p in extracted_pages)
                # If multi-page PDF has very few characters, it's likely scanned images
                if len(extracted_pages) > 0 and (total_chars / len(extracted_pages)) < 25:
                    is_scanned = True

            elif file_type == "docx":
                doc = docx.Document(file_path)
                full_paragraphs: List[str] = []

                for para in doc.paragraphs:
                    if para.text.strip():
                        full_paragraphs.append(para.text.strip())

                for table in doc.tables:
                    for row in table.rows:
                        row_text = " | ".join(
                            cell.text.strip() for cell in row.cells if cell.text.strip()
                        )
                        if row_text:
                            full_paragraphs.append(row_text)

                extracted_pages = ["\n\n".join(full_paragraphs)]
                doc_metadata = {"paragraph_count": len(full_paragraphs)}

            elif file_type == "txt":
                # Safe multi-encoding decode
                raw_bytes = Path(file_path).read_bytes()
                decoded_text = ""
                for enc in ("utf-8", "utf-16", "latin-1"):
                    try:
                        decoded_text = raw_bytes.decode(enc)
                        break
                    except UnicodeDecodeError:
                        continue

                extracted_pages = [decoded_text.strip()]
                doc_metadata = {"encoding": "auto-detected"}

            full_text = "\n\n--- PAGE BREAK ---\n\n".join(
                p for p in extracted_pages if p
            ).strip()

            return {
                "full_text": full_text,
                "pages": extracted_pages,
                "page_count": len(extracted_pages),
                "char_count": len(full_text),
                "is_scanned": is_scanned,
                "metadata": doc_metadata,
            }

        except AppException:
            raise
        except Exception as e:
            logger.error(f"Text extraction failed for {file_path}: {e}")
            raise AppException(f"Failed to extract text from document: {str(e)}", status_code=422)

    @staticmethod
    def chunk_text(
        pages: List[str], target_chunk_size: int = 1200, overlap: int = 200
    ) -> List[Dict[str, Any]]:
        """
        Partitions extracted document text into indexable chunks with page citations.
        """
        chunks: List[Dict[str, Any]] = []
        chunk_idx = 0

        for page_num_0, page_text in enumerate(pages):
            page_num = page_num_0 + 1
            if not page_text:
                continue

            # Split page text into paragraphs
            paragraphs = [p.strip() for p in page_text.split("\n\n") if p.strip()]
            current_chunk = ""
            current_section = ""

            for p in paragraphs:
                # Basic heuristic for headings/sections (short lines without terminal punctuation)
                if len(p) < 80 and not p.endswith((".", ":", ";")):
                    current_section = p

                if len(current_chunk) + len(p) + 2 <= target_chunk_size:
                    current_chunk = f"{current_chunk}\n\n{p}".strip()
                else:
                    if current_chunk:
                        chunks.append(
                            {
                                "chunk_index": chunk_idx,
                                "content": current_chunk,
                                "page_number": page_num,
                                "section_title": current_section or f"Page {page_num}",
                                "char_count": len(current_chunk),
                            }
                        )
                        chunk_idx += 1
                    current_chunk = p

            if current_chunk:
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "content": current_chunk,
                        "page_number": page_num,
                        "section_title": current_section or f"Page {page_num}",
                        "char_count": len(current_chunk),
                    }
                )
                chunk_idx += 1

        return chunks

    def ingest_document(
        self,
        db: Session,
        user_id: int,
        content: bytes,
        original_filename: str,
        subject_id: Optional[int] = None,
        max_file_size_bytes: int = MAX_FILE_SIZE_BYTES,
        allowed_extensions: Optional[List[str]] = None,
    ) -> UploadedDocument:
        """
        Performs end-to-end ingestion:
        Validation -> Storage -> Extraction -> Chunking -> Database Persistence.
        """
        safe_filename, file_type, mime_type = self.validate_file(
            content,
            original_filename,
            max_file_size_bytes=max_file_size_bytes,
            allowed_extensions=allowed_extensions,
        )
        file_hash = self.compute_sha256(content)

        # Check for duplicate document uploaded by the same student
        existing_doc = db.execute(
            select(UploadedDocument).where(
                UploadedDocument.user_id == user_id,
                UploadedDocument.file_hash == file_hash,
            )
        ).scalar_one_or_none()

        if existing_doc:
            logger.info(
                f"Duplicate document detected for user {user_id}: {original_filename} matches ID {existing_doc.id}"
            )
            # Re-associate with subject if provided and not previously linked
            if subject_id and not existing_doc.subject_id:
                existing_doc.subject_id = subject_id
                db.commit()
                db.refresh(existing_doc)
            return existing_doc

        stored_filename, absolute_path = self.save_file_to_disk(content, safe_filename)

        # Extract textual content
        extraction_result = self.extract_text(absolute_path, file_type)

        doc_record = UploadedDocument(
            user_id=user_id,
            subject_id=subject_id,
            filename=safe_filename,
            stored_filename=stored_filename,
            file_path=absolute_path,
            file_size_bytes=len(content),
            file_type=file_type,
            mime_type=mime_type,
            file_hash=file_hash,
            extracted_text=extraction_result["full_text"],
            extracted_char_count=extraction_result["char_count"],
            page_count=extraction_result["page_count"],
            status="text_extracted" if extraction_result["full_text"] else "uploaded",
            is_scanned=extraction_result["is_scanned"],
            extraction_metadata=extraction_result["metadata"],
        )
        db.add(doc_record)
        db.flush()

        # Generate and save Phase 7 smart searchable chunks
        from datetime import datetime, timezone
        from app.services.rag_service import rag_service

        chunks_data = rag_service.chunk_pages_smart(extraction_result["pages"])
        now_utc = datetime.now(timezone.utc)
        for chunk in chunks_data:
            chunk_record = DocumentChunk(
                document_id=doc_record.id,
                user_id=user_id,
                subject_id=subject_id,
                chunk_index=chunk["chunk_index"],
                content=chunk["content"],
                page_number=chunk["page_number"],
                section_title=chunk["section_title"],
                chapter_heading=chunk.get("chapter_heading"),
                char_count=chunk["char_count"],
                token_count=chunk.get("token_count", 0),
                content_hash=chunk.get("content_hash"),
                indexed_at=now_utc,
            )
            db.add(chunk_record)

        doc_record.indexed_chunks_count = len(chunks_data)
        if chunks_data:
            doc_record.indexing_status = "completed"
            doc_record.retrieval_mode = "postgresql_fts_only"
            doc_record.last_indexed_at = now_utc
        elif extraction_result.get("is_scanned"):
            doc_record.indexing_status = "failed"
            doc_record.retrieval_mode = "unavailable_scanned_pdf"
        else:
            doc_record.indexing_status = "pending"

        db.commit()
        db.refresh(doc_record)
        rag_service.invalidate_user_cache(user_id)
        logger.info(
            f"Document {doc_record.id} ({safe_filename}) successfully ingested: "
            f"{extraction_result['char_count']} chars, {len(chunks_data)} chunks."
        )
        return doc_record

    def search_chunks(
        self, db: Session, user_id: int, query: str, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Performs PostgreSQL Full-Text Search (FTS) across student's documents.
        Strictly isolated to current authenticated user's records.
        """
        clean_query = query.strip()
        if not clean_query:
            return []

        # Plainto_tsquery allows conversational phrases without syntax errors
        fts_sql = text("""
            SELECT 
                dc.id,
                dc.document_id,
                dc.subject_id,
                dc.page_number,
                dc.section_title,
                dc.content,
                ud.filename as document_name,
                ts_rank_cd(to_tsvector('english', dc.content), plainto_tsquery('english', :query)) as rank
            FROM document_chunks dc
            JOIN uploaded_documents ud ON dc.document_id = ud.id
            WHERE dc.user_id = :user_id
              AND to_tsvector('english', dc.content) @@ plainto_tsquery('english', :query)
            ORDER BY rank DESC
            LIMIT :limit;
        """)

        results = db.execute(
            fts_sql,
            {"user_id": user_id, "query": clean_query, "limit": limit},
        ).fetchall()

        output: List[Dict[str, Any]] = []
        for r in results:
            output.append(
                {
                    "chunk_id": r.id,
                    "document_id": r.document_id,
                    "document_name": r.document_name,
                    "subject_id": r.subject_id,
                    "page_number": r.page_number,
                    "section_title": r.section_title,
                    "content": r.content,
                    "rank": float(r.rank),
                }
            )

        # Fallback ILIKE if FTS returned 0 results (e.g. for non-English terms or partial codes)
        if not output:
            fallback_sql = text("""
                SELECT 
                    dc.id,
                    dc.document_id,
                    dc.subject_id,
                    dc.page_number,
                    dc.section_title,
                    dc.content,
                    ud.filename as document_name,
                    1.0 as rank
                FROM document_chunks dc
                JOIN uploaded_documents ud ON dc.document_id = ud.id
                WHERE dc.user_id = :user_id
                  AND dc.content ILIKE :pattern
                LIMIT :limit;
            """)
            fallback_results = db.execute(
                fallback_sql,
                {"user_id": user_id, "pattern": f"%{clean_query}%", "limit": limit},
            ).fetchall()

            for r in fallback_results:
                output.append(
                    {
                        "chunk_id": r.id,
                        "document_id": r.document_id,
                        "document_name": r.document_name,
                        "subject_id": r.subject_id,
                        "page_number": r.page_number,
                        "section_title": r.section_title,
                        "content": r.content,
                        "rank": 0.5,
                    }
                )

        return output


document_service = DocumentService()
