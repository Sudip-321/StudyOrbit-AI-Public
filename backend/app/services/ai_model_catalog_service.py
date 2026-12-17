"""
Administrator-Controlled AI Model Catalog, Discovery, Precedence & Runtime Status Service.
Enforces strict server-side validation, excludes deprecated/hardcoded obsolete models,
discovers live Gemini models cleanly (with TTL cache), and resolves student vs platform precedence.
"""

import json
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.platform_settings import PlatformSettings
from app.models.student_profile import StudentProfile
from app.services.rag_service import check_pgvector_installed

logger = get_logger("studyorbit.services.ai_catalog")

DEFAULT_APPROVED_GEMINI_MODELS: List[str] = [
    "gemini-3.1-flash-lite-preview",
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
]

DEPRECATED_MODELS = {
    "gemini-1.5-pro",
    "gemini-1.5-flash",
    "gemini-1.5-flash-8b",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
}

GEMINI_MODEL_METADATA: Dict[str, Dict[str, str]] = {
    "gemini-3.1-flash-lite-preview": {
        "display_name": "Gemini 3.1 Flash Lite (Default)",
        "tier": "balanced",
        "description": "Fast, verified live default model for tutoring, syllabus structuring, and scheduling.",
    },
    "gemini-flash-lite-latest": {
        "display_name": "Gemini Flash Lite Latest",
        "tier": "fast",
        "description": "Low-latency rolling Flash Lite release optimized for rapid interactive study help.",
    },
    "gemini-3-flash-preview": {
        "display_name": "Gemini 3 Flash Preview",
        "tier": "reasoning",
        "description": "Higher-capacity Gemini 3 Flash model suited for complex derivations and deep explanations.",
    },
}

_DISCOVERY_CACHE_LOCK = threading.Lock()
_DISCOVERY_CACHE: Dict[str, Any] = {
    "result": None,
    "timestamp": 0.0,
}
_DISCOVERY_TTL_SECONDS = 300.0  # 5 minutes


