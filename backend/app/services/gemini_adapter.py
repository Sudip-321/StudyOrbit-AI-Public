"""
Strongly Typed Gemini Provider Adapter & Response Normalizer for StudyOrbit AI (Phase 7.1).

Prevents `'list' object has no attribute 'get'` crashes when Google Gemini REST API
returns array-framed error bodies `[{"error": ...}]`, array-framed candidate streams,
or multi-block content responses `[{"type": "text", "text": "..."}]`.

Also cleanly separates internal application errors from external Gemini errors.
"""

import json
import re
import time
from typing import Any, Dict, Iterator, List, Optional, Tuple, Union

import requests
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.logging import get_logger

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

logger = get_logger("studyorbit.services.gemini_adapter")


# ==============================================================================
# Error Categories & Strongly Typed Schemas
# ==============================================================================

class ProviderErrorDetail(BaseModel):
    category: str
    http_status: int = 502
    message: str
    provider_status: Optional[str] = None
    is_internal: bool = False


class NormalizedProviderResponse(BaseModel):
    text: str = ""
    blocks: List[str] = Field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    model_name: Optional[str] = None
    finish_reason: Optional[str] = None
    raw_shape: str = "unknown"


class ProviderAdapterError(RuntimeError):
    """Typed exception separating external Gemini failures & format errors cleanly."""

    def __init__(self, detail: ProviderErrorDetail) -> None:
        super().__init__(detail.message)
        self.detail = detail


def extract_text_from_content(content: Any) -> str:
    """
    Safely normalizes text from ANY LangChain / Gemini / Pydantic / JSON content representation:
    - str
    - list of strings, dicts (e.g. {'type': 'text', 'text': '...'} or {'text': '...'}), or SDK part objects
    - dict ({'text': ...} | {'content': ...} | {'answer': ...} | {'parts': [...]})
    - SDK/Pydantic objects with .content, .text, or .parts attributes
    - None / empty list / empty dict -> ''
    """
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, (int, float, bool)):
        return str(content)
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            txt = extract_text_from_content(item)
            if txt:
                parts.append(txt)
        return "".join(parts) if len(parts) <= 1 else "\n".join(parts) if all("\n" not in p and len(p) > 40 for p in parts) else "".join(parts)
    if isinstance(content, dict):
        if "error" in content and isinstance(content["error"], dict):
            return ""
        if "text" in content and content["text"] is not None:
            return extract_text_from_content(content["text"])
        if "content" in content and content["content"] is not None:
            return extract_text_from_content(content["content"])
        if "parts" in content and isinstance(content["parts"], list):
            return extract_text_from_content(content["parts"])
        if "candidates" in content and isinstance(content["candidates"], list):
            return extract_text_from_content(content["candidates"][0]) if content["candidates"] else ""
        if "answer" in content and content["answer"] is not None:
            return extract_text_from_content(content["answer"])
        return ""
    if isinstance(content, BaseModel):
        return extract_text_from_content(content.model_dump())
    if hasattr(content, "content"):
        return extract_text_from_content(getattr(content, "content"))
    if hasattr(content, "text"):
        return extract_text_from_content(getattr(content, "text"))
    if hasattr(content, "parts"):
        return extract_text_from_content(getattr(content, "parts"))
    return str(content)


