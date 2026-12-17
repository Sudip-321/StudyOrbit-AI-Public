"""
Phase 8 Intelligent Assessment, Mock Examination, Adaptive Engine, Question Bank,
Weak Topic Evidence, and Smart Study Planner Integration Service.
"""

import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from fastapi import status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.agents.answer_evaluator import answer_evaluator, score_objective_answer
from app.agents.question_validator import OBJECTIVE_TYPES, compute_question_hash, question_validator
from app.agents.quiz_agent import quiz_agent
from app.agents.supervisor_agent import supervisor_agent
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.academic import SubjectTopic, SubjectUnit, UploadedDocument
from app.models.assessment import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentRevisionRecommendation,
    AssessmentSection,
    AttemptAnswer,
    QuestionBankItem,
    TopicAssessmentEvidence,
    VivaSession,
)
from app.models.learning import AcademicNote
from app.models.scheduling import RevisionSchedule, StudyPlanVersion, StudySession
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.study_plan import StudyPlan
from app.models.workflow import AIWorkflow, AgentExecutionRecord
from app.schemas.assessment import (
    AssessmentGenerateRequest,
    AttemptAnswerSaveRequest,
    QuestionBankCreate,
    QuestionBankUpdate,
)
from app.services.availability_service import availability_service
from app.services.rag_service import rag_service

logger = get_logger("studyorbit.services.assessment")

DIFFICULTY_LADDER = ["beginner", "easy", "medium", "hard", "advanced"]


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _compute_next_adaptive_difficulty(current: str, recent_outcomes: List[bool]) -> str:
    """
    Documented adaptive difficulty rule:
    - 2 consecutive correct answers -> increment one tier cleanly
    - 2 consecutive incorrect answers -> step down one tier cleanly
    - Insufficient trailing evidence -> maintain current tier
    """
    cur = current if current in DIFFICULTY_LADDER else "medium"
    idx = DIFFICULTY_LADDER.index(cur)
    if len(recent_outcomes) >= 2:
        if recent_outcomes[-1] is True and recent_outcomes[-2] is True:
            idx = min(len(DIFFICULTY_LADDER) - 1, idx + 1)
        elif recent_outcomes[-1] is False and recent_outcomes[-2] is False:
            idx = max(0, idx - 1)
    return DIFFICULTY_LADDER[idx]


