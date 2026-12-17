"""
Phase 8 Interactive AI Viva Simulator Service:
- Manages multi-turn Subject & Final-Year Project Viva sessions
- Integrates Hybrid RAG retrieval for study/project documents
- Enforces server-authoritative timers (with clean Pause / Resume pause-duration accounting)
- Generates comprehensive AI-assisted viva performance reports & links weak topics to Planner
"""

import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import status
from sqlalchemy import desc, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.agents.viva_examiner import viva_examiner_agent
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import SubjectTopic, SubjectUnit, UploadedDocument
from app.models.assessment import (
    AssessmentRevisionRecommendation,
    TopicAssessmentEvidence,
    VivaSession,
    VivaTurn,
)
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.workflow import AIWorkflow, AgentExecutionRecord
from app.schemas.assessment import VivaAnswerRequest, VivaCreateRequest
from app.services.rag_service import rag_service

logger = get_logger("studyorbit.services.viva")


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


class VivaService:
    """Handles interactive oral viva sessions, adaptive follow-ups, and performance reporting."""

    def _gather_viva_context(
        self, db: Session, user_id: int, req: VivaCreateRequest
    ) -> tuple[str, List[Dict[str, Any]]]:
        parts: List[str] = []
        if req.subject_id:
            subj = db.execute(
                select(StudentSubject).where(StudentSubject.id == req.subject_id)
            ).scalar_one_or_none()
            if not subj or subj.user_id != user_id:
                raise AppException(
                    "Selected subject was not found or access was denied.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="SUBJECT_NOT_FOUND",
                )
            parts.append(f"Subject: {subj.code} - {subj.name}")

        if req.unit_id:
            unit = db.execute(
                select(SubjectUnit).where(SubjectUnit.id == req.unit_id)
            ).scalar_one_or_none()
            if not unit or unit.user_id != user_id:
                raise AppException(
                    "Selected syllabus unit was not found or access was denied.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="UNIT_NOT_FOUND",
                )
            parts.append(f"Unit: {unit.title}")

        if req.topic_id:
            topic = db.execute(
                select(SubjectTopic).where(SubjectTopic.id == req.topic_id)
            ).scalar_one_or_none()
            if not topic or topic.user_id != user_id:
                raise AppException(
                    "Selected syllabus topic was not found or access was denied.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="TOPIC_NOT_FOUND",
                )
            parts.append(f"Topic: {topic.title}")

        selected_doc: Optional[UploadedDocument] = None
        if req.viva_mode == "project_viva" and req.document_id is None:
            raise AppException(
                "Final-Year Project Viva requires selecting a project report, SRS, synopsis, or architecture document.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PROJECT_DOCUMENT_REQUIRED",
            )

        if req.document_id is not None:
            selected_doc = db.execute(
                select(UploadedDocument).where(UploadedDocument.id == req.document_id)
            ).scalar_one_or_none()
            if not selected_doc:
                raise AppException(
                    "Selected academic document was not found or has been deleted.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="DOCUMENT_NOT_FOUND",
                )
            if selected_doc.user_id != user_id:
                raise AppException(
                    "You do not have permission to access the selected document.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="DOCUMENT_ACCESS_DENIED",
                )
            parts.append(f"Selected Document: {selected_doc.filename}")

        doc_excerpts: List[Dict[str, Any]] = []
        should_retrieve_docs = bool(
            selected_doc is not None
            or req.viva_mode == "project_viva"
            or req.subject_id
            or req.unit_id
            or req.topic_id
        )
        if not should_retrieve_docs:
            # Also auto-retrieve if the student has uploaded academic documents for general viva
            has_any_doc = db.execute(
                select(UploadedDocument.id).where(UploadedDocument.user_id == user_id).limit(1)
            ).scalar_one_or_none()
            should_retrieve_docs = has_any_doc is not None

        if should_retrieve_docs:
            q_str = (
                "project objectives problem statement architecture database security API testing limitations"
                if req.viva_mode == "project_viva"
                else (" ".join(parts) or (req.title or "core academic concepts"))
            )
            try:
                doc_excerpts, _rag_method = rag_service.hybrid_retrieve(
                    db=db,
                    user_id=user_id,
                    query=q_str,
                    limit=5,
                    subject_id=req.subject_id,
                    unit_id=req.unit_id,
                    document_id=selected_doc.id if selected_doc else None,
                )
            except AppException:
                raise
            except Exception as exc:
                logger.exception("Viva RAG retrieval failed for user_id=%s", user_id)
                raise AppException(
                    "Failed to retrieve academic document context for this viva session.",
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    code="DOCUMENT_RETRIEVAL_ERROR",
                ) from exc

        # If a specific document was chosen and RAG returned no indexed chunks yet,
        # check extracted text availability and indexing status without fabricating content.
        if selected_doc is not None and not doc_excerpts:
            raw_text = (selected_doc.extracted_text or "").strip()
            if not raw_text:
                if req.viva_mode == "project_viva":
                    raise AppException(
                        f"Selected document '{selected_doc.filename}' has no extracted text yet "
                        f"(status: {selected_doc.status}). Please re-process or choose a readable document.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="DOCUMENT_NO_EXTRACTED_TEXT",
                    )
                parts.append(
                    f"Document Note: '{selected_doc.filename}' has no extracted text; focusing on syllabus/topic context"
                )
            elif req.viva_mode == "project_viva" and selected_doc.indexing_status == "failed":
                raise AppException(
                    f"Selected project document '{selected_doc.filename}' indexing failed. Open Document Library to re-index it first.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="DOCUMENT_NOT_INDEXED",
                )
            else:
                doc_excerpts = [
                    {
                        "document_id": selected_doc.id,
                        "document_title": selected_doc.filename,
                        "page_number": 1,
                        "content": raw_text[:2800],
                    }
                ]
                parts.append(f"Document Indexing Status: {selected_doc.indexing_status} (using extracted text)")

        if not parts:
            parts.append(
                "Final-Year Project Architecture & Technical Implementation"
                if req.viva_mode == "project_viva"
                else "Core Computer Science & Engineering Curriculum"
            )
        return " | ".join(parts), doc_excerpts

    def _remaining_seconds(self, session: VivaSession) -> Optional[int]:
        if not session.server_expires_at:
            return None
        if session.status == "paused" and session.paused_at:
            rem = _as_utc(session.server_expires_at) - _as_utc(session.paused_at)
            return max(0, int(rem.total_seconds()))
        if session.status in ("completed", "expired", "cancelled", "archived"):
            return 0
        rem = _as_utc(session.server_expires_at) - datetime.now(timezone.utc)
        return max(0, int(rem.total_seconds()))

    def start_viva_session(
        self, db: Session, user_id: int, req: VivaCreateRequest
    ) -> Dict[str, Any]:
        if req.target_question_count < 2 or req.target_question_count > 15:
            raise AppException(
                "Question count must be between 2 and 15.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_VIVA_CONFIG",
            )
        if req.duration_minutes < 5 or req.duration_minutes > 60:
            raise AppException(
                "Viva session duration must be between 5 and 60 minutes.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_VIVA_CONFIG",
            )

        # Idempotent retry guard: return existing session if matching client_request_id already succeeded
        req_client_id = (req.client_request_id or "").strip()
        if req_client_id:
            recent_sessions = list(
                db.execute(
                    select(VivaSession)
                    .where(VivaSession.user_id == user_id)
                    .options(selectinload(VivaSession.turns))
                    .order_by(desc(VivaSession.created_at))
                    .limit(10)
                ).scalars().all()
            )
            for existing in recent_sessions:
                if (existing.final_report_json or {}).get("client_request_id") == req_client_id:
                    return self.get_owned_viva_session(db, user_id, existing.id)

        t0 = time.perf_counter()
        try:
            profile = db.execute(
                select(StudentProfile).where(StudentProfile.user_id == user_id)
            ).scalar_one_or_none()

            context_summary, doc_excerpts = self._gather_viva_context(db, user_id, req)
            q1_data, q1_meta = viva_examiner_agent.generate_opening_question(
                db=db,
                profile=profile,
                viva_mode=req.viva_mode,
                examiner_style=req.examiner_style,
                difficulty=req.difficulty,
                language=req.language,
                context_summary=context_summary,
                document_excerpts=doc_excerpts,
            )

            now = datetime.now(timezone.utc)
            expires = now + timedelta(minutes=req.duration_minutes)
            title = (
                req.title
                or (
                    f"Project Viva: {context_summary[:55]}"
                    if req.viva_mode == "project_viva"
                    else f"AI Viva: {context_summary[:60]}"
                )
            ).strip()[:255]

            wf_id = str(uuid.uuid4())
            toks = int(q1_meta.get("tokens_used") or 0)
            dur_ms = int((time.perf_counter() - t0) * 1000)
            wf = AIWorkflow(
                id=wf_id,
                user_id=user_id,
                workflow_type="viva",
                status="completed",
                request_payload={"title": title, "viva_mode": req.viva_mode},
                summary=f"Initialized {req.viva_mode} turn 1",
                total_tokens=toks,
                estimated_cost_usd=round((toks / 1_000_000.0) * 0.15, 6),
                started_at=now,
                completed_at=now,
            )
            db.add(wf)
            for idx, ag in enumerate(["supervisor", "syllabus", "resource", "viva_examiner"], start=1):
                db.add(
                    AgentExecutionRecord(
                        workflow_id=wf_id,
                        user_id=user_id,
                        agent_name=ag,
                        step_number=idx,
                        status="completed",
                        action_summary=f"Initialized {req.viva_mode} turn 1",
                        duration_ms=max(1, dur_ms // 4),
                        tokens_used=toks if ag == "viva_examiner" else 0,
                        started_at=now,
                        completed_at=now,
                    )
                )

            report_init: Dict[str, Any] = {"context_summary": context_summary}
            if req_client_id:
                report_init["client_request_id"] = req_client_id

            session = VivaSession(
                user_id=user_id,
                title=title,
                viva_mode=req.viva_mode,
                subject_id=req.subject_id,
                unit_id=req.unit_id,
                topic_id=req.topic_id,
                document_id=req.document_id,
                examiner_style=req.examiner_style,
                difficulty=req.difficulty,
                language=req.language,
                target_question_count=req.target_question_count,
                duration_minutes=req.duration_minutes,
                status="in_progress",
                started_at=now,
                server_expires_at=expires,
                voice_mode_enabled=req.voice_mode_enabled,
                voice_provider_info=req.voice_provider_info,
                max_score=round(req.target_question_count * q1_data["max_marks"], 2),
                workflow_id=wf_id,
                final_report_json=report_init,
            )
            db.add(session)
            db.flush()

            turn1 = VivaTurn(
                viva_session_id=session.id,
                user_id=user_id,
                turn_number=1,
                question_text=q1_data["question_text"],
                question_focus=q1_data["question_focus"],
                target_concepts_json=q1_data["target_concepts"],
                max_marks=q1_data["max_marks"],
                evaluation_status="pending",
            )
            db.add(turn1)
            db.commit()
            return self.get_owned_viva_session(db, user_id, session.id)
        except AppException:
            db.rollback()
            raise
        except SQLAlchemyError as exc:
            db.rollback()
            logger.exception("Database error while starting viva session for user_id=%s", user_id)
            raise AppException(
                "A database error occurred while creating your viva session. Please retry.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="DATABASE_ERROR",
            ) from exc
        except AttributeError as exc:
            db.rollback()
            logger.exception("Document or model metadata error while starting viva session")
            raise AppException(
                "Internal document metadata error while preparing your viva context.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="DOCUMENT_METADATA_ERROR",
            ) from exc
        except Exception as exc:
            db.rollback()
            logger.exception("Unexpected internal error while starting viva session for user_id=%s", user_id)
            raise AppException(
                "Internal application error while starting viva session. Please try again.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="INTERNAL_APPLICATION_ERROR",
            ) from exc

    def get_owned_viva_session(self, db: Session, user_id: int, session_id: int) -> Dict[str, Any]:
        sess = db.execute(
            select(VivaSession)
            .where(VivaSession.id == session_id, VivaSession.user_id == user_id)
            .options(selectinload(VivaSession.turns))
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if not sess:
            raise AppException("Viva session not found.", status_code=404, code="VIVA_NOT_FOUND")
        if (
            sess.status == "in_progress"
            and sess.server_expires_at
            and datetime.now(timezone.utc) >= _as_utc(sess.server_expires_at)
        ):
            self._complete_viva_session_internal(db, sess, expired=True)
        subj_map, doc_map = self._load_viva_label_maps(db, [sess])
        return self._serialize_viva(sess, subj_map, doc_map)

    def list_viva_sessions(self, db: Session, user_id: int, include_archived: bool = False) -> List[Dict[str, Any]]:
        stmt = (
            select(VivaSession)
            .where(VivaSession.user_id == user_id)
            .options(selectinload(VivaSession.turns))
            .order_by(desc(VivaSession.created_at))
            .limit(40)
        )
        rows = list(db.execute(stmt).scalars().all())
        now = datetime.now(timezone.utc)
        for r in rows:
            if (
                r.status == "in_progress"
                and r.server_expires_at
                and now >= _as_utc(r.server_expires_at)
            ):
                self._complete_viva_session_internal(db, r, expired=True)
        if not include_archived:
            rows = [r for r in rows if r.status != "archived"]
        subj_map, doc_map = self._load_viva_label_maps(db, rows)
        return [self._serialize_viva(r, subj_map, doc_map) for r in rows]

    def pause_or_resume(self, db: Session, user_id: int, session_id: int, action: str) -> Dict[str, Any]:
        sess = db.execute(
            select(VivaSession)
            .where(VivaSession.id == session_id, VivaSession.user_id == user_id)
            .options(selectinload(VivaSession.turns))
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if not sess:
            raise AppException("Viva session not found.", status_code=404, code="VIVA_NOT_FOUND")
        now = datetime.now(timezone.utc)
        if sess.status == "in_progress" and sess.server_expires_at and now >= _as_utc(sess.server_expires_at):
            self._complete_viva_session_internal(db, sess, expired=True)
            raise AppException("This viva examination has expired and cannot be resumed.", status_code=400, code="VIVA_EXPIRED")
        if sess.status == "expired":
            raise AppException("Expired viva examinations cannot be resumed.", status_code=400, code="VIVA_EXPIRED")
        if sess.status in ("completed", "cancelled", "archived"):
            raise AppException("This viva session has ended and cannot be resumed.", status_code=400, code="VIVA_FINISHED")

        if action == "pause" and sess.status == "in_progress":
            sess.status = "paused"
            sess.paused_at = now
        elif action == "resume" and sess.status == "paused" and sess.paused_at:
            paused_secs = int((now - _as_utc(sess.paused_at)).total_seconds())
            sess.elapsed_paused_seconds += max(0, paused_secs)
            if sess.server_expires_at:
                sess.server_expires_at = _as_utc(sess.server_expires_at) + timedelta(seconds=max(0, paused_secs))
            sess.paused_at = None
            sess.status = "in_progress"
        db.commit()
        return self.get_owned_viva_session(db, user_id, sess.id)

    def cancel_or_archive_viva(self, db: Session, user_id: int, session_id: int, action: str) -> Dict[str, Any]:
        sess = db.execute(
            select(VivaSession)
            .where(VivaSession.id == session_id, VivaSession.user_id == user_id)
            .options(selectinload(VivaSession.turns))
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if not sess:
            raise AppException("Viva session not found.", status_code=404, code="VIVA_NOT_FOUND")
        if action == "cancel":
            if sess.status in ("completed", "expired"):
                raise AppException("Completed or expired sessions cannot be cancelled.", status_code=400, code="VIVA_FINISHED")
            sess.status = "cancelled"
            sess.completed_at = datetime.now(timezone.utc)
        elif action == "archive":
            sess.status = "archived"
        db.commit()
        return self.get_owned_viva_session(db, user_id, sess.id)

    def delete_viva_session(self, db: Session, user_id: int, session_id: int, confirm: bool = False) -> None:
        if not confirm:
            raise AppException(
                "Explicit deletion confirmation is required to remove viva session history.",
                status_code=400,
                code="CONFIRMATION_REQUIRED",
            )
        sess = db.execute(
            select(VivaSession).where(VivaSession.id == session_id, VivaSession.user_id == user_id)
        ).scalar_one_or_none()
        if not sess:
            raise AppException("Viva session not found.", status_code=404, code="VIVA_NOT_FOUND")
        if sess.status == "completed":
            raise AppException(
                "Completed viva assessment history is preserved by retention policy. Archive the session instead.",
                status_code=400,
                code="RETENTION_POLICY_PROTECTED",
            )
        db.delete(sess)
        db.commit()

    def submit_turn_answer(
        self, db: Session, user_id: int, session_id: int, req: VivaAnswerRequest
    ) -> Dict[str, Any]:
        sess = db.execute(
            select(VivaSession)
            .where(VivaSession.id == session_id, VivaSession.user_id == user_id)
            .options(selectinload(VivaSession.turns))
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if not sess:
            raise AppException("Viva session not found.", status_code=404, code="VIVA_NOT_FOUND")
        if sess.status != "in_progress":
            raise AppException(f"Viva session is currently {sess.status}.", status_code=400, code="VIVA_NOT_ACTIVE")

        pending_turn = next(
            (t for t in sess.turns if (req.turn_id and t.id == req.turn_id) or t.evaluation_status == "pending"),
            None,
        )
        if not pending_turn:
            raise AppException("No active pending viva question found.", status_code=400, code="NO_PENDING_TURN")

        if not req.is_skipped and not req.answer_text.strip():
            raise AppException("Provide an oral/written response or explicitly skip the question.", status_code=400, code="EMPTY_VIVA_ANSWER")

        profile = db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id)).scalar_one_or_none()
        need_next = len(sess.turns) < sess.target_question_count
        context_summary = str((sess.final_report_json or {}).get("context_summary") or sess.title)

        history_turns = [
            {
                "turn_number": t.turn_number,
                "question_text": t.question_text,
                "student_answer_text": t.student_answer_text,
            }
            for t in sess.turns
            if t.id != pending_turn.id
        ]

        try:
            eval_payload, score_next, _meta = viva_examiner_agent.evaluate_and_followup(
                db=db,
                profile=profile,
                viva_mode=sess.viva_mode,
                examiner_style=sess.examiner_style,
                difficulty=sess.difficulty,
                language=sess.language,
                question_text=pending_turn.question_text,
                target_concepts=pending_turn.target_concepts_json or [],
                student_answer=req.answer_text.strip(),
                max_marks=pending_turn.max_marks,
                is_skipped=req.is_skipped,
                need_next_question=need_next,
                history_turns=history_turns,
                context_summary=context_summary,
            )

            pending_turn.student_answer_text = "[Skipped]" if req.is_skipped else req.answer_text.strip()
            pending_turn.input_mode = req.input_mode
            pending_turn.was_transcript_edited = req.was_transcript_edited
            pending_turn.is_skipped = req.is_skipped
            pending_turn.evaluation_status = "skipped" if req.is_skipped else "evaluated"
            pending_turn.ai_estimated_marks = float(score_next["awarded_marks"]) if score_next else 0.0
            pending_turn.evaluation_json = eval_payload

            next_q = score_next.get("next_q") if score_next else None
            if need_next and next_q:
                db.add(
                    VivaTurn(
                        viva_session_id=sess.id,
                        user_id=user_id,
                        turn_number=len(sess.turns) + 1,
                        question_text=next_q["question_text"],
                        question_focus=next_q["question_focus"],
                        target_concepts_json=next_q["target_concepts"],
                        max_marks=next_q["max_marks"],
                        evaluation_status="pending",
                    )
                )
                db.commit()
                db.expire(sess)
            else:
                self._complete_viva_session_internal(db, sess, expired=False)
                db.expire(sess)

            if not req.is_skipped:
                from app.services.learning_evidence_service import learning_evidence_service
                learning_evidence_service.safe_emit(
                    db,
                    user_id=user_id,
                    event_type="viva_answer_evaluated",
                    source_table="viva_turns",
                    source_record_id=pending_turn.id,
                    subject_id=sess.subject_id,
                    unit_id=sess.unit_id,
                    topic_id=sess.topic_id,
                    metadata={
                        "viva_session_id": sess.id,
                        "ai_estimated_marks": pending_turn.ai_estimated_marks,
                        "max_marks": pending_turn.max_marks,
                    },
                )

            return self.get_owned_viva_session(db, user_id, sess.id)
        except AppException:
            db.rollback()
            raise
        except SQLAlchemyError as exc:
            db.rollback()
            logger.exception("Database error while submitting viva answer for session_id=%s", session_id)
            raise AppException(
                "A database error occurred while saving your viva answer. Please retry.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="DATABASE_ERROR",
            ) from exc
        except Exception as exc:
            db.rollback()
            logger.exception("Internal error while evaluating viva answer for session_id=%s", session_id)
            raise AppException(
                "Internal application error while evaluating your viva response. Please retry.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="INTERNAL_APPLICATION_ERROR",
            ) from exc

    def complete_viva_session(self, db: Session, user_id: int, session_id: int) -> Dict[str, Any]:
        sess = db.execute(
            select(VivaSession)
            .where(VivaSession.id == session_id, VivaSession.user_id == user_id)
            .options(selectinload(VivaSession.turns))
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if not sess:
            raise AppException("Viva session not found.", status_code=404, code="VIVA_NOT_FOUND")
        if sess.status not in ("completed", "expired"):
            self._complete_viva_session_internal(db, sess, expired=False)
        return self.get_owned_viva_session(db, user_id, sess.id)

    def _complete_viva_session_internal(self, db: Session, sess: VivaSession, expired: bool = False) -> None:
        now = datetime.now(timezone.utc)
        turns = list(sess.turns)
        answered = [t for t in turns if t.evaluation_status == "evaluated"]
        skipped = [t for t in turns if t.is_skipped or t.evaluation_status == "skipped"]

        earned = round(sum(t.ai_estimated_marks for t in answered), 2)
        max_m = round(sum(t.max_marks for t in turns if t.evaluation_status != "pending"), 2) or float(sess.max_score or 5.0)

        correct_concepts: List[str] = []
        missing_concepts: List[str] = []
        feedback_items: List[Dict[str, Any]] = []
        for t in turns:
            if t.evaluation_status == "pending":
                t.evaluation_status = "skipped"
                t.is_skipped = True
                continue
            ev = t.evaluation_json or {}
            for cc in ev.get("correct_concepts") or []:
                if cc not in correct_concepts:
                    correct_concepts.append(cc)
            for mc in ev.get("missing_concepts") or []:
                if mc not in missing_concepts:
                    missing_concepts.append(mc)
            feedback_items.append(
                {
                    "turn_number": t.turn_number,
                    "question_text": t.question_text,
                    "student_answer": t.student_answer_text,
                    "ai_estimated_marks": t.ai_estimated_marks,
                    "max_marks": t.max_marks,
                    "feedback": ev.get("feedback", ""),
                    "model_answer": ev.get("model_answer", ""),
                }
            )

        sess.overall_ai_estimated_score = earned
        sess.max_score = max_m
        sess.status = "expired" if expired else "completed"
        sess.completed_at = now
        sess.final_report_json = {
            "score_label": "AI-Assisted Oral Practice Evaluation (Not an Official University Grade)",
            "total_questions": len(turns),
            "answered_questions": len(answered),
            "skipped_questions": len(skipped),
            "estimated_academic_score": earned,
            "max_score": max_m,
            "percentage": round((earned / max_m) * 100.0, 1) if max_m > 0 else 0.0,
            "correct_concepts": correct_concepts[:10],
            "missing_concepts": missing_concepts[:10],
            "improvement_areas": missing_concepts[:5],
            "suggested_revision_topics": [sess.title[:100]] if missing_concepts else [],
            "question_by_question_feedback": feedback_items,
            "voice_disclosure": (
                "Speech-to-text processed in browser; student reviewed/confirmed transcript before submission. No voice emotion or accent penalty applied."
                if sess.voice_mode_enabled
                else "Text-based interactive oral viva mode."
            ),
        }

        if missing_concepts and len(answered) >= 2 and (earned / max(1.0, max_m)) < 0.65:
            label = f"Viva Practice: {sess.title[:120]}"
            existing_rec = db.execute(
                select(AssessmentRevisionRecommendation).where(
                    AssessmentRevisionRecommendation.user_id == sess.user_id,
                    AssessmentRevisionRecommendation.topic_label == label,
                    AssessmentRevisionRecommendation.status == "pending",
                )
            ).scalar_one_or_none()
            if not existing_rec:
                db.add(
                    AssessmentRevisionRecommendation(
                        user_id=sess.user_id,
                        viva_session_id=sess.id,
                        subject_id=sess.subject_id,
                        topic_id=sess.topic_id,
                        topic_label=label,
                        reason=f"Viva identified conceptual gaps: {', '.join(missing_concepts[:3])}.",
                        priority="high",
                        recommended_duration_minutes=45,
                        status="pending",
                    )
                )

        db.commit()
        db.refresh(sess)

        from app.services.learning_evidence_service import learning_evidence_service
        learning_evidence_service.safe_emit(
            db,
            user_id=sess.user_id,
            event_type="viva_session_completed",
            source_table="viva_sessions",
            source_record_id=sess.id,
            subject_id=sess.subject_id,
            unit_id=sess.unit_id,
            topic_id=sess.topic_id,
            metadata={
                "overall_ai_estimated_score": sess.overall_ai_estimated_score,
                "max_score": sess.max_score,
                "viva_mode": sess.viva_mode,
            },
        )

    def _load_viva_label_maps(
        self, db: Session, sessions: List[VivaSession]
    ) -> tuple[Dict[int, str], Dict[int, tuple[str, str]]]:
        subj_ids = {s.subject_id for s in sessions if s.subject_id}
        doc_ids = {s.document_id for s in sessions if s.document_id}
        subj_map: Dict[int, str] = {}
        doc_map: Dict[int, tuple[str, str]] = {}
        if subj_ids:
            for row in db.execute(select(StudentSubject).where(StudentSubject.id.in_(subj_ids))).scalars().all():
                subj_map[row.id] = f"{row.code} - {row.name}"
        if doc_ids:
            for row in db.execute(select(UploadedDocument).where(UploadedDocument.id.in_(doc_ids))).scalars().all():
                doc_map[row.id] = (row.filename, row.indexing_status)
        return subj_map, doc_map

    def _serialize_viva(
        self,
        sess: VivaSession,
        subj_map: Optional[Dict[int, str]] = None,
        doc_map: Optional[Dict[int, tuple[str, str]]] = None,
    ) -> Dict[str, Any]:
        turns = list(sess.turns or [])
        evaluated_turns = [t for t in turns if t.evaluation_status == "evaluated"]
        failed_turns = [t for t in turns if t.evaluation_status == "failed"]
        answered_turns = [t for t in turns if t.student_answer_text and not t.is_skipped]
        evaluated_cnt = len(evaluated_turns)

        if evaluated_cnt == 0 and failed_turns:
            eval_state = "failed"
        elif evaluated_cnt == 0:
            eval_state = "pending"
        elif evaluated_cnt < len(turns) and sess.status in ("in_progress", "paused"):
            eval_state = "partial"
        else:
            eval_state = "evaluated"

        if sess.status in ("in_progress", "paused") and evaluated_cnt == 0:
            score_stat = "not_evaluated"
        elif sess.status in ("in_progress", "paused", "cancelled") and evaluated_cnt > 0:
            score_stat = "provisional"
        elif evaluated_cnt == 0:
            score_stat = "not_evaluated"
        else:
            score_stat = "final"

        status_labels = {
            "in_progress": "In Progress",
            "paused": "Paused",
            "completed": "Completed",
            "expired": "Expired",
            "cancelled": "Cancelled",
            "archived": "Archived",
        }
        if eval_state == "failed":
            disp_status = "Evaluation Failed"
        elif sess.status in ("completed", "expired") and evaluated_cnt == 0 and any(t.student_answer_text for t in turns):
            disp_status = "Evaluation Pending"
        else:
            disp_status = status_labels.get(sess.status, sess.status.replace("_", " ").title())

        running_score = round(sum(t.ai_estimated_marks for t in evaluated_turns), 2)
        score_val = sess.overall_ai_estimated_score if sess.status in ("completed", "expired") else running_score
        doc_info = (doc_map or {}).get(sess.document_id) if sess.document_id else None

        return {
            "id": sess.id,
            "title": sess.title,
            "viva_mode": sess.viva_mode,
            "subject_id": sess.subject_id,
            "unit_id": sess.unit_id,
            "topic_id": sess.topic_id,
            "document_id": sess.document_id,
            "subject_name": (subj_map or {}).get(sess.subject_id) if sess.subject_id else None,
            "document_filename": doc_info[0] if doc_info else None,
            "document_indexing_status": doc_info[1] if doc_info else None,
            "examiner_style": sess.examiner_style,
            "difficulty": sess.difficulty,
            "language": sess.language,
            "target_question_count": sess.target_question_count,
            "duration_minutes": sess.duration_minutes,
            "status": sess.status,
            "display_status": disp_status,
            "questions_answered": len(answered_turns),
            "evaluated_count": evaluated_cnt,
            "score_status": score_stat,
            "evaluation_state": eval_state,
            "started_at": sess.started_at,
            "server_expires_at": sess.server_expires_at,
            "remaining_seconds": self._remaining_seconds(sess),
            "completed_at": sess.completed_at,
            "voice_mode_enabled": sess.voice_mode_enabled,
            "voice_provider_info": sess.voice_provider_info,
            "overall_ai_estimated_score": score_val,
            "max_score": sess.max_score,
            "workflow_id": sess.workflow_id,
            "final_report_json": sess.final_report_json or {},
            "turns": [
                {
                    "id": t.id,
                    "viva_session_id": t.viva_session_id,
                    "turn_number": t.turn_number,
                    "question_text": t.question_text,
                    "question_focus": t.question_focus,
                    "target_concepts_json": t.target_concepts_json or [],
                    "student_answer_text": t.student_answer_text,
                    "input_mode": t.input_mode,
                    "was_transcript_edited": t.was_transcript_edited,
                    "is_skipped": t.is_skipped,
                    "evaluation_status": t.evaluation_status,
                    "ai_estimated_marks": t.ai_estimated_marks,
                    "max_marks": t.max_marks,
                    "evaluation_json": t.evaluation_json or {},
                    "created_at": t.created_at,
                }
                for t in sorted(turns, key=lambda x: x.turn_number)
            ],
        }


viva_service = VivaService()
