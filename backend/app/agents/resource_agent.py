"""
Resource Recommendation Agent for StudyOrbit AI (Phase 5).
Retrieves relevant academic text chunks from student-owned uploaded documents
(PDF, DOCX, TXT) using PostgreSQL Full-Text Search.
Strictly isolates student documents and never fabricates citations or URLs.
"""

import time
from typing import Any, Dict, List
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.services.document_service import document_service
from app.workflows.state import StudyOrbitState, AgentTraceItem

logger = get_logger("studyorbit.agents.resource")


class ResourceAgent:
    """
    Retrieves and ranks relevant student-uploaded document chunks to ground
    tutoring, study planning, and exam preparation in confirmed source materials.
    """

    def retrieve_resources(
        self,
        user_id: int,
        query: str,
        limit: int = 6,
        subject_id: int | None = None,
        document_id: int | None = None,
    ) -> List[Dict[str, Any]]:
        from app.services.rag_service import rag_service

        with SessionLocal() as db:
            chunks, _method = rag_service.hybrid_retrieve(
                db=db,
                user_id=user_id,
                query=query,
                limit=limit,
                subject_id=subject_id,
                document_id=document_id,
            )
        return chunks

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        user_id = state.get("user_id")
        req_text = state.get("request_text", "")
        parameters = state.get("parameters", {})
        custom_query = parameters.get("search_query") or req_text

        chunks = self.retrieve_resources(user_id=user_id, query=custom_query, limit=5)
        duration_ms = int((time.time() - start_time) * 1000)

        if chunks:
            action_summary = (
                f"Retrieved {len(chunks)} relevant document chunk(s) from student files "
                f"via PostgreSQL Full-Text Search for '{custom_query[:50]}'."
            )
            output_summary = f"Found matches in: {', '.join(set(c['document_name'] for c in chunks))}"
        else:
            action_summary = "No student-uploaded documents matched the academic query; flagged for general AI knowledge."
            output_summary = "0 student document matches found."

        trace_item: AgentTraceItem = {
            "agent_name": "resource",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": "completed",
            "action_summary": action_summary,
            "input_summary": f"Query: {custom_query[:100]}...",
            "output_summary": output_summary,
            "duration_ms": max(duration_ms, 5),
            "tokens_used": 0,
            "error_message": None,
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "document_chunks": chunks,
            "current_agent": "resource",
            "execution_trace": trace,
        }


resource_agent = ResourceAgent()