class AssessmentService:
    """Core Phase 8 orchestration across Question Bank, Assessments, Attempts, Scoring & Planner."""

    # ------------------------------------------------------------------
    # Safe Response Helpers (Strict Answer-Key Protection)
    # ------------------------------------------------------------------

    @staticmethod
    def _safe_question_dict(q: AssessmentQuestion) -> Dict[str, Any]:
        """NEVER includes correct_answer_json, answer_explanation, rubric_json, or accepted_variants_json."""
        return {
            "id": q.id,
            "section_id": q.section_id,
            "order_index": q.order_index,
            "question_type": q.question_type,
            "subject_id": q.subject_id,
            "unit_id": q.unit_id,
            "topic_id": q.topic_id,
            "topic_label": q.topic_label,
            "difficulty": q.difficulty,
            "max_marks": q.max_marks,
            "negative_marks": q.negative_marks,
            "origin_type": q.origin_type,
            "prompt_text": q.prompt_text,
            "code_snippet": q.code_snippet,
            "diagram_mermaid": q.diagram_mermaid,
            "options_json": q.options_json,
            "citations_json": q.citations_json or [],
            "hints_count": len(q.hints_json or []),
        }

    # ------------------------------------------------------------------
    # Question Bank CRUD (Student-Owned with Duplicate Detection)
    # ------------------------------------------------------------------

    def list_question_bank(
        self,
        db: Session,
        user_id: int,
        subject_id: Optional[int] = None,
        difficulty: Optional[str] = None,
        question_type: Optional[str] = None,
        bookmarked_only: bool = False,
        incorrect_only: bool = False,
        search_q: Optional[str] = None,
    ) -> List[QuestionBankItem]:
        stmt = select(QuestionBankItem).where(QuestionBankItem.user_id == user_id)
        if subject_id:
            stmt = stmt.where(QuestionBankItem.subject_id == subject_id)
        if difficulty:
            stmt = stmt.where(QuestionBankItem.difficulty == difficulty)
        if question_type:
            stmt = stmt.where(QuestionBankItem.question_type == question_type)
        if bookmarked_only:
            stmt = stmt.where(QuestionBankItem.is_bookmarked.is_(True))
        if incorrect_only:
            stmt = stmt.where(QuestionBankItem.times_attempted > QuestionBankItem.times_correct)
        if search_q and search_q.strip():
            stmt = stmt.where(QuestionBankItem.prompt_text.ilike(f"%{search_q.strip()}%"))
        stmt = stmt.order_by(desc(QuestionBankItem.is_bookmarked), desc(QuestionBankItem.created_at))
        return list(db.execute(stmt).scalars().all())

    def create_bank_question(
        self, db: Session, user_id: int, payload: QuestionBankCreate
    ) -> QuestionBankItem:
        raw = payload.model_dump()
        raw["max_marks"] = payload.default_marks
        ok, valid_q, errs = question_validator.validate_single_question(raw)
        if not ok or not valid_q:
            raise AppException(
                f"Invalid question definition: {'; '.join(errs)}",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_QUESTION_DEFINITION",
            )

        existing = db.execute(
            select(QuestionBankItem).where(
                QuestionBankItem.user_id == user_id,
                QuestionBankItem.content_hash == valid_q["content_hash"],
            )
        ).scalar_one_or_none()
        if existing:
            raise AppException(
                "A matching duplicate question already exists in your Question Bank.",
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_QUESTION",
            )

        item = QuestionBankItem(
            user_id=user_id,
            subject_id=payload.subject_id,
            unit_id=payload.unit_id,
            topic_id=payload.topic_id,
            document_id=payload.document_id,
            note_id=payload.note_id,
            question_type=valid_q["question_type"],
            difficulty=valid_q["difficulty"],
            origin_type=payload.origin_type,
            prompt_text=valid_q["prompt_text"],
            code_snippet=valid_q["code_snippet"],
            diagram_mermaid=valid_q["diagram_mermaid"],
            options_json=valid_q["options_json"],
            correct_answer_json=valid_q["correct_answer_json"],
            answer_explanation=valid_q["answer_explanation"],
            rubric_json=valid_q["rubric_json"],
            numerical_config_json=valid_q["numerical_config_json"],
            accepted_variants_json=valid_q["accepted_variants_json"],
            citations_json=valid_q["citations_json"],
            hints_json=valid_q["hints_json"],
            default_marks=valid_q["max_marks"],
            content_hash=valid_q["content_hash"],
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item

    def update_bank_question(
        self, db: Session, user_id: int, item_id: int, payload: QuestionBankUpdate
    ) -> QuestionBankItem:
        item = db.execute(
            select(QuestionBankItem).where(
                QuestionBankItem.id == item_id, QuestionBankItem.user_id == user_id
            )
        ).scalar_one_or_none()
        if not item:
            raise AppException("Question bank item not found.", status_code=404, code="QUESTION_NOT_FOUND")

        data = payload.model_dump(exclude_unset=True)
        for key, val in data.items():
            if val is not None and hasattr(item, key):
                setattr(item, key, val)
        if "prompt_text" in data:
            item.content_hash = compute_question_hash(item.prompt_text, item.question_type)
        item.version += 1
        db.commit()
        db.refresh(item)
        return item

    def delete_bank_question(self, db: Session, user_id: int, item_id: int) -> None:
        item = db.execute(
            select(QuestionBankItem).where(
                QuestionBankItem.id == item_id, QuestionBankItem.user_id == user_id
            )
        ).scalar_one_or_none()
        if not item:
            raise AppException("Question bank item not found.", status_code=404, code="QUESTION_NOT_FOUND")
        db.delete(item)
        db.commit()

    # ------------------------------------------------------------------
    # Multi-Agent Context Gathering & Assessment Generation
    # ------------------------------------------------------------------

    def _gather_generation_context(
        self, db: Session, user_id: int, req: AssessmentGenerateRequest
    ) -> Tuple[str, List[Dict[str, Any]], List[str]]:
        context_parts: List[str] = []
        source_chunks: List[Dict[str, Any]] = []
        weak_topics: List[str] = []

        if req.subject_ids:
            subjs = list(
                db.execute(
                    select(StudentSubject).where(
                        StudentSubject.user_id == user_id,
                        StudentSubject.id.in_(req.subject_ids),
                    )
                ).scalars().all()
            )
            for s in subjs:
                context_parts.append(f"Subject: {s.code} {s.name}")

        if req.unit_ids:
            units = list(
                db.execute(
                    select(SubjectUnit).where(
                        SubjectUnit.user_id == user_id,
                        SubjectUnit.id.in_(req.unit_ids),
                    )
                ).scalars().all()
            )
            for u in units:
                context_parts.append(f"Unit: {u.title}")

        if req.topic_ids:
            topics = list(
                db.execute(
                    select(SubjectTopic).where(
                        SubjectTopic.user_id == user_id,
                        SubjectTopic.id.in_(req.topic_ids),
                    )
                ).scalars().all()
            )
            for t in topics:
                context_parts.append(f"Topic: {t.title}")

        # Gather genuine weak topics from TopicAssessmentEvidence
        ev_rows = list(
            db.execute(
                select(TopicAssessmentEvidence).where(
                    TopicAssessmentEvidence.user_id == user_id,
                    TopicAssessmentEvidence.evidence_status == "needs_additional_practice",
                )
            ).scalars().all()
        )
        for ev in ev_rows[:6]:
            weak_topics.append(ev.topic_label)

        # Pull saved AcademicNote content if requested
        if req.note_ids or req.source_mode == "notes":
            stmt = select(AcademicNote).where(AcademicNote.user_id == user_id)
            if req.note_ids:
                stmt = stmt.where(AcademicNote.id.in_(req.note_ids))
            notes = list(db.execute(stmt.order_by(desc(AcademicNote.created_at)).limit(3)).scalars().all())
            for n in notes:
                context_parts.append(f"Study Note ({n.title}): {n.content_markdown[:800]}")

        # Verify requested document ownership & pull Hybrid RAG chunks
        selected_docs: List[UploadedDocument] = []
        if req.document_ids:
            docs_found = list(
                db.execute(
                    select(UploadedDocument).where(UploadedDocument.id.in_(req.document_ids))
                ).scalars().all()
            )
            found_map = {d.id: d for d in docs_found}
            for did in req.document_ids:
                d_obj = found_map.get(did)
                if not d_obj:
                    raise AppException(
                        "One or more selected documents were not found.",
                        status_code=status.HTTP_404_NOT_FOUND,
                        code="DOCUMENT_NOT_FOUND",
                    )
                if d_obj.user_id != user_id:
                    raise AppException(
                        "You do not have permission to access one or more selected documents.",
                        status_code=status.HTTP_403_FORBIDDEN,
                        code="DOCUMENT_ACCESS_DENIED",
                    )
                selected_docs.append(d_obj)
                context_parts.append(f"Selected Document: {d_obj.filename}")

        if req.source_mode in ("documents", "past_paper", "hybrid") or req.document_ids:
            query_str = " ".join(context_parts) or "key academic concepts definitions numericals"
            subj_filter = req.subject_ids[0] if len(req.subject_ids) == 1 else None
            doc_filter = req.document_ids[0] if len(req.document_ids) == 1 else None
            try:
                source_chunks, _rag_method = rag_service.hybrid_retrieve(
                    db=db,
                    user_id=user_id,
                    query=query_str[:300],
                    limit=6,
                    subject_id=subj_filter,
                    document_id=doc_filter,
                )
            except Exception as exc:
                logger.exception("Assessment RAG retrieval error for user_id=%s", user_id)
                raise AppException(
                    "Failed to retrieve document chunks for assessment generation.",
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    code="DOCUMENT_RETRIEVAL_ERROR",
                ) from exc
            if not source_chunks and selected_docs:
                for sd in selected_docs[:2]:
                    txt = (sd.extracted_text or "").strip()
                    if txt:
                        source_chunks.append({
                            "document_id": sd.id,
                            "document_title": sd.filename,
                            "page_number": 1,
                            "content": txt[:2400],
                        })

        if not context_parts and not weak_topics:
            # Fallback to student's enrolled subjects
            all_subjs = list(
                db.execute(
                    select(StudentSubject).where(StudentSubject.user_id == user_id).limit(4)
                ).scalars().all()
            )
            for s in all_subjs:
                context_parts.append(f"Subject: {s.code} {s.name}")

        topic_summary = " | ".join(context_parts) if context_parts else "University Core Curriculum Concepts"
        return topic_summary, source_chunks, weak_topics

    def _record_assessment_workflow(
        self,
        db: Session,
        user_id: int,
        title: str,
        mode: str,
        total_tokens: int,
        duration_ms: int,
        agents_list: List[str],
        status_str: str = "completed",
        error_msg: Optional[str] = None,
    ) -> str:
        wf_id = str(uuid.uuid4())
        now_utc = datetime.now(timezone.utc)
        wf_started_at = now_utc - timedelta(milliseconds=max(1, duration_ms))
        wf = AIWorkflow(
            id=wf_id,
            user_id=user_id,
            workflow_type="assessment",
            status=status_str,
            request_payload={"title": title, "mode": mode},
            summary=f"Assessment generation ({mode}) across {len(agents_list)} steps",
            total_tokens=total_tokens,
            estimated_cost_usd=round((float(total_tokens) / 1_000_000.0) * 0.15, 6),
            error_message=error_msg,
            started_at=wf_started_at,
            completed_at=now_utc,
        )
        db.add(wf)
        non_primary_overhead_ms = sum(2 if ag != "quiz" else 0 for ag in agents_list)
        quiz_duration_ms = max(1, duration_ms - non_primary_overhead_ms) if duration_ms > 0 else 1
        for idx, ag in enumerate(agents_list, start=1):
            step_duration = quiz_duration_ms if ag == "quiz" else 2
            db.add(
                AgentExecutionRecord(
                    workflow_id=wf_id,
                    user_id=user_id,
                    agent_name=ag,
                    step_number=idx,
                    status=status_str,
                    action_summary=f"Executed {ag} step for {mode} assessment.",
                    duration_ms=step_duration,
                    tokens_used=total_tokens if ag == "quiz" else 0,
                    error_message=error_msg if status_str == "failed" and ag == "quiz" else None,
                    started_at=wf_started_at,
                    completed_at=now_utc,
                )
            )
        return wf_id

    def generate_assessment(
        self, db: Session, user_id: int, req: AssessmentGenerateRequest
    ) -> Assessment:
        """
        Creates a validated Assessment (Practice Quiz, Timed Mock Exam, Adaptive Practice,
        Custom Blueprint, Question Bank Quiz, Incorrect Revision Quiz, or Practice Paper).
        """
        t0 = time.perf_counter() if "time" in globals() else 0.0
        import time as _time
        t0 = _time.perf_counter()

        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()

        # Validate incompatible quiz / examination configurations
        if req.mode == "mock_exam" and req.difficulty == "adaptive":
            raise AppException(
                "Adaptive difficulty cannot be enabled in fixed Timed Mock Examinations.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_ASSESSMENT_CONFIG",
            )
        if req.mode == "mock_exam" and req.immediate_feedback is True:
            raise AppException(
                "Immediate feedback is disabled during formal Timed Mock Examinations to preserve assessment integrity.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_ASSESSMENT_CONFIG",
            )
        if req.source_mode == "documents" and not req.document_ids:
            has_doc = db.execute(
                select(UploadedDocument.id).where(UploadedDocument.user_id == user_id).limit(1)
            ).scalar_one_or_none()
            if has_doc is None:
                raise AppException(
                    "No uploaded documents found. Upload a document in Document Library or select syllabus source mode.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="DOCUMENT_REQUIRED_FOR_SOURCE",
                )

        # Idempotent retry protection via client_request_id
        req_cid = (req.client_request_id or "").strip()
        if req_cid:
            recent_assess = list(
                db.execute(
                    select(Assessment)
                    .where(Assessment.user_id == user_id)
                    .order_by(desc(Assessment.created_at))
                    .limit(10)
                ).scalars().all()
            )
            for existing_a in recent_assess:
                if (existing_a.blueprint_json or {}).get("client_request_id") == req_cid:
                    return self.get_owned_assessment(db, user_id, existing_a.id)

        # Check custom blueprint validity if provided
        blueprint_total_marks = 0.0
        if req.sections:
            ok_bp, bp_marks, bp_errs = question_validator.validate_blueprint_sections(
                [s.model_dump() for s in req.sections]
            )
            if not ok_bp:
                raise AppException(
                    f"Invalid examination blueprint: {'; '.join(bp_errs)}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_BLUEPRINT",
                )
            blueprint_total_marks = bp_marks

        # Resolve Question Bank / Incorrect Revision direct selection without unneeded AI calls
        selected_bank_items: List[QuestionBankItem] = []
        if req.source_mode == "question_bank" or req.question_bank_item_ids:
            stmt = select(QuestionBankItem).where(QuestionBankItem.user_id == user_id)
            if req.question_bank_item_ids:
                stmt = stmt.where(QuestionBankItem.id.in_(req.question_bank_item_ids))
            elif req.subject_ids:
                stmt = stmt.where(QuestionBankItem.subject_id.in_(req.subject_ids))
            selected_bank_items = list(db.execute(stmt.limit(req.question_count)).scalars().all())
            if not selected_bank_items:
                raise AppException(
                    "No saved questions found matching your Question Bank filter.",
                    status_code=404,
                    code="QUESTION_BANK_EMPTY",
                )
        elif req.mode == "incorrect_revision":
            wrong_q_rows = list(
                db.execute(
                    select(AttemptAnswer, AssessmentQuestion)
                    .join(AssessmentQuestion, AttemptAnswer.question_id == AssessmentQuestion.id)
                    .where(
                        AttemptAnswer.user_id == user_id,
                        AttemptAnswer.is_correct.is_(False),
                    )
                    .order_by(desc(AttemptAnswer.created_at))
                    .limit(req.question_count)
                ).all()
            )
            if not wrong_q_rows:
                raise AppException(
                    "Complete a practice quiz to unlock personalized incorrect-answer revision.",
                    status_code=400,
                    code="NO_INCORRECT_HISTORY",
                )

        topic_summary, source_chunks, weak_topics = self._gather_generation_context(db, user_id, req)
        origin_default = (
            "document_grounded"
            if source_chunks and req.source_mode in ("documents", "past_paper")
            else "ai_generated_practice"
        )
        effective_diff = (
            req.difficulty if req.difficulty != "adaptive" else "medium"
        )
        immediate_fb = (
            req.immediate_feedback
            if req.immediate_feedback is not None
            else (req.mode in ("practice", "adaptive", "incorrect_revision"))
        )
        time_limit = req.time_limit_minutes
        if req.mode == "mock_exam" and not time_limit:
            time_limit = max(15, req.question_count * 2)

        assess = Assessment(
            user_id=user_id,
            title=(req.title or f"{req.mode.replace('_', ' ').title()}: {topic_summary[:60]}").strip()[:255],
            description=f"Generated from {req.source_mode} context ({topic_summary[:180]})",
            mode=req.mode,
            source_mode=req.source_mode,
            subject_ids_json=req.subject_ids,
            unit_ids_json=req.unit_ids,
            topic_ids_json=req.topic_ids,
            document_ids_json=req.document_ids,
            language=req.language,
            difficulty=req.difficulty,
            academic_system=req.academic_system,
            total_questions=0,
            total_marks=0.0,
            time_limit_minutes=time_limit,
            negative_marking_ratio=req.negative_marking_ratio,
            partial_marking_enabled=req.partial_marking_enabled,
            immediate_feedback=immediate_fb,
            show_explanations=req.show_explanations,
            instructions=req.instructions
            or (
                "Timed examination mode: answers are auto-saved, timer is server-authoritative, "
                "and answer keys unlock strictly after final submission."
                if req.mode == "mock_exam"
                else "Read each question carefully. Explanations unlock upon checking or completion."
            ),
            blueprint_json={
                "configured_sections": [s.model_dump() for s in req.sections],
                "declared_total_marks": blueprint_total_marks,
                **({"client_request_id": req_cid} if req_cid else {}),
            },
            generation_status="ready",
        )
        db.add(assess)
        db.flush()

        built_questions: List[AssessmentQuestion] = []
        total_tokens = 0
        warnings: List[str] = []
        seen_hashes: Set[str] = set()
        order_idx = 0

        # Mode Path A: Incorrect Revision from historical AttemptAnswers
        if req.mode == "incorrect_revision":
            for _, src_q in wrong_q_rows:
                q_hash = compute_question_hash(src_q.prompt_text, src_q.question_type)
                if q_hash in seen_hashes:
                    continue
                seen_hashes.add(q_hash)
                built_questions.append(
                    AssessmentQuestion(
                        assessment_id=assess.id,
                        user_id=user_id,
                        order_index=order_idx,
                        question_type=src_q.question_type,
                        subject_id=src_q.subject_id,
                        unit_id=src_q.unit_id,
                        topic_id=src_q.topic_id,
                        topic_label=src_q.topic_label,
                        difficulty=src_q.difficulty,
                        max_marks=src_q.max_marks,
                        negative_marks=0.0,
                        origin_type=src_q.origin_type,
                        prompt_text=src_q.prompt_text,
                        code_snippet=src_q.code_snippet,
                        diagram_mermaid=src_q.diagram_mermaid,
                        options_json=src_q.options_json,
                        correct_answer_json=src_q.correct_answer_json,
                        answer_explanation=src_q.answer_explanation,
                        rubric_json=src_q.rubric_json,
                        numerical_config_json=src_q.numerical_config_json,
                        accepted_variants_json=src_q.accepted_variants_json,
                        citations_json=src_q.citations_json,
                        hints_json=src_q.hints_json,
                    )
                )
                order_idx += 1

        # Mode Path B: Direct from Saved Question Bank
        elif selected_bank_items:
            for bq in selected_bank_items:
                neg_m = round(bq.default_marks * req.negative_marking_ratio, 2) if bq.question_type in OBJECTIVE_TYPES else 0.0
                built_questions.append(
                    AssessmentQuestion(
                        assessment_id=assess.id,
                        question_bank_item_id=bq.id,
                        user_id=user_id,
                        order_index=order_idx,
                        question_type=bq.question_type,
                        subject_id=bq.subject_id,
                        unit_id=bq.unit_id,
                        topic_id=bq.topic_id,
                        difficulty=bq.difficulty,
                        max_marks=bq.default_marks,
                        negative_marks=neg_m,
                        origin_type=bq.origin_type,
                        prompt_text=bq.prompt_text,
                        code_snippet=bq.code_snippet,
                        diagram_mermaid=bq.diagram_mermaid,
                        options_json=bq.options_json,
                        correct_answer_json=bq.correct_answer_json,
                        answer_explanation=bq.answer_explanation,
                        rubric_json=bq.rubric_json,
                        numerical_config_json=bq.numerical_config_json,
                        accepted_variants_json=bq.accepted_variants_json,
                        citations_json=bq.citations_json,
                        hints_json=bq.hints_json,
                    )
                )
                order_idx += 1

        # Mode Path C: Custom Section Blueprint Generation (Real Batched AI)
        elif req.sections:
            for s_idx, sec_spec in enumerate(req.sections, start=1):
                req_cnt = sec_spec.required_count or sec_spec.question_count
                sec_row = AssessmentSection(
                    assessment_id=assess.id,
                    user_id=user_id,
                    section_label=sec_spec.section_label,
                    title=sec_spec.title,
                    section_order=s_idx,
                    question_type=sec_spec.question_type,
                    difficulty=sec_spec.difficulty,
                    question_count=sec_spec.question_count,
                    required_count=req_cnt,
                    marks_per_question=sec_spec.marks_per_question,
                    total_section_marks=round(req_cnt * sec_spec.marks_per_question, 2),
                    negative_marks_per_wrong=sec_spec.negative_marks_per_wrong,
                )
                db.add(sec_row)
                db.flush()

                rem = sec_spec.question_count
                while rem > 0:
                    batch_n = min(rem, 10)
                    gen_list, meta = quiz_agent.generate_validated_questions_ai(
                        db=db,
                        profile=profile,
                        topic_context=f"{topic_summary} | Section {sec_spec.section_label}: {sec_spec.title}",
                        question_types=[sec_spec.question_type],
                        difficulty=sec_spec.difficulty,
                        count=batch_n,
                        language=req.language,
                        marks_per_question=sec_spec.marks_per_question,
                        source_chunks=source_chunks,
                        weak_topics=weak_topics,
                        seen_hashes=seen_hashes,
                    )
                    total_tokens += int(meta.get("tokens_used") or 0)
                    warnings.extend(meta.get("validation_warnings") or [])
                    if not gen_list:
                        warnings.append(f"Section {sec_spec.section_label} returned fewer valid questions than requested.")
                        break
                    for qd in gen_list:
                        seen_hashes.add(qd["content_hash"])
                        built_questions.append(
                            self._make_question_and_bank_row(
                                db=db,
                                assess_id=assess.id,
                                section_id=sec_row.id,
                                user_id=user_id,
                                order_idx=order_idx,
                                qd=qd,
                                req=req,
                                neg_marks=sec_spec.negative_marks_per_wrong,
                                origin_default=origin_default,
                            )
                        )
                        order_idx += 1
                    rem -= batch_n

        # Mode Path D: Standard Quiz / Mock Exam / Adaptive Practice / Paper (Real Batched AI)
        else:
            rem = req.question_count
            if req.mode == "adaptive" and req.question_count >= 3:
                # Generate progressive difficulty tiers so adaptive stepping selects unseen items dynamically
                tier_specs = [("easy", max(1, req.question_count // 3)), ("medium", max(1, req.question_count // 3))]
                used = sum(cnt for _, cnt in tier_specs)
                tier_specs.append(("hard", max(1, req.question_count - used)))
                for tier_diff, tier_cnt in tier_specs:
                    if rem <= 0:
                        break
                    take_n = min(rem, tier_cnt)
                    gen_list, meta = quiz_agent.generate_validated_questions_ai(
                        db=db,
                        profile=profile,
                        topic_context=topic_summary,
                        question_types=req.question_types or ["mcq"],
                        difficulty=tier_diff,
                        count=take_n,
                        language=req.language,
                        source_chunks=source_chunks,
                        weak_topics=weak_topics,
                        seen_hashes=seen_hashes,
                    )
                    total_tokens += int(meta.get("tokens_used") or 0)
                    warnings.extend(meta.get("validation_warnings") or [])
                    for qd in gen_list:
                        seen_hashes.add(qd["content_hash"])
                        neg_m = (
                            round(qd["max_marks"] * req.negative_marking_ratio, 2)
                            if qd["question_type"] in OBJECTIVE_TYPES
                            else 0.0
                        )
                        built_questions.append(
                            self._make_question_and_bank_row(
                                db=db,
                                assess_id=assess.id,
                                section_id=None,
                                user_id=user_id,
                                order_idx=order_idx,
                                qd=qd,
                                req=req,
                                neg_marks=neg_m,
                                origin_default=origin_default,
                            )
                        )
                        order_idx += 1
                    rem -= len(gen_list)
            else:
                batches = math.ceil(req.question_count / 10)
                for _ in range(batches):
                    batch_n = min(rem, 10)
                    if batch_n <= 0:
                        break
                    gen_list, meta = quiz_agent.generate_validated_questions_ai(
                        db=db,
                        profile=profile,
                        topic_context=topic_summary,
                        question_types=req.question_types or ["mcq"],
                        difficulty=effective_diff,
                        count=batch_n,
                        language=req.language,
                        source_chunks=source_chunks,
                        weak_topics=weak_topics,
                        seen_hashes=seen_hashes,
                    )
                    total_tokens += int(meta.get("tokens_used") or 0)
                    warnings.extend(meta.get("validation_warnings") or [])
                    if not gen_list:
                        break
                    for qd in gen_list:
                        seen_hashes.add(qd["content_hash"])
                        neg_m = (
                            round(qd["max_marks"] * req.negative_marking_ratio, 2)
                            if qd["question_type"] in OBJECTIVE_TYPES
                            else 0.0
                        )
                        built_questions.append(
                            self._make_question_and_bank_row(
                                db=db,
                                assess_id=assess.id,
                                section_id=None,
                                user_id=user_id,
                                order_idx=order_idx,
                                qd=qd,
                                req=req,
                                neg_marks=neg_m,
                                origin_default=origin_default,
                            )
                        )
                        order_idx += 1
                    rem -= batch_n

        if not built_questions:
            db.rollback()
            raise AppException(
                "No valid academic questions could be generated and verified for this configuration.",
                status_code=502,
                code="ASSESSMENT_GENERATION_EMPTY",
            )

        for q_row in built_questions:
            db.add(q_row)

        assess.total_questions = len(built_questions)
        assess.total_marks = (
            blueprint_total_marks
            if req.sections and blueprint_total_marks > 0
            else round(sum(q.max_marks for q in built_questions), 2)
        )
        if assess.total_questions < req.question_count and not req.sections and not selected_bank_items and req.mode != "incorrect_revision":
            assess.generation_status = "partial"
            assess.generation_notes = (
                f"Requested {req.question_count} questions; {assess.total_questions} passed strict structural validation."
            )
        elif warnings:
            assess.generation_notes = "; ".join(warnings[:3])

        dur_ms = int((_time.perf_counter() - t0) * 1000)
        agents_seq = ["supervisor", "syllabus"]
        if req.mode in ("mock_exam", "paper"):
            agents_seq.append("exam_strategy")
        if source_chunks:
            agents_seq.append("resource")
        agents_seq.extend(["progress", "quiz", "question_validator"])

        assess.workflow_id = self._record_assessment_workflow(
            db=db,
            user_id=user_id,
            title=assess.title,
            mode=assess.mode,
            total_tokens=total_tokens,
            duration_ms=dur_ms,
            agents_list=agents_seq,
        )

        db.commit()
        db.refresh(assess)
        return self.get_owned_assessment(db, user_id, assess.id)

    def _make_question_and_bank_row(
        self,
        db: Session,
        assess_id: int,
        section_id: Optional[int],
        user_id: int,
        order_idx: int,
        qd: Dict[str, Any],
        req: AssessmentGenerateRequest,
        neg_marks: float,
        origin_default: str,
    ) -> AssessmentQuestion:
        subj_id = qd.get("subject_id") or (req.subject_ids[0] if len(req.subject_ids) == 1 else None)
        unit_id = qd.get("unit_id") or (req.unit_ids[0] if len(req.unit_ids) == 1 else None)
        topic_id = qd.get("topic_id") or (req.topic_ids[0] if len(req.topic_ids) == 1 else None)

        # Save clean reusable copy in student QuestionBank if hash does not already exist
        bank_id = None
        existing_bank = db.execute(
            select(QuestionBankItem).where(
                QuestionBankItem.user_id == user_id,
                QuestionBankItem.content_hash == qd["content_hash"],
            )
        ).scalar_one_or_none()
        if existing_bank:
            bank_id = existing_bank.id
        else:
            bank_item = QuestionBankItem(
                user_id=user_id,
                subject_id=subj_id,
                unit_id=unit_id,
                topic_id=topic_id,
                question_type=qd["question_type"],
                difficulty=qd["difficulty"],
                origin_type=origin_default,
                prompt_text=qd["prompt_text"],
                code_snippet=qd.get("code_snippet"),
                diagram_mermaid=qd.get("diagram_mermaid"),
                options_json=qd["options_json"],
                correct_answer_json=qd["correct_answer_json"],
                answer_explanation=qd["answer_explanation"],
                rubric_json=qd["rubric_json"],
                numerical_config_json=qd["numerical_config_json"],
                accepted_variants_json=qd["accepted_variants_json"],
                citations_json=qd["citations_json"],
                hints_json=qd["hints_json"],
                default_marks=qd["max_marks"],
                content_hash=qd["content_hash"],
            )
            db.add(bank_item)
            db.flush()
            bank_id = bank_item.id

        return AssessmentQuestion(
            assessment_id=assess_id,
            section_id=section_id,
            question_bank_item_id=bank_id,
            user_id=user_id,
            order_index=order_idx,
            question_type=qd["question_type"],
            subject_id=subj_id,
            unit_id=unit_id,
            topic_id=topic_id,
            topic_label=qd.get("topic_label"),
            difficulty=qd["difficulty"],
            max_marks=qd["max_marks"],
            negative_marks=neg_marks,
            origin_type=origin_default,
            prompt_text=qd["prompt_text"],
            code_snippet=qd.get("code_snippet"),
            diagram_mermaid=qd.get("diagram_mermaid"),
            options_json=qd["options_json"],
            correct_answer_json=qd["correct_answer_json"],
            answer_explanation=qd["answer_explanation"],
            rubric_json=qd["rubric_json"],
            numerical_config_json=qd["numerical_config_json"],
            accepted_variants_json=qd["accepted_variants_json"],
            citations_json=qd["citations_json"],
            hints_json=qd["hints_json"],
        )

    # ------------------------------------------------------------------
    # Retrieval (Safe Active Questions Only — Answer Keys Hidden)
    # ------------------------------------------------------------------

    def get_owned_assessment(self, db: Session, user_id: int, assessment_id: int) -> Assessment:
        assess = db.execute(
            select(Assessment)
            .where(Assessment.id == assessment_id, Assessment.user_id == user_id)
            .options(selectinload(Assessment.sections), selectinload(Assessment.questions))
        ).scalar_one_or_none()
        if not assess:
            raise AppException("Assessment not found.", status_code=404, code="ASSESSMENT_NOT_FOUND")
        assess.questions.sort(key=lambda x: x.order_index)
        return assess

    def _serialize_assessment_summary(
        self,
        assess: Assessment,
        subj_names_map: Dict[int, str],
        attempts_by_aid: Dict[int, List[AssessmentAttempt]],
    ) -> Dict[str, Any]:
        atts = attempts_by_aid.get(assess.id, [])
        latest = atts[0] if atts else None
        is_arch = bool((assess.blueprint_json or {}).get("is_archived", False))
        latest_pct = (
            round((latest.obtained_marks / latest.total_max_marks) * 100.0, 1)
            if latest and latest.status in ("submitted", "evaluated", "expired") and latest.total_max_marks > 0
            else None
        )
        return {
            "id": assess.id,
            "title": assess.title,
            "description": assess.description,
            "mode": assess.mode,
            "source_mode": assess.source_mode,
            "subject_ids_json": assess.subject_ids_json or [],
            "subject_names": [subj_names_map[sid] for sid in (assess.subject_ids_json or []) if sid in subj_names_map],
            "language": assess.language,
            "difficulty": assess.difficulty,
            "academic_system": assess.academic_system,
            "total_questions": assess.total_questions,
            "total_marks": assess.total_marks,
            "time_limit_minutes": assess.time_limit_minutes,
            "negative_marking_ratio": assess.negative_marking_ratio,
            "immediate_feedback": assess.immediate_feedback,
            "generation_status": assess.generation_status,
            "generation_notes": assess.generation_notes,
            "created_at": assess.created_at,
            "attempts_count": len(atts),
            "latest_attempt_id": latest.id if latest else None,
            "latest_attempt_status": latest.status if latest else "not_started",
            "latest_score_percent": latest_pct,
            "is_archived": is_arch,
        }

    def list_assessments(
        self,
        db: Session,
        user_id: int,
        mode: Optional[str] = None,
        subject_id: Optional[int] = None,
        difficulty: Optional[str] = None,
        status_filter: Optional[str] = None,
        search_q: Optional[str] = None,
        sort_order: str = "newest",
        include_archived: bool = False,
    ) -> List[Dict[str, Any]]:
        stmt = select(Assessment).where(Assessment.user_id == user_id)
        if mode:
            stmt = stmt.where(Assessment.mode == mode)
        if difficulty:
            stmt = stmt.where(Assessment.difficulty == difficulty)
        stmt = stmt.order_by(Assessment.created_at.asc() if sort_order == "oldest" else desc(Assessment.created_at)).limit(80)
        rows = list(db.execute(stmt).scalars().all())

        subj_names_map = {
            s.id: f"{s.code} - {s.name}"
            for s in db.execute(select(StudentSubject).where(StudentSubject.user_id == user_id)).scalars().all()
        }
        attempts_rows = list(
            db.execute(
                select(AssessmentAttempt)
                .where(AssessmentAttempt.user_id == user_id)
                .order_by(desc(AssessmentAttempt.created_at))
            ).scalars().all()
        )
        attempts_by_aid: Dict[int, List[AssessmentAttempt]] = {}
        for att in attempts_rows:
            attempts_by_aid.setdefault(att.assessment_id, []).append(att)

        out: List[Dict[str, Any]] = []
        q_low = (search_q or "").strip().lower()
        for a in rows:
            if subject_id and subject_id not in (a.subject_ids_json or []):
                continue
            if q_low and q_low not in a.title.lower() and q_low not in (a.description or "").lower():
                continue
            summary = self._serialize_assessment_summary(a, subj_names_map, attempts_by_aid)
            if not include_archived and summary["is_archived"] and status_filter != "archived":
                continue
            if status_filter == "archived" and not summary["is_archived"]:
                continue
            elif status_filter == "not_started" and summary["latest_attempt_status"] != "not_started":
                continue
            elif status_filter == "in_progress" and summary["latest_attempt_status"] != "in_progress":
                continue
            elif status_filter == "completed" and summary["latest_attempt_status"] not in ("submitted", "evaluated", "expired"):
                continue
            out.append(summary)
        return out

    def set_assessment_archived(
        self, db: Session, user_id: int, assessment_id: int, archived: bool = True
    ) -> Dict[str, Any]:
        assess = self.get_owned_assessment(db, user_id, assessment_id)
        bp = dict(assess.blueprint_json or {})
        bp["is_archived"] = archived
        assess.blueprint_json = bp
        db.commit()
        db.refresh(assess)
        subj_names_map = {
            s.id: f"{s.code} - {s.name}"
            for s in db.execute(select(StudentSubject).where(StudentSubject.user_id == user_id)).scalars().all()
        }
        atts = list(
            db.execute(
                select(AssessmentAttempt)
                .where(AssessmentAttempt.assessment_id == assess.id, AssessmentAttempt.user_id == user_id)
                .order_by(desc(AssessmentAttempt.created_at))
            ).scalars().all()
        )
        return self._serialize_assessment_summary(assess, subj_names_map, {assess.id: atts})

    # ------------------------------------------------------------------
    # Attempt Lifecycle: Start, Resume, Server Expiration, Auto-Save & Submit
    # ------------------------------------------------------------------

    def _remaining_seconds(self, attempt: AssessmentAttempt) -> Optional[int]:
        if not attempt.server_expires_at:
            return None
        now = datetime.now(timezone.utc)
        exp = _as_utc(attempt.server_expires_at)
        return max(0, int((exp - now).total_seconds()))

    def _enforce_expiration(self, db: Session, attempt: AssessmentAttempt) -> bool:
        """Returns True if attempt was in_progress and just expired on server."""
        if attempt.status != "in_progress" or not attempt.server_expires_at:
            return False
        now = datetime.now(timezone.utc)
        if now >= _as_utc(attempt.server_expires_at):
            self._finalize_and_score_attempt(db, attempt, expired_by_server=True)
            return True
        return False

    def start_or_resume_attempt(
        self, db: Session, user_id: int, assessment_id: int, force_new: bool = False
    ) -> Dict[str, Any]:
        assess = self.get_owned_assessment(db, user_id, assessment_id)

        if not force_new:
            active = db.execute(
                select(AssessmentAttempt)
                .where(
                    AssessmentAttempt.assessment_id == assess.id,
                    AssessmentAttempt.user_id == user_id,
                    AssessmentAttempt.status == "in_progress",
                )
                .options(selectinload(AssessmentAttempt.answers))
            ).scalar_one_or_none()
            if active:
                self._enforce_expiration(db, active)
                if active.status == "in_progress":
                    return self._serialize_attempt_state(db, assess, active)

        max_num = (
            db.scalar(
                select(func.max(AssessmentAttempt.attempt_number)).where(
                    AssessmentAttempt.assessment_id == assess.id,
                    AssessmentAttempt.user_id == user_id,
                )
            )
            or 0
        )
        now = datetime.now(timezone.utc)
        expires_at = (
            now + timedelta(minutes=assess.time_limit_minutes)
            if assess.time_limit_minutes
            else None
        )
        start_diff = assess.difficulty if assess.difficulty in DIFFICULTY_LADDER else "medium"
        attempt = AssessmentAttempt(
            assessment_id=assess.id,
            user_id=user_id,
            attempt_number=int(max_num) + 1,
            status="in_progress",
            started_at=now,
            server_expires_at=expires_at,
            last_saved_at=now,
            adaptive_current_difficulty=start_diff,
            total_max_marks=assess.total_marks,
            unanswered_count=assess.total_questions,
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
        return self._serialize_attempt_state(db, assess, attempt)

    def get_attempt_detail(self, db: Session, user_id: int, attempt_id: int) -> Dict[str, Any]:
        attempt = db.execute(
            select(AssessmentAttempt)
            .where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user_id)
            .options(selectinload(AssessmentAttempt.answers))
        ).scalar_one_or_none()
        if not attempt:
            raise AppException("Assessment attempt not found.", status_code=404, code="ATTEMPT_NOT_FOUND")
        self._enforce_expiration(db, attempt)
        assess = self.get_owned_assessment(db, user_id, attempt.assessment_id)
        return self._serialize_attempt_state(db, assess, attempt)

    def save_attempt_answer(
        self, db: Session, user_id: int, attempt_id: int, payload: AttemptAnswerSaveRequest
    ) -> Dict[str, Any]:
        attempt = db.execute(
            select(AssessmentAttempt)
            .where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user_id)
            .options(selectinload(AssessmentAttempt.answers))
        ).scalar_one_or_none()
        if not attempt:
            raise AppException("Attempt not found.", status_code=404, code="ATTEMPT_NOT_FOUND")

        assess = self.get_owned_assessment(db, user_id, attempt.assessment_id)
        if self._enforce_expiration(db, attempt) or attempt.status != "in_progress":
            raise AppException(
                "This examination attempt has already ended or expired and cannot be modified.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="ATTEMPT_LOCKED",
            )

        q = next((x for x in assess.questions if x.id == payload.question_id), None)
        if not q:
            raise AppException("Question does not belong to this assessment.", status_code=404, code="QUESTION_NOT_IN_ASSESSMENT")

        ans = next((a for a in attempt.answers if a.question_id == q.id), None)
        if not ans:
            ans = AttemptAnswer(
                attempt_id=attempt.id,
                question_id=q.id,
                user_id=user_id,
                max_marks=q.max_marks,
            )
            db.add(ans)

        ans.answer_payload_json = payload.answer_payload
        if payload.is_marked_for_review is not None:
            ans.is_marked_for_review = payload.is_marked_for_review
        if payload.is_skipped is not None:
            ans.is_skipped = payload.is_skipped
        if payload.request_hint:
            ans.hint_used = True
        attempt.last_saved_at = datetime.now(timezone.utc)

        immediate_result = None
        # Only score immediately in practice/adaptive/revision mode with immediate_feedback=True (NEVER in timed mock_exam!)
        if assess.mode != "mock_exam" and assess.immediate_feedback and not payload.is_skipped:
            if q.question_type in OBJECTIVE_TYPES:
                sc_stat, is_ok, marks_val, fb = score_objective_answer(
                    q, payload.answer_payload, partial_marking_enabled=assess.partial_marking_enabled
                )
                ans.scoring_status = sc_stat
                ans.is_correct = is_ok
                ans.awarded_marks = marks_val
                ans.evaluation_feedback_json = fb
                immediate_result = {
                    "is_correct": is_ok,
                    "awarded_marks": marks_val,
                    "max_marks": q.max_marks,
                    "explanation": q.answer_explanation,
                    "correct_answer": q.correct_answer_json,
                    "feedback": fb,
                }
                if assess.mode == "adaptive":
                    recent = [a.is_correct for a in attempt.answers if a.is_correct is not None]
                    if is_ok is not None:
                        recent.append(is_ok)
                    attempt.adaptive_current_difficulty = _compute_next_adaptive_difficulty(
                        attempt.adaptive_current_difficulty, recent
                    )

        db.commit()
        db.refresh(attempt)

        hint_text = None
        if payload.request_hint and q.hints_json:
            hint_text = q.hints_json[0]

        full_state = self._serialize_attempt_state(db, assess, attempt)
        return {
            **full_state,
            "saved": True,
            "question_id": q.id,
            "last_saved_at": attempt.last_saved_at,
            "remaining_seconds": self._remaining_seconds(attempt),
            "adaptive_current_difficulty": attempt.adaptive_current_difficulty,
            "hint": hint_text,
            "immediate_feedback": immediate_result,
        }

    def submit_attempt(
        self,
        db: Session,
        user_id: int,
        attempt_id: int,
        idempotency_key: Optional[str] = None,
        trailing_answers: Optional[List[AttemptAnswerSaveRequest]] = None,
    ) -> Dict[str, Any]:
        attempt = db.execute(
            select(AssessmentAttempt)
            .where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user_id)
            .options(selectinload(AssessmentAttempt.answers))
        ).scalar_one_or_none()
        if not attempt:
            raise AppException("Attempt not found.", status_code=404, code="ATTEMPT_NOT_FOUND")

        assess = self.get_owned_assessment(db, user_id, attempt.assessment_id)

        # Idempotent guard: repeated submit returns existing evaluated result cleanly!
        if attempt.status in ("submitted", "evaluated", "expired"):
            return self._serialize_attempt_state(db, assess, attempt)
        if idempotency_key and attempt.idempotency_key == idempotency_key:
            return self._serialize_attempt_state(db, assess, attempt)

        # Check expiration BEFORE trusting any trailing answers submitted after time ran out
        expired_now = (
            attempt.server_expires_at is not None
            and datetime.now(timezone.utc) > (_as_utc(attempt.server_expires_at) + timedelta(seconds=5))
        )

        if not expired_now and trailing_answers:
            for ta in trailing_answers:
                ans = next((a for a in attempt.answers if a.question_id == ta.question_id), None)
                q = next((x for x in assess.questions if x.id == ta.question_id), None)
                if not q:
                    continue
                if not ans:
                    ans = AttemptAnswer(
                        attempt_id=attempt.id, question_id=q.id, user_id=user_id, max_marks=q.max_marks
                    )
                    db.add(ans)
                    attempt.answers.append(ans)
                ans.answer_payload_json = ta.answer_payload
                if ta.is_marked_for_review is not None:
                    ans.is_marked_for_review = ta.is_marked_for_review
                if ta.is_skipped is not None:
                    ans.is_skipped = ta.is_skipped

        if idempotency_key:
            attempt.idempotency_key = idempotency_key

        self._finalize_and_score_attempt(db, attempt, expired_by_server=expired_now)
        return self._serialize_attempt_state(db, assess, attempt)

    def _finalize_and_score_attempt(
        self, db: Session, attempt: AssessmentAttempt, expired_by_server: bool = False
    ) -> None:
        assess = self.get_owned_assessment(db, attempt.user_id, attempt.assessment_id)
        profile = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == attempt.user_id)
        ).scalar_one_or_none()

        now = datetime.now(timezone.utc)
        attempt.submitted_at = now
        started_utc = _as_utc(attempt.started_at) or now
        attempt.time_spent_seconds = max(1, int((now - started_utc).total_seconds()))

        ans_by_qid = {a.question_id: a for a in attempt.answers}
        obj_marks = 0.0
        subj_marks = 0.0
        correct_cnt = 0
        incorrect_cnt = 0
        unanswered_cnt = 0
        pending_subj = 0

        for q in assess.questions:
            ans = ans_by_qid.get(q.id)
            if not ans:
                ans = AttemptAnswer(
                    attempt_id=attempt.id,
                    question_id=q.id,
                    user_id=attempt.user_id,
                    answer_payload_json={},
                    scoring_status="unanswered",
                    max_marks=q.max_marks,
                )
                db.add(ans)
                ans_by_qid[q.id] = ans

            if ans.is_skipped:
                ans.scoring_status = "unanswered"
                ans.is_correct = None
                ans.awarded_marks = 0.0
                unanswered_cnt += 1
                continue

            if q.question_type in OBJECTIVE_TYPES:
                sc_stat, is_ok, marks_val, fb = score_objective_answer(
                    q, ans.answer_payload_json, partial_marking_enabled=assess.partial_marking_enabled
                )
                ans.scoring_status = sc_stat
                ans.is_correct = is_ok
                ans.awarded_marks = marks_val
                ans.evaluation_feedback_json = fb
                if sc_stat == "unanswered":
                    unanswered_cnt += 1
                else:
                    obj_marks += marks_val
                    if is_ok:
                        correct_cnt += 1
                    else:
                        incorrect_cnt += 1
            else:
                stu_txt = (
                    str(
                        ans.answer_payload_json.get("text")
                        or ans.answer_payload_json.get("code")
                        or ans.answer_payload_json.get("answer")
                        or ""
                    )
                    if isinstance(ans.answer_payload_json, dict)
                    else str(ans.answer_payload_json or "")
                ).strip()
                if not stu_txt:
                    ans.scoring_status = "unanswered"
                    ans.is_correct = None
                    ans.awarded_marks = 0.0
                    unanswered_cnt += 1
                else:
                    sc_stat, is_ok, marks_val, fb = answer_evaluator.evaluate_subjective_answer(
                        db=db,
                        profile=profile,
                        question=q,
                        student_text=stu_txt,
                        evaluation_version=attempt.evaluation_version,
                    )
                    ans.scoring_status = sc_stat
                    ans.is_correct = is_ok
                    ans.awarded_marks = marks_val
                    ans.evaluation_feedback_json = fb
                    if sc_stat == "ai_estimated":
                        subj_marks += marks_val
                        if is_ok:
                            correct_cnt += 1
                        else:
                            incorrect_cnt += 1
                    else:
                        pending_subj += 1

            # Update QuestionBank statistics cleanly
            if q.question_bank_item_id and ans.scoring_status in ("auto_scored", "ai_estimated"):
                bq = db.execute(
                    select(QuestionBankItem).where(QuestionBankItem.id == q.question_bank_item_id)
                ).scalar_one_or_none()
                if bq:
                    bq.times_attempted = (bq.times_attempted or 0) + 1
                    if ans.is_correct:
                        bq.times_correct = (bq.times_correct or 0) + 1

        attempt.objective_marks = round(obj_marks, 2)
        attempt.ai_estimated_subjective_marks = round(subj_marks, 2)
        attempt.obtained_marks = round(max(0.0, obj_marks + subj_marks), 2)
        attempt.correct_count = correct_cnt
        attempt.incorrect_count = incorrect_cnt
        attempt.unanswered_count = unanswered_cnt
        attempt.pending_subjective_count = pending_subj
        attempt.status = "expired" if expired_by_server else ("submitted" if pending_subj > 0 else "evaluated")

        self._record_attempt_evidence_and_recommendations(db, assess, attempt, ans_by_qid)
        db.commit()
        db.refresh(attempt)

        from app.services.learning_evidence_service import learning_evidence_service
        ev_type = "mock_exam_submitted" if assess.mode in ("mock_exam", "paper") else "quiz_submitted"
        subj_ids = assess.subject_ids_json or []
        top_ids = assess.topic_ids_json or []
        learning_evidence_service.safe_emit(
            db,
            user_id=attempt.user_id,
            event_type=ev_type,
            source_table="assessment_attempts",
            source_record_id=attempt.id,
            subject_id=subj_ids[0] if len(subj_ids) == 1 else None,
            topic_id=top_ids[0] if len(top_ids) == 1 else None,
            metadata={
                "assessment_id": assess.id,
                "mode": assess.mode,
                "obtained_marks": attempt.obtained_marks,
                "max_marks": assess.total_marks,
                "correct_count": attempt.correct_count,
                "incorrect_count": attempt.incorrect_count,
            },
        )

    def reevaluate_subjective_question(
        self, db: Session, user_id: int, attempt_id: int, question_id: int
    ) -> Dict[str, Any]:
        """Re-runs AI subjective evaluation for a submitted question and bumps evaluation_version."""
        attempt = db.execute(
            select(AssessmentAttempt)
            .where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user_id)
            .options(selectinload(AssessmentAttempt.answers))
        ).scalar_one_or_none()
        if not attempt or attempt.status == "in_progress":
            raise AppException("Attempt must be submitted before requesting re-evaluation.", status_code=400, code="ATTEMPT_NOT_SUBMITTED")

        assess = self.get_owned_assessment(db, user_id, attempt.assessment_id)
        q = next((x for x in assess.questions if x.id == question_id), None)
        ans = next((a for a in attempt.answers if a.question_id == question_id), None)
        if not q or not ans or q.question_type in OBJECTIVE_TYPES:
            raise AppException("Only subjective questions support AI re-evaluation.", status_code=400, code="NOT_SUBJECTIVE")

        profile = db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id)).scalar_one_or_none()
        stu_txt = (
            str(ans.answer_payload_json.get("text") or ans.answer_payload_json.get("code") or "")
            if isinstance(ans.answer_payload_json, dict)
            else str(ans.answer_payload_json or "")
        ).strip()
        attempt.evaluation_version += 1
        sc_stat, is_ok, marks_val, fb = answer_evaluator.evaluate_subjective_answer(
            db, profile, q, stu_txt, evaluation_version=attempt.evaluation_version
        )
        ans.scoring_status = sc_stat
        ans.is_correct = is_ok
        ans.awarded_marks = marks_val
        ans.evaluation_feedback_json = fb

        # Recompute totals
        attempt.objective_marks = round(sum(a.awarded_marks for a in attempt.answers if a.scoring_status == "auto_scored"), 2)
        attempt.ai_estimated_subjective_marks = round(sum(a.awarded_marks for a in attempt.answers if a.scoring_status == "ai_estimated"), 2)
        attempt.obtained_marks = round(max(0.0, attempt.objective_marks + attempt.ai_estimated_subjective_marks), 2)
        attempt.pending_subjective_count = sum(1 for a in attempt.answers if a.scoring_status in ("pending_ai", "ai_failed"))
        if attempt.pending_subjective_count == 0 and attempt.status == "submitted":
            attempt.status = "evaluated"
        db.commit()
        return self._serialize_attempt_state(db, assess, attempt)

    # ------------------------------------------------------------------
    # Weak Topic Evidence & Phase 6 Planner Recommendations
    # ------------------------------------------------------------------

    def _record_attempt_evidence_and_recommendations(
        self,
        db: Session,
        assess: Assessment,
        attempt: AssessmentAttempt,
        ans_by_qid: Dict[int, AttemptAnswer],
    ) -> None:
        topic_stats: Dict[str, Dict[str, Any]] = {}
        for q in assess.questions:
            ans = ans_by_qid.get(q.id)
            if not ans or ans.scoring_status in ("unanswered", "pending_ai", "ai_failed"):
                continue
            label = q.topic_label or (f"Topic #{q.topic_id}" if q.topic_id else assess.title[:80])
            bucket = topic_stats.setdefault(
                label,
                {
                    "topic_id": q.topic_id,
                    "subject_id": q.subject_id,
                    "unit_id": q.unit_id,
                    "attempted": 0,
                    "correct": 0,
                    "incorrect": 0,
                    "max_m": 0.0,
                    "earned_m": 0.0,
                    "diff": q.difficulty,
                    "missing": [],
                },
            )
            bucket["attempted"] += 1
            bucket["max_m"] += float(q.max_marks)
            bucket["earned_m"] += max(0.0, float(ans.awarded_marks))
            if ans.is_correct:
                bucket["correct"] += 1
            else:
                bucket["incorrect"] += 1
                fb = ans.evaluation_feedback_json or {}
                for mc in fb.get("missing_concepts") or []:
                    if mc not in bucket["missing"]:
                        bucket["missing"].append(mc)

        now = datetime.now(timezone.utc)
        weak_summary: List[Dict[str, Any]] = []
        avail_setting = availability_service.get_or_create_settings(db, attempt.user_id)
        today = availability_service.get_student_today(avail_setting)
        free_slots = availability_service.compute_free_slots_for_date_range(
            db, attempt.user_id, today + timedelta(days=1), today + timedelta(days=7)
        )

        for label, st in topic_stats.items():
            ev = db.execute(
                select(TopicAssessmentEvidence).where(
                    TopicAssessmentEvidence.user_id == attempt.user_id,
                    TopicAssessmentEvidence.topic_label == label,
                )
            ).scalar_one_or_none()
            if not ev:
                ev = TopicAssessmentEvidence(
                    user_id=attempt.user_id,
                    subject_id=st["subject_id"],
                    unit_id=st["unit_id"],
                    topic_id=st["topic_id"],
                    topic_label=label,
                    total_questions_attempted=0,
                    correct_count=0,
                    incorrect_count=0,
                    total_marks_possible=0.0,
                    total_marks_earned=0.0,
                    accuracy_percent=0.0,
                    last_difficulty=st["diff"],
                    weak_concepts_json=[],
                )
                db.add(ev)

            ev.total_questions_attempted = (ev.total_questions_attempted or 0) + st["attempted"]
            ev.correct_count = (ev.correct_count or 0) + st["correct"]
            ev.incorrect_count = (ev.incorrect_count or 0) + st["incorrect"]
            ev.total_marks_possible = round((ev.total_marks_possible or 0.0) + st["max_m"], 2)
            ev.total_marks_earned = round((ev.total_marks_earned or 0.0) + st["earned_m"], 2)
            ev.accuracy_percent = (
                round((ev.correct_count / ev.total_questions_attempted) * 100.0, 1)
                if ev.total_questions_attempted > 0
                else 0.0
            )
            ev.last_difficulty = st["diff"]
            ev.last_assessed_at = now
            merged_weak = list(ev.weak_concepts_json or [])
            for mc in st["missing"]:
                if mc not in merged_weak:
                    merged_weak.append(mc)
            ev.weak_concepts_json = merged_weak[:10]

            # Honest evidence classification (no unsupported mastery claims!)
            if ev.total_questions_attempted < 3:
                ev.evidence_status = "not_enough_evidence"
            elif ev.accuracy_percent < 60.0 or (ev.incorrect_count >= 2 and ev.accuracy_percent < 75.0):
                ev.evidence_status = "needs_additional_practice"
            elif ev.accuracy_percent < 80.0:
                ev.evidence_status = "developing"
            else:
                ev.evidence_status = "strong_evidence"

            if ev.evidence_status == "needs_additional_practice" or st["incorrect"] >= 2:
                weak_summary.append({"topic": label, "accuracy": ev.accuracy_percent, "status": ev.evidence_status})
                # Prevent duplicate pending revision recommendations for the same topic
                dup_rec = db.execute(
                    select(AssessmentRevisionRecommendation).where(
                        AssessmentRevisionRecommendation.user_id == attempt.user_id,
                        AssessmentRevisionRecommendation.topic_label == label,
                        AssessmentRevisionRecommendation.status == "pending",
                    )
                ).scalar_one_or_none()
                if not dup_rec:
                    picked = self._pick_free_slot_from_map(free_slots, 45)
                    sug_date, sug_s, sug_e = picked if picked else (None, None, None)
                    db.add(
                        AssessmentRevisionRecommendation(
                            user_id=attempt.user_id,
                            attempt_id=attempt.id,
                            subject_id=st["subject_id"],
                            topic_id=st["topic_id"],
                            topic_label=label,
                            reason=(
                                f"Assessment accuracy is {ev.accuracy_percent}% ({ev.incorrect_count} incorrect of "
                                f"{ev.total_questions_attempted} attempted). Spaced active-recall revision recommended."
                            ),
                            priority="high" if ev.accuracy_percent < 50.0 else "medium",
                            recommended_duration_minutes=45,
                            suggested_date=sug_date or (today + timedelta(days=1)),
                            suggested_start_time=sug_s or "18:00",
                            suggested_end_time=sug_e or "18:45",
                            status="pending",
                        )
                    )

        attempt.report_summary_json = {
            "topic_breakdown": topic_stats,
            "weak_topics_flagged": weak_summary,
        }

    @staticmethod
    def _pick_free_slot_from_map(
        slots_map: Dict[Any, Any],
        duration_minutes: int,
    ) -> Optional[Tuple[Any, str, str]]:
        """Pick the earliest conflict-free (date, start_hhmm, end_hhmm) fitting duration_minutes."""
        for d_cand, day_info in sorted(slots_map.items()):
            if isinstance(day_info, dict):
                max_mins = day_info.get("max_minutes")
                if max_mins is not None and int(max_mins) < duration_minutes:
                    continue
                ivs = day_info.get("free_intervals") or []
            else:
                ivs = day_info or []
            for item in ivs:
                if not isinstance(item, (list, tuple)) or len(item) < 2:
                    continue
                s_min, e_min = int(item[0]), int(item[1])
                if (e_min - s_min) >= duration_minutes:
                    end_m = s_min + duration_minutes
                    return d_cand, f"{s_min // 60:02d}:{s_min % 60:02d}", f"{end_m // 60:02d}:{end_m % 60:02d}"
        return None

    def list_topic_evidence(self, db: Session, user_id: int) -> List[TopicAssessmentEvidence]:
        return list(
            db.execute(
                select(TopicAssessmentEvidence)
                .where(TopicAssessmentEvidence.user_id == user_id)
                .order_by(TopicAssessmentEvidence.accuracy_percent.asc())
            ).scalars().all()
        )

    def list_revision_recommendations(self, db: Session, user_id: int) -> List[AssessmentRevisionRecommendation]:
        return list(
            db.execute(
                select(AssessmentRevisionRecommendation)
                .where(AssessmentRevisionRecommendation.user_id == user_id)
                .order_by(desc(AssessmentRevisionRecommendation.created_at))
            ).scalars().all()
        )

    def act_on_revision_recommendation(
        self,
        db: Session,
        user_id: int,
        rec_id: int,
        action: str,
        override_date: Optional[Any] = None,
    ) -> AssessmentRevisionRecommendation:
        """
        Student approves or dismisses an assessment-driven revision recommendation.
        On approval, creates a RevisionSchedule + conflict-free StudySession in Phase 6
        without touching any completed or locked study sessions.
        """
        rec = db.execute(
            select(AssessmentRevisionRecommendation).where(
                AssessmentRevisionRecommendation.id == rec_id,
                AssessmentRevisionRecommendation.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not rec:
            raise AppException("Revision recommendation not found.", status_code=404, code="REC_NOT_FOUND")
        if rec.status != "pending":
            raise AppException(f"Recommendation is already {rec.status}.", status_code=400, code="REC_ALREADY_RESOLVED")

        if action == "dismiss":
            rec.status = "dismissed"
            db.commit()
            db.refresh(rec)
            return rec

        target_date = override_date or rec.suggested_date or (datetime.now(timezone.utc).date() + timedelta(days=1))
        avail_setting = availability_service.get_or_create_settings(db, user_id)
        free_map = availability_service.compute_free_slots_for_date_range(
            db, user_id, target_date, target_date + timedelta(days=7)
        )
        picked = self._pick_free_slot_from_map(free_map, rec.recommended_duration_minutes)
        if picked:
            chosen_date, chosen_s, chosen_e = picked
        else:
            chosen_date = target_date
            chosen_s = rec.suggested_start_time or "18:00"
            chosen_e = rec.suggested_end_time or "18:45"

        # Link to active StudyPlan if present, else create a focused revision plan
        plan = db.execute(
            select(StudyPlan)
            .where(StudyPlan.user_id == user_id)
            .order_by(desc(StudyPlan.is_active_plan), desc(StudyPlan.created_at))
        ).scalars().first()
        if not plan:
            plan = StudyPlan(
                user_id=user_id,
                title="Adaptive Assessment Revision Schedule",
                plan_scope="weekly",
                is_active_plan=True,
                status="active",
            )
            db.add(plan)
            db.flush()

        sess = StudySession(
            user_id=user_id,
            study_plan_id=plan.id,
            subject_id=rec.subject_id,
            topic_id=rec.topic_id,
            title=f"Remedial Revision: {rec.topic_label[:120]}",
            learning_objective=rec.reason[:400],
            session_type="concept_revision",
            scheduled_date=chosen_date,
            start_time=chosen_s,
            end_time=chosen_e,
            planned_duration_minutes=rec.recommended_duration_minutes,
            priority_score=85.0,
            priority_label="high",
            priority_explanation="Assessment-verified weak topic remediation",
            status="scheduled",
            is_locked=False,
        )
        db.add(sess)
        db.flush()

        rev_sched_id: Optional[int] = None
        if rec.subject_id is not None and rec.topic_id is not None:
            rev_sched = RevisionSchedule(
                user_id=user_id,
                subject_id=rec.subject_id,
                topic_id=rec.topic_id,
                study_session_id=sess.id,
                interval_days=1,
                due_date=chosen_date,
                status="scheduled",
                recall_prompt=f"Remedial practice on {rec.topic_label} triggered from assessment evidence.",
                source_evidence={
                    "recommendation_id": rec.id,
                    "attempt_id": rec.attempt_id,
                    "topic_label": rec.topic_label,
                },
            )
            db.add(rev_sched)
            db.flush()
            rev_sched_id = rev_sched.id

        rec.status = "approved"
        rec.suggested_date = chosen_date
        rec.suggested_start_time = chosen_s
        rec.suggested_end_time = chosen_e
        rec.revision_schedule_id = rev_sched_id
        rec.study_session_id = sess.id
        db.commit()
        db.refresh(rec)
        return rec

    # ------------------------------------------------------------------
    # Serialization, History & Analytics
    # ------------------------------------------------------------------

    def _serialize_attempt_state(
        self, db: Session, assess: Assessment, attempt: AssessmentAttempt
    ) -> Dict[str, Any]:
        is_completed = attempt.status in ("submitted", "evaluated", "expired")
        ans_map = {a.question_id: a for a in attempt.answers}

        q_items: List[Dict[str, Any]] = []
        for q in sorted(assess.questions, key=lambda x: x.order_index):
            base = self._safe_question_dict(q)
            ans = ans_map.get(q.id)
            item_entry: Dict[str, Any] = {
                **base,
                "saved_answer": ans.answer_payload_json if ans else None,
                "is_marked_for_review": bool(ans.is_marked_for_review) if ans else False,
                "is_skipped": bool(ans.is_skipped) if ans else False,
                "hint_used": bool(ans.hint_used) if ans else False,
                "hint_text": (q.hints_json[0] if ans and ans.hint_used and q.hints_json else None),
            }
            # STRICT ANSWER-KEY PROTECTION: reveal answers/explanations/rubrics ONLY after submission,
            # OR on an individual checked practice question (never in active mock_exam!).
            reveal_this = is_completed or (
                assess.mode != "mock_exam"
                and assess.immediate_feedback
                and ans is not None
                and ans.scoring_status in ("auto_scored", "ai_estimated")
            )
            if reveal_this and ans is not None:
                item_entry.update(
                    {
                        "scoring_status": ans.scoring_status,
                        "is_correct": ans.is_correct,
                        "awarded_marks": ans.awarded_marks,
                        "evaluation_feedback": ans.evaluation_feedback_json,
                        "correct_answer": q.correct_answer_json,
                        "answer_explanation": q.answer_explanation,
                        "rubric": q.rubric_json,
                    }
                )
            q_items.append(item_entry)

        return {
            "attempt": {
                "id": attempt.id,
                "assessment_id": attempt.assessment_id,
                "attempt_number": attempt.attempt_number,
                "status": attempt.status,
                "started_at": attempt.started_at,
                "server_expires_at": attempt.server_expires_at,
                "remaining_seconds": self._remaining_seconds(attempt),
                "submitted_at": attempt.submitted_at,
                "last_saved_at": attempt.last_saved_at,
                "time_spent_seconds": attempt.time_spent_seconds,
                "adaptive_current_difficulty": attempt.adaptive_current_difficulty,
                "total_max_marks": attempt.total_max_marks,
                "obtained_marks": attempt.obtained_marks,
                "objective_marks": attempt.objective_marks,
                "ai_estimated_subjective_marks": attempt.ai_estimated_subjective_marks,
                "correct_count": attempt.correct_count,
                "incorrect_count": attempt.incorrect_count,
                "unanswered_count": attempt.unanswered_count,
                "pending_subjective_count": attempt.pending_subjective_count,
                "evaluation_version": attempt.evaluation_version,
                "report_summary_json": attempt.report_summary_json if is_completed else {},
            },
            "assessment": {
                "id": assess.id,
                "title": assess.title,
                "mode": assess.mode,
                "source_mode": assess.source_mode,
                "language": assess.language,
                "difficulty": assess.difficulty,
                "total_questions": assess.total_questions,
                "total_marks": assess.total_marks,
                "time_limit_minutes": assess.time_limit_minutes,
                "negative_marking_ratio": assess.negative_marking_ratio,
                "immediate_feedback": assess.immediate_feedback,
                "instructions": assess.instructions,
                "sections": [
                    {
                        "id": s.id,
                        "section_label": s.section_label,
                        "title": s.title,
                        "question_count": s.question_count,
                        "required_count": s.required_count,
                        "marks_per_question": s.marks_per_question,
                        "total_section_marks": s.total_section_marks,
                    }
                    for s in sorted(assess.sections, key=lambda x: x.section_order)
                ],
            },
            "questions": q_items,
        }

    def get_analytics_and_history(self, db: Session, user_id: int) -> Dict[str, Any]:
        total_assessments = db.scalar(
            select(func.count(Assessment.id)).where(Assessment.user_id == user_id)
        ) or 0
        in_progress_cnt = db.scalar(
            select(func.count(AssessmentAttempt.id)).where(
                AssessmentAttempt.user_id == user_id,
                AssessmentAttempt.status == "in_progress",
            )
        ) or 0
        incorrect_available = db.scalar(
            select(func.count(QuestionBankItem.id)).where(
                QuestionBankItem.user_id == user_id,
                QuestionBankItem.times_attempted > QuestionBankItem.times_correct,
            )
        ) or 0
        wrong_ans_cnt = db.scalar(
            select(func.count(AttemptAnswer.id)).where(
                AttemptAnswer.user_id == user_id,
                AttemptAnswer.is_correct.is_(False),
            )
        ) or 0
        avail_incorrect_total = max(int(incorrect_available), int(wrong_ans_cnt))

        attempts = list(
            db.execute(
                select(AssessmentAttempt)
                .where(
                    AssessmentAttempt.user_id == user_id,
                    AssessmentAttempt.status.in_(["submitted", "evaluated", "expired"]),
                )
                .options(selectinload(AssessmentAttempt.assessment))
                .order_by(desc(AssessmentAttempt.submitted_at))
            ).scalars().all()
        )
        all_vivas = list(
            db.execute(select(VivaSession).where(VivaSession.user_id == user_id)).scalars().all()
        )
        vivas = [v for v in all_vivas if v.status in ("completed", "expired")]
        evidence = self.list_topic_evidence(db, user_id)
        weak_cnt = sum(1 for e in evidence if e.evidence_status == "needs_additional_practice")

        if not attempts and not vivas:
            return {
                "insufficient_data": True,
                "message": "Not enough data yet. Complete a practice quiz, mock exam, or AI viva to unlock performance analytics.",
                "total_assessments": int(total_assessments),
                "completed_quizzes": 0,
                "completed_mock_exams": 0,
                "in_progress_assessments": int(in_progress_cnt),
                "total_attempts": int(in_progress_cnt),
                "completed_attempts": 0,
                "completed_viva_sessions": 0,
                "total_viva_sessions": len(all_vivas),
                "average_percentage": 0.0,
                "average_accuracy_percent": 0.0,
                "average_objective_percent": None,
                "best_score_percent": 0.0,
                "viva_average_percent": 0.0,
                "available_incorrect_questions": avail_incorrect_total,
                "weak_topics_count": weak_cnt,
                "average_objective_marks": 0.0,
                "average_subjective_marks": 0.0,
                "correct_total": 0,
                "incorrect_total": 0,
                "unanswered_total": 0,
                "total_time_spent_seconds": 0,
                "score_trend": [],
                "subject_performance": [],
                "subject_accuracy": [],
                "topic_evidence": [],
                "difficulty_breakdown": [],
                "history": [],
                "recent_attempts": [],
            }

        pcts = [
            round((a.obtained_marks / a.total_max_marks) * 100.0, 1)
            for a in attempts
            if a.total_max_marks > 0
        ]
        completed_mocks = sum(1 for a in attempts if a.assessment and a.assessment.mode == "mock_exam")
        completed_quizzes = len(attempts) - completed_mocks
        obj_tot_correct = sum(a.correct_count for a in attempts)
        obj_tot_wrong = sum(a.incorrect_count for a in attempts)
        avg_obj_pct = (
            round((obj_tot_correct / (obj_tot_correct + obj_tot_wrong)) * 100.0, 1)
            if (obj_tot_correct + obj_tot_wrong) > 0
            else None
        )
        viva_pcts = [
            round((v.overall_ai_estimated_score / v.max_score) * 100.0, 1)
            for v in vivas
            if v.max_score and v.max_score > 0
        ]

        subj_names = {
            s.id: s.name
            for s in db.execute(select(StudentSubject).where(StudentSubject.user_id == user_id)).scalars().all()
        }
        subj_map: Dict[str, Dict[str, Any]] = {}
        diff_map: Dict[str, Dict[str, Any]] = {}
        for a in attempts:
            pct = round((a.obtained_marks / a.total_max_marks) * 100.0, 1) if a.total_max_marks > 0 else 0.0
            diff_key = (a.assessment.difficulty if a.assessment else "medium") or "medium"
            dbkt = diff_map.setdefault(diff_key, {"difficulty": diff_key, "attempts": 0, "pct_sum": 0.0})
            dbkt["attempts"] += 1
            dbkt["pct_sum"] += pct

            sids = (a.assessment.subject_ids_json if a.assessment else []) or []
            slabel = subj_names.get(sids[0], "General / Multi-Subject") if sids else "General / Multi-Subject"
            sbkt = subj_map.setdefault(slabel, {"subject": slabel, "attempts": 0, "pct_sum": 0.0})
            sbkt["attempts"] += 1
            sbkt["pct_sum"] += pct

        trend = [
            {
                "label": (a.assessment.title[:22] if a.assessment else f"Attempt #{a.id}"),
                "date": a.submitted_at.isoformat() if a.submitted_at else a.created_at.isoformat(),
                "percentage": round((a.obtained_marks / a.total_max_marks) * 100.0, 1) if a.total_max_marks > 0 else 0.0,
                "mode": a.assessment.mode if a.assessment else "practice",
            }
            for a in reversed(attempts[:12])
        ]

        history = [
            {
                "attempt_id": a.id,
                "assessment_id": a.assessment_id,
                "title": a.assessment.title if a.assessment else "Assessment",
                "mode": a.assessment.mode if a.assessment else "practice",
                "difficulty": a.assessment.difficulty if a.assessment else "medium",
                "status": a.status,
                "obtained_marks": a.obtained_marks,
                "total_max_marks": a.total_max_marks,
                "percentage": round((a.obtained_marks / a.total_max_marks) * 100.0, 1) if a.total_max_marks > 0 else 0.0,
                "score_percent": round((a.obtained_marks / a.total_max_marks) * 100.0, 1) if a.total_max_marks > 0 else 0.0,
                "correct_count": a.correct_count,
                "incorrect_count": a.incorrect_count,
                "unanswered_count": a.unanswered_count,
                "time_spent_seconds": a.time_spent_seconds,
                "submitted_at": a.submitted_at,
            }
            for a in attempts[:40]
        ]

        avg_pct_val = round(sum(pcts) / len(pcts), 1) if pcts else 0.0
        best_pct_val = max(pcts) if pcts else 0.0

        return {
            "insufficient_data": False,
            "total_assessments": int(total_assessments),
            "completed_quizzes": completed_quizzes,
            "completed_mock_exams": completed_mocks,
            "in_progress_assessments": int(in_progress_cnt),
            "total_attempts": len(attempts) + int(in_progress_cnt),
            "completed_attempts": len(attempts),
            "completed_viva_sessions": len(vivas),
            "total_viva_sessions": len(all_vivas),
            "average_percentage": avg_pct_val,
            "average_accuracy_percent": avg_pct_val,
            "average_objective_percent": avg_obj_pct,
            "best_score_percent": best_pct_val,
            "viva_average_percent": round(sum(viva_pcts) / len(viva_pcts), 1) if viva_pcts else 0.0,
            "available_incorrect_questions": avail_incorrect_total,
            "weak_topics_count": weak_cnt,
            "average_objective_marks": round(sum(a.objective_marks for a in attempts) / len(attempts), 2) if attempts else 0.0,
            "average_subjective_marks": round(sum(a.ai_estimated_subjective_marks for a in attempts) / len(attempts), 2) if attempts else 0.0,
            "correct_total": obj_tot_correct,
            "incorrect_total": obj_tot_wrong,
            "unanswered_total": sum(a.unanswered_count for a in attempts),
            "total_time_spent_seconds": sum(a.time_spent_seconds for a in attempts),
            "score_trend": trend,
            "subject_performance": [
                {"subject": v["subject"], "attempts": v["attempts"], "average_percentage": round(v["pct_sum"] / v["attempts"], 1)}
                for v in subj_map.values()
            ],
            "difficulty_breakdown": [
                {"difficulty": v["difficulty"], "attempts": v["attempts"], "average_percentage": round(v["pct_sum"] / v["attempts"], 1)}
                for v in diff_map.values()
            ],
            "topic_evidence": [
                {
                    "id": ev.id,
                    "topic_label": ev.topic_label,
                    "attempts": ev.total_questions_attempted,
                    "accuracy_percent": ev.accuracy_percent,
                    "evidence_status": ev.evidence_status,
                    "weak_concepts": ev.weak_concepts_json,
                }
                for ev in evidence
            ],
            "subject_accuracy": [
                {
                    "topic_label": ev.topic_label,
                    "accuracy_percent": ev.accuracy_percent,
                    "attempts": ev.total_questions_attempted,
                    "status": ev.evidence_status,
                }
                for ev in evidence
            ],
            "history": history,
            "recent_attempts": history,
        }

    def get_admin_assessment_telemetry(self, db: Session) -> Dict[str, Any]:
        """Aggregated anonymized PostgreSQL telemetry for Phase 8 assessments & viva monitoring."""
        total_assessments = db.scalar(select(func.count(Assessment.id))) or 0
        total_completed_attempts = db.scalar(
            select(func.count(AssessmentAttempt.id)).where(
                AssessmentAttempt.status.in_(["submitted", "evaluated", "expired"])
            )
        ) or 0
        total_completed_mocks = db.scalar(
            select(func.count(AssessmentAttempt.id))
            .join(Assessment, AssessmentAttempt.assessment_id == Assessment.id)
            .where(
                Assessment.mode == "mock_exam",
                AssessmentAttempt.status.in_(["submitted", "evaluated", "expired"]),
            )
        ) or 0
        total_vivas = db.scalar(select(func.count(VivaSession.id))) or 0
        completed_vivas = db.scalar(
            select(func.count(VivaSession.id)).where(VivaSession.status.in_(["completed", "expired"]))
        ) or 0
        total_bank = db.scalar(select(func.count(QuestionBankItem.id))) or 0
        gen_failures = db.scalar(
            select(func.count(Assessment.id)).where(Assessment.generation_status == "failed")
        ) or 0
        eval_failures = db.scalar(
            select(func.count(AttemptAnswer.id)).where(AttemptAnswer.scoring_status == "ai_failed")
        ) or 0

        wf_rows = list(
            db.execute(
                select(AIWorkflow).where(AIWorkflow.workflow_type.in_(["assessment", "viva"]))
            ).scalars().all()
        )
        durs_ms = [
            max(0.0, (w.completed_at - w.started_at).total_seconds() * 1000.0)
            for w in wf_rows
            if w.started_at and w.completed_at
        ]
        avg_dur = round(sum(durs_ms) / len(durs_ms), 1) if durs_ms else 0.0
        total_tok = sum(int(w.total_tokens or 0) for w in wf_rows)
        quota_errs = sum(
            1 for w in wf_rows if w.error_message and ("429" in w.error_message or "quota" in w.error_message.lower())
        )

        return {
            "total_generated_assessments": total_assessments,
            "total_completed_quiz_attempts": total_completed_attempts,
            "total_completed_mock_exams": total_completed_mocks,
            "total_viva_sessions": total_vivas,
            "completed_viva_sessions": completed_vivas,
            "total_question_bank_items": total_bank,
            "assessment_generation_failures": gen_failures,
            "evaluation_failures": eval_failures,
            "average_generation_duration_ms": avg_dur,
            "total_assessment_tokens_used": total_tok,
            "provider_quota_errors": quota_errs,
            "active_speech_technology": "Browser Web Speech API + Text Fallback (Client-side)",
        }


assessment_service = AssessmentService()
