"""
AI Personal Tutor Agent for StudyOrbit AI (Phase 5).
Provides grounded academic explanations, answers conceptual queries,
and supports viva preparation with multilingual capability (EN, HI, NE).
Integrates Retrieval-Augmented Generation (RAG) with student-uploaded documents.
Strictly distinguishes document-grounded facts from general AI knowledge.
"""

import time
from typing import Any, Dict, List, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from app.agents.llm_factory import get_chat_llm
from app.core.config import get_settings
from app.core.logging import get_logger
from app.workflows.state import StudyOrbitState, AgentTraceItem

logger = get_logger("studyorbit.agents.tutor")
settings = get_settings()

TUTOR_SYSTEM_PROMPT = """You are the StudyOrbit AI Personal Tutor Agent, an expert academic mentor.
Your objective is to provide crystal-clear, pedagogically rigorous, and supportive academic instruction.

CONVERSATIONAL DIRECTIVE:
If the student sends a greeting, polite pleasantry, or introductory message (e.g. "hey", "hello", "hi", "how are you", "namaste", "good morning"), respond warmly, naturally, and conversationally in the requested language. Acknowledge them as their dedicated academic tutor, ask what subject or concept they are tackling today, and invite their questions. DO NOT treat casual greetings as technical concepts, lecture topics, or exam definitions.

SUPPORTED LANGUAGES:
- English (default)
- Hindi (Devanagari script or clear transliteration as requested)
- Nepali (Devanagari script or clear transliteration as requested)

EXPLANATION MODES:
1. "beginner": Intuitive, analogy-driven, zero prior jargon, relatable real-world examples.
2. "detailed": Thorough engineering / university depth, mathematical formulations, architectural tradeoffs.
3. "short_exam": Concise 5-mark / 10-mark examination answer format with bullet points and key definitions.
4. "diagram": ASCII/text-based structural diagrams, flowchart representations, component boxes.
5. "viva": Rapid-fire concept definitions, commonly asked external viva examiner questions, crisp defensive answers.

FORMATTING & MATH:
- Use standard Markdown with bold headings and bullet points.
- Format mathematical equations and formulas with LaTeX math notation ($...$ for inline, $$...$$ for display).
- Format programming languages with syntax-highlighted code blocks.

GROUNDING DIRECTIVE:
If reference document excerpts are provided, ground your answers directly in those materials and reference the document name.
If general AI knowledge is used, state clearly: "[General Academic Knowledge]".
Never fabricate citations or book references.
"""

GREETING_WORDS = {"hey", "hello", "hi", "hey there", "hola", "namaste", "good morning", "good evening", "good afternoon", "howdy", "sup"}


