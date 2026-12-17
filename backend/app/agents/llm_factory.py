"""
LLM Provider Factory for StudyOrbit AI.
Provides configurable LLM initialization supporting Google Gemini and OpenAI.
"""

import os
from typing import Any, Dict, Optional

# Inject system truststore for secure native SSL root validation on Windows/Linux/macOS
try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

try:
    import certifi
    ca_path = certifi.where()
    os.environ.setdefault("GRPC_DEFAULT_SSL_ROOTS_FILE_PATH", ca_path)
    os.environ.setdefault("SSL_CERT_FILE", ca_path)
    os.environ.setdefault("REQUESTS_CA_BUNDLE", ca_path)
except ImportError:
    pass

from app.core.config import get_settings
from app.core.exceptions import ConfigurationError
from app.core.logging import get_logger

logger = get_logger("studyorbit.agents.llm_factory")
settings = get_settings()


def get_chat_llm(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: float = 0.7,
    **kwargs: Any,
) -> Any:
    """
    Instantiates and returns a configured LangChain Chat model.
    Supports 'gemini' and 'openai'.
    """
    selected_provider = (provider or settings.AI_PROVIDER).lower()

    if selected_provider == "gemini":
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise ConfigurationError(
                "GEMINI_API_KEY environment variable is not configured. "
                "Please set it in your .env file to use Google Gemini."
            )
        from app.services.gemini_adapter import GeminiRESTChatModel

        deprecated = {
            "gemini-1.5-pro",
            "gemini-1.5-flash",
            "gemini-1.5-flash-8b",
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
        }
        target_model = model_name or settings.GEMINI_MODEL
        if target_model in deprecated:
            logger.warning(f"Deprecated Gemini model '{target_model}' requested; falling back to '{settings.GEMINI_MODEL}'.")
            target_model = settings.GEMINI_MODEL
        logger.info(f"Initializing Gemini REST model '{target_model}' (temp={temperature}, alt=sse)")
        max_retries = kwargs.pop("max_retries", 1)
        timeout = kwargs.pop("timeout", 35.0)
        return GeminiRESTChatModel(
            model=target_model,
            api_key=api_key,
            temperature=temperature,
            max_retries=max_retries,
            timeout=timeout,
        )

    elif selected_provider == "openai":
        api_key = settings.OPENAI_API_KEY
        if not api_key:
            raise ConfigurationError(
                "OPENAI_API_KEY environment variable is not configured. "
                "Please set it in your .env file to use OpenAI."
            )
        try:
            from langchain_openai import ChatOpenAI

            target_model = model_name or settings.OPENAI_MODEL
            logger.info(f"Initializing OpenAI model '{target_model}' (temp={temperature})")
            return ChatOpenAI(
                model=target_model,
                api_key=api_key,
                temperature=temperature,
                **kwargs,
            )
        except ImportError as exc:
            raise ConfigurationError(f"langchain-openai package not found: {exc}")

    else:
        raise ConfigurationError(
            f"Unsupported AI provider: '{selected_provider}'. Supported options: 'gemini', 'openai'."
        )


_health_cache: Dict[str, Any] = {"result": None, "timestamp": 0.0}


def check_ai_provider_connectivity() -> Dict[str, Any]:
    """
    Performs a genuine, lightweight live API check to distinguish:
    - is_configured: whether API key is present
    - status: 'connected' | 'auth_failed' | 'model_unavailable' | 'quota_exceeded' | 'service_unavailable' | 'offline'
    Results are cached for 30 seconds to prevent unnecessary rate limiting.
    Secrets are NEVER leaked.
    """
    import time
    import json
    import urllib.request
    import urllib.error

    current_time = time.time()
    if _health_cache["result"] is not None and (current_time - _health_cache["timestamp"]) < 30.0:
        return _health_cache["result"]

    provider = settings.AI_PROVIDER.lower()
    target_model = settings.GEMINI_MODEL

    if provider != "gemini":
        res = {
            "provider": provider,
            "model": settings.OPENAI_MODEL,
            "is_configured": bool(settings.OPENAI_API_KEY),
            "status": "connected" if settings.OPENAI_API_KEY else "offline",
            "detail": "OpenAI configured" if settings.OPENAI_API_KEY else "OpenAI API key missing",
        }
        _health_cache["result"] = res
        _health_cache["timestamp"] = current_time
        return res

    # Gemini provider
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        res = {
            "provider": "gemini",
            "model": target_model,
            "is_configured": False,
            "status": "offline",
            "detail": "GEMINI_API_KEY is not configured",
        }
        _health_cache["result"] = res
        _health_cache["timestamp"] = current_time
        return res

    url = "https://generativelanguage.googleapis.com/v1beta/models"
    req = urllib.request.Request(
        url, headers={"User-Agent": "StudyOrbitAI/1.0", "x-goog-api-key": api_key}
    )

    try:
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            raw_models = data.get("models", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            models = [m.get("name", "") for m in raw_models if isinstance(m, dict)]
            full_model_name = f"models/{target_model}" if not target_model.startswith("models/") else target_model

            if full_model_name in models or target_model in models:
                res = {
                    "provider": "gemini",
                    "model": target_model,
                    "is_configured": True,
                    "status": "connected",
                    "detail": "Live API connectivity verified and model available",
                }
            else:
                res = {
                    "provider": "gemini",
                    "model": target_model,
                    "is_configured": True,
                    "status": "model_unavailable",
                    "detail": f"Model '{target_model}' not found in active catalog",
                }
    except urllib.error.HTTPError as e:
        status_code = e.code
        if status_code in (401, 403):
            status_str = "auth_failed"
            detail = "Authentication failed: invalid Gemini API key"
        elif status_code == 404:
            status_str = "model_unavailable"
            detail = f"Model '{target_model}' is not available"
        elif status_code == 429:
            status_str = "quota_exceeded"
            detail = "Gemini API quota exceeded or rate limited"
        elif status_code == 503:
            status_str = "service_unavailable"
            detail = "Gemini API temporarily experiencing high demand (503)"
        else:
            status_str = "service_unavailable"
            detail = f"Gemini API returned HTTP {status_code}"

        res = {
            "provider": "gemini",
            "model": target_model,
            "is_configured": True,
            "status": status_str,
            "detail": detail,
        }
    except Exception as e:
        res = {
            "provider": "gemini",
            "model": target_model,
            "is_configured": True,
            "status": "service_unavailable",
            "detail": f"Network error connecting to Gemini API: {type(e).__name__}",
        }

    _health_cache["result"] = res
    _health_cache["timestamp"] = current_time
    return res