def _ensure_platform_settings(db: Session) -> PlatformSettings:
    cfg = db.execute(select(PlatformSettings).where(PlatformSettings.id == 1)).scalar_one_or_none()
    if not cfg:
        cfg = PlatformSettings(
            id=1,
            app_name="StudyOrbit AI",
            default_language="en",
            default_time_zone="Asia/Kolkata",
            allow_student_registration=True,
            maintenance_mode=False,
            system_email_notifications=True,
            ai_default_provider="gemini",
            ai_default_model=DEFAULT_APPROVED_GEMINI_MODELS[0],
            enabled_ai_providers=["gemini"],
            approved_gemini_models=list(DEFAULT_APPROVED_GEMINI_MODELS),
            approved_openai_models=[],
            ai_daily_request_limit_per_user=100,
            ai_agent_execution_timeout_seconds=60,
            ai_service_active=True,
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def discover_live_gemini_models(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Discovers live Gemini generateContent models using server-side GEMINI_API_KEY.
    Results are cached for 5 minutes. Never exposes API keys.
    In testing mode, skips external HTTP unless explicitly forced.
    """
    settings = get_settings()
    now = time.time()

    with _DISCOVERY_CACHE_LOCK:
        if (
            not force_refresh
            and _DISCOVERY_CACHE["result"] is not None
            and (now - _DISCOVERY_CACHE["timestamp"]) < _DISCOVERY_TTL_SECONDS
        ):
            return _DISCOVERY_CACHE["result"]

    api_key = settings.GEMINI_API_KEY
    checked_at = datetime.now(timezone.utc).isoformat()
    if not api_key:
        res = {
            "status": "not_configured",
            "detail": "GEMINI_API_KEY is not configured on the server.",
            "models": [],
            "last_checked_at": checked_at,
        }
        with _DISCOVERY_CACHE_LOCK:
            _DISCOVERY_CACHE["result"] = res
            _DISCOVERY_CACHE["timestamp"] = now
        return res

    if settings.ENVIRONMENT == "testing" and not force_refresh:
        res = {
            "status": "configured",
            "detail": "Configured in test environment (live network discovery skipped).",
            "models": list(DEFAULT_APPROVED_GEMINI_MODELS),
            "last_checked_at": checked_at,
        }
        return res

    url = "https://generativelanguage.googleapis.com/v1beta/models"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "StudyOrbitAI/1.0", "x-goog-api-key": api_key},
    )

    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            raw_models = payload.get("models", []) if isinstance(payload, dict) else []
            discovered: List[str] = []
            for item in raw_models:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name", ""))
                short_name = name.replace("models/", "") if name.startswith("models/") else name
                methods = item.get("supportedGenerationMethods") or []
                if short_name and ("generateContent" in methods or not methods):
                    if "embedding" not in short_name and short_name not in DEPRECATED_MODELS:
                        discovered.append(short_name)

            res = {
                "status": "connected",
                "detail": f"Connected to Google Gemini API ({len(discovered)} compatible models discovered).",
                "models": discovered,
                "last_checked_at": checked_at,
            }
    except urllib.error.HTTPError as exc:
        code = exc.code
        if code in (401, 403):
            status_val = "auth_failed"
            detail = "Gemini API authentication failed on server credentials."
        elif code == 429:
            status_val = "quota_exceeded"
            detail = "Gemini API rate limit or quota exceeded (HTTP 429)."
        else:
            status_val = "unavailable"
            detail = f"Gemini API returned HTTP {code} during model catalog check."
        res = {
            "status": status_val,
            "detail": detail,
            "models": [],
            "last_checked_at": checked_at,
        }
    except Exception:
        res = {
            "status": "unavailable",
            "detail": "Unable to reach Google Gemini API right now.",
            "models": [],
            "last_checked_at": checked_at,
        }

    with _DISCOVERY_CACHE_LOCK:
        _DISCOVERY_CACHE["result"] = res
        _DISCOVERY_CACHE["timestamp"] = now
    return res


def get_approved_models_for_platform(cfg: PlatformSettings) -> Dict[str, Any]:
    """Extracts sanitized approved providers and models from PlatformSettings."""
    raw_providers = cfg.enabled_ai_providers if isinstance(cfg.enabled_ai_providers, list) else ["gemini"]
    enabled_providers = [p for p in raw_providers if p in ("gemini", "openai")]
    if not enabled_providers:
        enabled_providers = ["gemini"]

    raw_gemini = cfg.approved_gemini_models if isinstance(cfg.approved_gemini_models, list) else []
    approved_gemini = [m for m in raw_gemini if m and m not in DEPRECATED_MODELS]
    if not approved_gemini:
        approved_gemini = list(DEFAULT_APPROVED_GEMINI_MODELS)

    raw_openai = cfg.approved_openai_models if isinstance(cfg.approved_openai_models, list) else []
    approved_openai = [m for m in raw_openai if m]

    default_provider = cfg.ai_default_provider if cfg.ai_default_provider in enabled_providers else enabled_providers[0]
    default_model = cfg.ai_default_model
    if default_provider == "gemini":
        if not default_model or default_model in DEPRECATED_MODELS or default_model not in approved_gemini:
            default_model = approved_gemini[0]
    elif default_provider == "openai":
        if not approved_openai:
            default_provider = "gemini"
            default_model = approved_gemini[0]
        elif default_model not in approved_openai:
            default_model = approved_openai[0]

    return {
        "enabled_providers": enabled_providers,
        "approved_gemini_models": approved_gemini,
        "approved_openai_models": approved_openai,
        "platform_default_provider": default_provider,
        "platform_default_model": default_model,
    }


def resolve_effective_ai_config(
    db: Session,
    student_profile: Optional[StudentProfile] = None,
) -> Dict[str, Any]:
    """
    Resolves active runtime AI provider and model using strict precedence:
    1. Administrator platform/provider restrictions
    2. Administrator approved model list
    3. Valid student preference
    4. Platform safe default
    """
    cfg = _ensure_platform_settings(db)
    settings = get_settings()
    policy = get_approved_models_for_platform(cfg)

    enabled_providers = policy["enabled_providers"]
    approved_gemini = policy["approved_gemini_models"]
    approved_openai = policy["approved_openai_models"]
    platform_default_provider = policy["platform_default_provider"]
    platform_default_model = policy["platform_default_model"]

    openai_configured = bool(settings.OPENAI_API_KEY)
    gemini_configured = bool(settings.GEMINI_API_KEY)

    # Filter enabled_providers strictly by actually configured server keys if neither is present keep gemini as primary default
    runtime_usable_providers = []
    if "gemini" in enabled_providers:
        runtime_usable_providers.append("gemini")
    if "openai" in enabled_providers and openai_configured and approved_openai:
        runtime_usable_providers.append("openai")
    if not runtime_usable_providers:
        runtime_usable_providers = ["gemini"]

    req_provider = (student_profile.ai_provider if student_profile else platform_default_provider) or platform_default_provider
    req_provider = req_provider.strip().lower()
    req_model = (
        (student_profile.openai_model if req_provider == "openai" else student_profile.gemini_model)
        if student_profile
        else platform_default_model
    )

    fallback_reasons: List[str] = []

    if req_provider in runtime_usable_providers:
        active_provider = req_provider
    else:
        active_provider = platform_default_provider if platform_default_provider in runtime_usable_providers else "gemini"
        if req_provider == "openai":
            fallback_reasons.append(
                "OpenAI is currently disabled on this server (no OPENAI_API_KEY configured or restricted by administrator); using Google Gemini."
            )
        else:
            fallback_reasons.append(
                f"Requested provider '{req_provider}' is not enabled; using administrator default '{active_provider}'."
            )

    if active_provider == "gemini":
        preferred_gemini = (student_profile.gemini_model if student_profile else platform_default_model) or platform_default_model
        if preferred_gemini in approved_gemini and preferred_gemini not in DEPRECATED_MODELS:
            active_model = preferred_gemini
        else:
            active_model = platform_default_model if platform_default_model in approved_gemini else approved_gemini[0]
            if preferred_gemini in DEPRECATED_MODELS:
                fallback_reasons.append(
                    f"Legacy model '{preferred_gemini}' is deprecated and has been automatically upgraded to '{active_model}'."
                )
            elif preferred_gemini != active_model:
                fallback_reasons.append(
                    f"Model '{preferred_gemini}' is not on the administrator approved list; using '{active_model}'."
                )
    else:
        preferred_openai = (student_profile.openai_model if student_profile else "") or ""
        if preferred_openai in approved_openai:
            active_model = preferred_openai
        else:
            active_model = approved_openai[0]
            fallback_reasons.append(f"Using administrator approved OpenAI model '{active_model}'.")

    return {
        "ai_service_active": bool(cfg.ai_service_active),
        "active_provider": active_provider,
        "active_model": active_model,
        "requested_provider": req_provider,
        "requested_model": req_model,
        "platform_default_provider": platform_default_provider,
        "platform_default_model": platform_default_model,
        "fallback_applied": len(fallback_reasons) > 0,
        "fallback_notice": " ".join(fallback_reasons) if fallback_reasons else None,
        "gemini_configured": gemini_configured,
        "openai_configured": openai_configured,
        "enabled_providers": enabled_providers,
        "approved_gemini_models": approved_gemini,
        "approved_openai_models": approved_openai,
    }


def validate_student_model_selection(
    db: Session,
    ai_provider: Optional[str] = None,
    gemini_model: Optional[str] = None,
    openai_model: Optional[str] = None,
) -> None:
    """Blocks unapproved/deprecated models and disabled providers during student profile updates."""
    cfg = _ensure_platform_settings(db)
    settings = get_settings()
    policy = get_approved_models_for_platform(cfg)

    if ai_provider is not None:
        prov = ai_provider.strip().lower()
        if prov not in policy["enabled_providers"]:
            raise AppException(
                message=f"Provider '{prov}' is currently disabled by administrator policy.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PROVIDER_DISABLED",
            )
        if prov == "openai" and not settings.OPENAI_API_KEY:
            raise AppException(
                message="OpenAI is currently disabled because no OPENAI_API_KEY is configured on the server.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PROVIDER_NOT_CONFIGURED",
            )

    if gemini_model is not None:
        gm = gemini_model.strip()
        if gm in DEPRECATED_MODELS or gm not in policy["approved_gemini_models"]:
            raise AppException(
                message=(
                    f"Model '{gm}' is deprecated or not in the administrator approved Gemini models "
                    f"({', '.join(policy['approved_gemini_models'])})."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
                code="UNAPPROVED_AI_MODEL",
            )

    if openai_model is not None and (ai_provider == "openai" or policy["approved_openai_models"]):
        om = openai_model.strip()
        if policy["approved_openai_models"] and om not in policy["approved_openai_models"]:
            raise AppException(
                message=f"Model '{om}' is not in the administrator approved OpenAI models.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="UNAPPROVED_AI_MODEL",
            )


def build_student_ai_meta(
    db: Session,
    student_profile: Optional[StudentProfile] = None,
    include_live_check: bool = False,
) -> Dict[str, Any]:
    """
    Returns clean, honest AI provider & approved model metadata for the Student Settings UI.
    Never exposes API keys or secrets.
    """
    settings = get_settings()
    resolved = resolve_effective_ai_config(db, student_profile)
    discovery = discover_live_gemini_models(force_refresh=include_live_check)

    gemini_configured = bool(settings.GEMINI_API_KEY)
    openai_configured = bool(settings.OPENAI_API_KEY)

    if not gemini_configured:
        gemini_status = "unavailable"
        gemini_detail = "GEMINI_API_KEY is not configured on the server."
    else:
        gemini_status = discovery.get("status", "configured")
        if gemini_status not in {"connected", "configured", "unavailable", "not_verified", "quota_exceeded"}:
            gemini_status = "not_verified" if gemini_status == "auth_failed" else "unavailable"
        gemini_detail = discovery.get("detail", "Configured on server.")

    if not openai_configured:
        openai_status = "unavailable"
        openai_detail = "OpenAI is disabled: no OPENAI_API_KEY is configured and platform defaults to Google Gemini."
    elif "openai" not in resolved["enabled_providers"]:
        openai_status = "unavailable"
        openai_detail = "OpenAI is disabled by platform administrator policy."
    else:
        openai_status = "configured"
        openai_detail = "OpenAI configured and enabled by administrator."

    approved_gemini_details = []
    live_models = set(discovery.get("models") or [])
    for m_id in resolved["approved_gemini_models"]:
        meta = GEMINI_MODEL_METADATA.get(
            m_id,
            {
                "display_name": m_id,
                "tier": "custom",
                "description": "Administrator-approved Google Gemini model.",
            },
        )
        approved_gemini_details.append(
            {
                "id": m_id,
                "display_name": meta["display_name"],
                "tier": meta["tier"],
                "description": meta["description"],
                "is_default": m_id == resolved["platform_default_model"],
                "live_verified": (m_id in live_models) if live_models else None,
            }
        )

    pgvector_ready = check_pgvector_installed(db)
    rag_method = (
        "pgvector + PostgreSQL Full-Text Search (RRF)"
        if pgvector_ready
        else "hybrid_fts_plus_cosine_embedding (PostgreSQL FTS + Gemini embeddings in Python)"
        if gemini_configured
        else "postgresql_fts_only"
    )

    return {
        "ai_service_active": resolved["ai_service_active"],
        "active_provider": resolved["active_provider"],
        "active_model": resolved["active_model"],
        "student_preference_provider": resolved["requested_provider"],
        "student_preference_model": resolved["requested_model"],
        "platform_default_provider": resolved["platform_default_provider"],
        "platform_default_model": resolved["platform_default_model"],
        "fallback_applied": resolved["fallback_applied"],
        "fallback_notice": resolved["fallback_notice"],
        "rag_retrieval_method": rag_method,
        "pgvector_installed": pgvector_ready,
        "providers": [
            {
                "provider_id": "gemini",
                "display_name": "Google Gemini",
                "enabled": "gemini" in resolved["enabled_providers"],
                "configured": gemini_configured,
                "status": gemini_status,
                "detail": gemini_detail,
                "models": approved_gemini_details,
            },
            {
                "provider_id": "openai",
                "display_name": "OpenAI GPT",
                "enabled": "openai" in resolved["enabled_providers"] and openai_configured,
                "configured": openai_configured,
                "status": openai_status,
                "detail": openai_detail,
                "models": [
                    {
                        "id": m_id,
                        "display_name": m_id,
                        "tier": "standard",
                        "description": "Administrator-approved OpenAI model.",
                        "is_default": False,
                        "live_verified": None,
                    }
                    for m_id in resolved["approved_openai_models"]
                ],
            },
        ],
    }