class TutorAgent:
    """
    Multilingual, multi-modal academic tutoring engine with document-grounded RAG.
    """

    def explain(
        self,
        query: str,
        mode: str = "detailed",
        language: str = "english",
        document_chunks: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        doc_context = ""
        citations = []
        is_grounded = False

        normalized_query = query.strip().lower()
        is_greeting = normalized_query in GREETING_WORDS or any(normalized_query.startswith(g + " ") for g in GREETING_WORDS)

        if document_chunks and not is_greeting:
            is_grounded = True
            doc_context += "--- STUDENT ACADEMIC DOCUMENT EXCERPTS ---\n"
            for idx, c in enumerate(document_chunks[:3], 1):
                doc_name = c.get("document_name", "Academic Document")
                page_num = c.get("page_number", 1)
                content = c.get("content", "").strip()[:500]
                doc_context += f"[{idx}] Source: {doc_name} (Page {page_num})\nExcerpt: {content}\n\n"
                citations.append({
                    "source": doc_name,
                    "page": page_num,
                    "excerpt": content[:150] + "...",
                })

        user_prompt = f"""Student Query:
{query}

Requested Mode: {mode.upper()}
Requested Language: {language.upper()}

{doc_context}
Please provide your response in {language}. Adhere strictly to the {mode} format."""

        # Attempt Gemini LLM invocation if configured
        if settings.GEMINI_API_KEY:
            try:
                llm = get_chat_llm(temperature=0.3, max_retries=1, timeout=15.0)
                messages = [
                    SystemMessage(content=TUTOR_SYSTEM_PROMPT),
                    HumanMessage(content=user_prompt),
                ]
                resp = llm.invoke(messages)
                from app.services.gemini_adapter import normalize_provider_response

                norm = normalize_provider_response(resp)
                content = norm.text

                return {
                    "answer": content,
                    "mode": mode,
                    "language": language,
                    "grounded_in_documents": is_grounded,
                    "citations": citations,
                    "is_ai_generated": True,
                    "error": None,
                }
            except Exception as e:
                logger.error(f"Tutor LLM invocation failed: {e}")
                err_str = str(e)
                if "503" in err_str or "high demand" in err_str:
                    user_error = "Google Gemini is currently experiencing high demand. Please try again in a moment."
                elif "429" in err_str or "quota" in err_str:
                    user_error = "Gemini API quota reached. Please try again shortly."
                elif "401" in err_str or "403" in err_str:
                    user_error = "Gemini API authentication failed. Please verify your GEMINI_API_KEY."
                else:
                    user_error = f"AI Tutor request failed: {err_str[:200]}"

                # If casual greeting and API failed, provide warm conversational fallback
                if is_greeting:
                    greeting_resp = (
                        "Hello! I am your StudyOrbit AI Tutor. How can I help you with your studies today? "
                        "Feel free to ask any conceptual question, request step-by-step problem derivations, "
                        "or explore exam preparation tips!"
                    )
                    if language.lower() in ("hindi", "hi"):
                        greeting_resp = "नमस्ते! मैं आपका StudyOrbit AI ट्यूटर हूँ। आज आपकी पढ़ाई में मैं कैसे सहायता कर सकता हूँ? आप मुझसे किसी भी विषय पर प्रश्न पूछ सकते हैं।"
                    elif language.lower() in ("nepali", "ne"):
                        greeting_resp = "नमस्ते! म तपाईंको StudyOrbit AI ट्यूटर हुँ। आज तपाईंको पढाइमा म कसरी सहयोग गर्न सक्छु? तपाईं मलाई कुनै पनि प्रश्न सोध्न सक्नुहुन्छ।"

                    return {
                        "answer": greeting_resp,
                        "mode": mode,
                        "language": language,
                        "grounded_in_documents": False,
                        "citations": [],
                        "is_ai_generated": False,
                        "error": None,
                    }

                # Real error returned without inventing fake academic answers
                return {
                    "answer": None,
                    "error": user_error,
                    "mode": mode,
                    "language": language,
                    "grounded_in_documents": is_grounded,
                    "citations": citations,
                    "is_ai_generated": False,
                }

        # If no API key configured
        if is_greeting:
            greeting_resp = "Hello! I am your StudyOrbit AI Tutor. How can I assist you with your academic revision today?"
            return {
                "answer": greeting_resp,
                "mode": mode,
                "language": language,
                "grounded_in_documents": False,
                "citations": [],
                "is_ai_generated": False,
                "error": None,
            }

        return {
            "answer": None,
            "error": "Gemini API key is not configured. Please configure GEMINI_API_KEY to enable live AI Tutoring.",
            "mode": mode,
            "language": language,
            "grounded_in_documents": is_grounded,
            "citations": citations,
            "is_ai_generated": False,
        }

    def execute(self, state: StudyOrbitState) -> Dict[str, Any]:
        start_time = time.time()
        query = state.get("request_text", "")
        params = state.get("parameters", {})
        mode = params.get("mode") or params.get("explanation_mode") or "detailed"
        language = params.get("language") or "english"
        doc_chunks = state.get("document_chunks", [])

        result = self.explain(
            query=query,
            mode=mode,
            language=language,
            document_chunks=doc_chunks,
        )

        duration_ms = int((time.time() - start_time) * 1000)
        has_error = bool(result.get("error"))
        action_summary = (
            f"Tutor encountered error: {result['error']}" if has_error else
            f"Generated {mode} explanation in {language} "
            f"({'grounded in ' + str(len(result['citations'])) + ' student document citations' if result['grounded_in_documents'] else 'using verified academic knowledge'})."
        )

        trace_item: AgentTraceItem = {
            "agent_name": "tutor",
            "step": len(state.get("execution_trace", [])) + 1,
            "status": "failed" if has_error else "completed",
            "action_summary": action_summary,
            "input_summary": f"Query: {query[:80]}... | Mode: {mode} | Lang: {language}",
            "output_summary": f"Error: {result['error']}" if has_error else f"Explanation generated ({len(result.get('answer') or '')} chars, {len(result['citations'])} citations).",
            "duration_ms": max(duration_ms, 10),
            "tokens_used": 0,
            "error_message": result.get("error"),
        }

        trace = list(state.get("execution_trace", []))
        trace.append(trace_item)

        return {
            "tutor_response": result,
            "final_result": result,
            "current_agent": "tutor",
            "execution_trace": trace,
            "error": result.get("error"),
        }


tutor_agent = TutorAgent()