def extract_google_http_error(status_code: int, raw_body: Any) -> ProviderErrorDetail:
    """
    Parses Gemini REST HTTP errors safely regardless of whether the response body
    is a dict, a list wrapper `[{"error": {...}}]`, raw JSON text, or plain text.
    """
    parsed: Any = raw_body
    if isinstance(raw_body, (bytes, bytearray)):
        raw_body = raw_body.decode("utf-8", errors="replace")
    if isinstance(raw_body, str):
        stripped = raw_body.strip()
        if stripped:
            try:
                parsed = json.loads(stripped)
            except Exception:
                parsed = stripped

    err_obj: Dict[str, Any] = {}
    if isinstance(parsed, list):
        # Google streaming endpoints frame errors in a 1-element list: [{"error": {...}}]
        first = parsed[0] if parsed else {}
        if isinstance(first, dict):
            err_obj = first.get("error") if isinstance(first.get("error"), dict) else first
    elif isinstance(parsed, dict):
        err_obj = parsed.get("error") if isinstance(parsed.get("error"), dict) else parsed

    provider_msg = ""
    provider_status = None
    if isinstance(err_obj, dict):
        provider_msg = str(err_obj.get("message") or "").strip()
        provider_status = str(err_obj.get("status") or "").strip() or None
    elif isinstance(parsed, str):
        provider_msg = parsed[:220]

    low = provider_msg.lower()
    if status_code in (401, 403) or "api key" in low or "permission" in low:
        return ProviderErrorDetail(
            category="gemini_auth_error",
            http_status=502,
            message="Gemini API authentication failed. Please verify the configured Gemini API key.",
            provider_status=provider_status,
        )
    if status_code == 404 or ("not found" in low and "model" in low):
        return ProviderErrorDetail(
            category="gemini_model_unavailable",
            http_status=503,
            message=f"Configured Gemini model is unavailable or deprecated ({provider_msg[:120] or '404 Not Found'}).",
            provider_status=provider_status,
        )
    if status_code == 429 or "quota" in low or "resource_exhausted" in (provider_status or "").lower():
        return ProviderErrorDetail(
            category="gemini_quota_exceeded",
            http_status=429,
            message="Google Gemini API quota or rate limit exceeded. Please wait briefly and retry.",
            provider_status=provider_status,
        )
    if status_code == 503 or "unavailable" in (provider_status or "").lower() or "overloaded" in low:
        return ProviderErrorDetail(
            category="gemini_service_unavailable",
            http_status=503,
            message="Google Gemini service is temporarily overloaded (503). Please retry in a moment.",
            provider_status=provider_status,
        )
    if status_code in (408, 504):
        return ProviderErrorDetail(
            category="network_timeout",
            http_status=504,
            message="Google Gemini request timed out. Please retry.",
            provider_status=provider_status,
        )
    if status_code == 400:
        return ProviderErrorDetail(
            category="invalid_response_format",
            http_status=400,
            message=f"Gemini rejected the request format: {provider_msg[:180] or '400 Bad Request'}",
            provider_status=provider_status,
        )
    return ProviderErrorDetail(
        category="upstream_provider_error",
        http_status=502,
        message=f"Gemini API returned HTTP {status_code}: {provider_msg[:180] or 'Upstream error'}",
        provider_status=provider_status,
    )


def normalize_provider_response(
    raw: Any,
    model_name: Optional[str] = None,
    prompt_text: str = "",
) -> NormalizedProviderResponse:
    """
    Normalizes any provider output (dict, list, LangChain AIMessage/Chunk, Gemini SDK object,
    Pydantic model, or string) into a strict NormalizedProviderResponse.
    """
    shape = type(raw).__name__

    # Unwrap list responses cleanly (error list OR chunk list OR content block list)
    if isinstance(raw, list):
        if not raw:
            return NormalizedProviderResponse(text="", model_name=model_name, raw_shape="list[empty]")
        first = raw[0]
        if isinstance(first, dict) and isinstance(first.get("error"), dict):
            raise ProviderAdapterError(extract_google_http_error(int(first["error"].get("code") or 502), raw))
        # Aggregate text across candidate list or block list
        if all(isinstance(x, dict) and "candidates" in x for x in raw):
            texts = [extract_text_from_content(x) for x in raw]
            merged = "".join(t for t in texts if t)
            last_usage = {}
            for x in reversed(raw):
                if isinstance(x.get("usageMetadata"), dict):
                    last_usage = x["usageMetadata"]
                    break
            p_tok = int(last_usage.get("promptTokenCount") or max(1, len(prompt_text) // 4))
            c_tok = int(last_usage.get("candidatesTokenCount") or max(1, len(merged) // 4))
            return NormalizedProviderResponse(
                text=merged.strip(),
                blocks=[t for t in texts if t],
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                total_tokens=int(last_usage.get("totalTokenCount") or (p_tok + c_tok)),
                model_name=model_name,
                raw_shape="list[candidates]",
            )
        txt = extract_text_from_content(raw)
        p_tok = max(1, len(prompt_text) // 4) if prompt_text else 0
        c_tok = max(1, len(txt) // 4) if txt else 0
        return NormalizedProviderResponse(
            text=txt.strip(),
            blocks=[txt] if txt else [],
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=p_tok + c_tok,
            model_name=model_name,
            raw_shape="list[blocks]",
        )

    if isinstance(raw, dict):
        if isinstance(raw.get("error"), dict):
            raise ProviderAdapterError(extract_google_http_error(int(raw["error"].get("code") or 502), raw))
        txt = extract_text_from_content(raw)
        um = raw.get("usageMetadata") or raw.get("usage_metadata") or {}
        if not isinstance(um, dict):
            um = {}
        p_tok = int(um.get("promptTokenCount") or um.get("input_tokens") or (max(1, len(prompt_text) // 4) if prompt_text else 0))
        c_tok = int(um.get("candidatesTokenCount") or um.get("output_tokens") or (max(1, len(txt) // 4) if txt else 0))
        t_tok = int(um.get("totalTokenCount") or um.get("total_tokens") or (p_tok + c_tok))
        finish = None
        if isinstance(raw.get("candidates"), list) and raw["candidates"] and isinstance(raw["candidates"][0], dict):
            finish = raw["candidates"][0].get("finishReason")
        return NormalizedProviderResponse(
            text=txt.strip(),
            blocks=[txt] if txt else [],
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=t_tok,
            model_name=model_name,
            finish_reason=finish,
            raw_shape="dict",
        )

    # LangChain AIMessage / AIMessageChunk / Pydantic / SDK object
    raw_content = getattr(raw, "content", raw)
    txt = extract_text_from_content(raw_content).strip()

    usage = getattr(raw, "usage_metadata", None)
    if not isinstance(usage, dict):
        rm = getattr(raw, "response_metadata", None)
        if isinstance(rm, dict):
            cand_u = rm.get("token_usage") or rm.get("usage_metadata")
            usage = cand_u if isinstance(cand_u, dict) else {}
        else:
            usage = {}

    p_tok = int(usage.get("input_tokens") or usage.get("prompt_token_count") or (max(1, len(prompt_text) // 4) if prompt_text else 0))
    c_tok = int(usage.get("output_tokens") or usage.get("candidates_token_count") or (max(1, len(txt) // 4) if txt else 0))
    t_tok = int(usage.get("total_tokens") or (p_tok + c_tok))

    return NormalizedProviderResponse(
        text=txt,
        blocks=[txt] if txt else [],
        prompt_tokens=p_tok,
        completion_tokens=c_tok,
        total_tokens=t_tok,
        model_name=model_name,
        raw_shape=shape,
    )


def strip_markdown_fences(raw_text: str) -> str:
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        lines = txt.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        txt = "\n".join(lines).strip()
    return txt


def parse_structured_json(raw: Any, expected_type: Optional[type] = None) -> Any:
    """
    Extracts and parses structured JSON from provider text, list, dict, or SDK message.
    Safely unwraps mismatched single-element list<->dict envelopes where appropriate,
    and raises explicit ProviderAdapterError('invalid_response_format') on malformed output.
    """
    if isinstance(raw, (dict, list)) and expected_type is not None and isinstance(raw, expected_type):
        return raw

    text_val = raw if isinstance(raw, str) else normalize_provider_response(raw).text
    cleaned = strip_markdown_fences(text_val)
    if not cleaned:
        raise ProviderAdapterError(
            ProviderErrorDetail(
                category="invalid_response_format",
                http_status=502,
                message="AI provider returned an empty structured response.",
            )
        )

    parsed: Any = None
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # Attempt clean extraction of first {...} or [...] block
        m = re.search(r"(\{.*\}|\[.*\])", cleaned, flags=re.DOTALL)
        if not m:
            raise ProviderAdapterError(
                ProviderErrorDetail(
                    category="invalid_response_format",
                    http_status=502,
                    message="AI provider returned malformed non-JSON structured output.",
                )
            )
        try:
            parsed = json.loads(m.group(1))
        except json.JSONDecodeError as exc:
            raise ProviderAdapterError(
                ProviderErrorDetail(
                    category="invalid_response_format",
                    http_status=502,
                    message=f"Malformed JSON structure from AI provider: {exc.msg}",
                )
            )

    if expected_type is dict and isinstance(parsed, list):
        if len(parsed) == 1 and isinstance(parsed[0], dict):
            return parsed[0]
        if len(parsed) > 0 and isinstance(parsed[0], dict):
            return parsed[0]
        raise ProviderAdapterError(
            ProviderErrorDetail(
                category="invalid_response_format",
                http_status=502,
                message="Expected JSON object from AI provider, received empty or invalid list.",
            )
        )
    if expected_type is list and isinstance(parsed, dict):
        for key in ("items", "questions", "flashcards", "cards", "data", "results"):
            if isinstance(parsed.get(key), list):
                return parsed[key]
        return [parsed]

    return parsed


# ==============================================================================
# Direct Google Gemini REST Client (Sync + Real SSE Streaming)
# ==============================================================================

def _convert_messages_to_gemini_payload(
    messages: Union[List[Any], str],
    temperature: float = 0.3,
) -> Dict[str, Any]:
    if isinstance(messages, str):
        messages = [HumanMessage(content=messages)]

    system_parts: List[Dict[str, str]] = []
    contents: List[Dict[str, Any]] = []

    for msg in messages:
        if isinstance(msg, SystemMessage):
            txt = extract_text_from_content(msg.content)
            if txt:
                system_parts.append({"text": txt})
        elif isinstance(msg, AIMessage):
            txt = extract_text_from_content(msg.content)
            if txt:
                contents.append({"role": "model", "parts": [{"text": txt}]})
        elif isinstance(msg, HumanMessage):
            txt = extract_text_from_content(msg.content)
            contents.append({"role": "user", "parts": [{"text": txt}]})
        elif isinstance(msg, BaseMessage):
            role = "model" if msg.type in ("ai", "assistant") else "user"
            txt = extract_text_from_content(msg.content)
            if msg.type == "system":
                if txt:
                    system_parts.append({"text": txt})
            else:
                contents.append({"role": role, "parts": [{"text": txt}]})
        elif isinstance(msg, dict):
            role_raw = str(msg.get("role", "user")).lower()
            txt = extract_text_from_content(msg.get("content", ""))
            if role_raw == "system":
                if txt:
                    system_parts.append({"text": txt})
            else:
                contents.append(
                    {"role": "model" if role_raw in ("assistant", "model") else "user", "parts": [{"text": txt}]}
                )
        else:
            contents.append({"role": "user", "parts": [{"text": str(msg)}]})

    if not contents:
        contents.append({"role": "user", "parts": [{"text": "Hello"}]})

    payload: Dict[str, Any] = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
        },
    }
    if system_parts:
        payload["system_instruction"] = {"parts": system_parts}
    return payload


class GeminiRESTChatModel:
    """
    Lightweight, resilient REST client for Google Gemini v1beta API supporting both
    `.invoke(messages)` -> `AIMessage` and `.stream(messages)` -> Iterator[`AIMessageChunk`].
    Avoids deprecated `google.generativeai` & `google.api_core.exceptions` list `.get()` bugs,
    and sends API keys via header instead of URL query parameters.
    """

    def __init__(
        self,
        model: str,
        api_key: str,
        temperature: float = 0.3,
        max_retries: int = 1,
        timeout: float = 35.0,
    ) -> None:
        self.model = model.replace("models/", "")
        self.api_key = api_key
        self.temperature = temperature
        self.max_retries = max(0, max_retries)
        self.timeout = float(timeout)

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

    def invoke(self, messages: Union[List[Any], str], **kwargs: Any) -> AIMessage:
        body = _convert_messages_to_gemini_payload(messages, self.temperature)
        candidate_models = [self.model]
        if self.model == "gemini-3.1-flash-lite-preview":
            candidate_models.append("gemini-flash-lite-latest")

        last_err: Optional[ProviderAdapterError] = None
        for target_model in candidate_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent"
            for attempt in range(self.max_retries + 1):
                try:
                    resp = requests.post(
                        url,
                        headers=self._headers(),
                        json=body,
                        timeout=(8.0, self.timeout),
                    )
                    if resp.status_code >= 400:
                        err_detail = extract_google_http_error(resp.status_code, resp.text)
                        last_err = ProviderAdapterError(err_detail)
                        if resp.status_code == 503 and attempt < self.max_retries:
                            time.sleep(0.6)
                            continue
                        if resp.status_code == 503 and target_model != candidate_models[-1]:
                            logger.warning(f"Model '{target_model}' returned 503; trying fallback Gemini model.")
                            break
                        raise last_err

                    data = resp.json()
                    norm = normalize_provider_response(data, model_name=target_model)
                    return AIMessage(
                        content=norm.text,
                        usage_metadata={
                            "input_tokens": norm.prompt_tokens,
                            "output_tokens": norm.completion_tokens,
                            "total_tokens": norm.total_tokens,
                        },
                        response_metadata={"model": target_model, "finish_reason": norm.finish_reason},
                    )
                except ProviderAdapterError:
                    raise
                except requests.Timeout:
                    last_err = ProviderAdapterError(
                        ProviderErrorDetail(
                            category="network_timeout",
                            http_status=504,
                            message="The AI Tutor request timed out while waiting for Google Gemini. Please retry.",
                        )
                    )
                    if attempt < self.max_retries:
                        continue
                    raise last_err
                except requests.RequestException as exc:
                    raise ProviderAdapterError(
                        ProviderErrorDetail(
                            category="upstream_provider_error",
                            http_status=502,
                            message=f"Network error contacting Google Gemini: {type(exc).__name__}",
                        )
                    )

        if last_err:
            raise last_err
        raise ProviderAdapterError(
            ProviderErrorDetail(category="upstream_provider_error", http_status=502, message="Gemini invocation failed.")
        )

    def stream(self, messages: Union[List[Any], str], **kwargs: Any) -> Iterator[AIMessageChunk]:
        body = _convert_messages_to_gemini_payload(messages, self.temperature)
        candidate_models = [self.model]
        if self.model == "gemini-3.1-flash-lite-preview":
            candidate_models.append("gemini-flash-lite-latest")

        last_err: Optional[ProviderAdapterError] = None
        for target_model in candidate_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:streamGenerateContent?alt=sse"
            for attempt in range(self.max_retries + 1):
                try:
                    with requests.post(
                        url,
                        headers=self._headers(),
                        json=body,
                        stream=True,
                        timeout=(8.0, self.timeout),
                    ) as resp:
                        if resp.status_code >= 400:
                            raw_err = resp.text
                            err_detail = extract_google_http_error(resp.status_code, raw_err)
                            last_err = ProviderAdapterError(err_detail)
                            if resp.status_code == 503 and attempt < self.max_retries:
                                time.sleep(0.6)
                                continue
                            if resp.status_code == 503 and target_model != candidate_models[-1]:
                                logger.warning(f"Stream model '{target_model}' returned 503; trying fallback Gemini model.")
                                break
                            raise last_err

                        for raw_line in resp.iter_lines(decode_unicode=True):
                            if not raw_line:
                                continue
                            line = raw_line.strip()
                            if not line.startswith("data:"):
                                continue
                            json_str = line[5:].strip()
                            if not json_str or json_str == "[DONE]":
                                continue
                            try:
                                chunk_obj = json.loads(json_str)
                            except json.JSONDecodeError:
                                continue
                            norm = normalize_provider_response(chunk_obj, model_name=target_model)
                            if norm.text or norm.total_tokens:
                                yield AIMessageChunk(
                                    content=extract_text_from_content(chunk_obj),
                                    usage_metadata={
                                        "input_tokens": norm.prompt_tokens,
                                        "output_tokens": norm.completion_tokens,
                                        "total_tokens": norm.total_tokens,
                                    } if norm.total_tokens else None,
                                    response_metadata={"model": target_model},
                                )
                        return
                except ProviderAdapterError:
                    raise
                except requests.Timeout:
                    last_err = ProviderAdapterError(
                        ProviderErrorDetail(
                            category="network_timeout",
                            http_status=504,
                            message="The AI Tutor stream timed out while waiting for Google Gemini. Please retry.",
                        )
                    )
                    if attempt < self.max_retries:
                        continue
                    raise last_err
                except requests.RequestException as exc:
                    raise ProviderAdapterError(
                        ProviderErrorDetail(
                            category="upstream_provider_error",
                            http_status=502,
                            message=f"Network error streaming from Google Gemini: {type(exc).__name__}",
                        )
                    )

        if last_err:
            raise last_err
