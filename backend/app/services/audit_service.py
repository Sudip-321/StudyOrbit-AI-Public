"""
Administrative Audit Logging Service for StudyOrbit AI (Phase 11).
Records sensitive institutional governance actions with strict secret/PII redaction.
"""

from datetime import datetime, timedelta, timezone
import math
from typing import Any, Dict, Optional
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.governance import AdminAuditLog
from app.models.user import User

SENSITIVE_KEY_TOKENS = (
    "password",
    "token",
    "secret",
    "api_key",
    "apikey",
    "hash",
    "credential",
    "authorization",
    "private_key",
)


def sanitize_audit_details(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Recursively strips secret keys and truncates long values from audit metadata."""
    if not isinstance(data, dict):
        return {}
    cleaned: Dict[str, Any] = {}
    for k, v in data.items():
        key_str = str(k)
        low_key = key_str.lower()
        if any(tok in low_key for tok in SENSITIVE_KEY_TOKENS):
            cleaned[key_str] = "[REDACTED]"
            continue
        if isinstance(v, dict):
            cleaned[key_str] = sanitize_audit_details(v)
        elif isinstance(v, list):
            cleaned[key_str] = [
                sanitize_audit_details(item) if isinstance(item, dict) else str(item)[:200]
                for item in v[:25]
            ]
        elif isinstance(v, str):
            cleaned[key_str] = v[:500]
        else:
            cleaned[key_str] = v
    return cleaned


class AuditService:
    """Manages immutable administrative audit log creation and filtered queries."""

    def record_action(
        self,
        db: Session,
        *,
        admin_user: User,
        action_type: str,
        target_type: str,
        target_id: Optional[str] = None,
        summary: str,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        commit: bool = False,
    ) -> AdminAuditLog:
        entry = AdminAuditLog(
            admin_user_id=admin_user.id,
            admin_email=admin_user.email,
            action_type=action_type.strip().upper()[:80],
            target_type=target_type.strip().lower()[:50],
            target_id=str(target_id)[:64] if target_id is not None else None,
            summary=summary.strip()[:500],
            details_json=sanitize_audit_details(details),
            ip_address=ip_address[:64] if ip_address else None,
        )
        db.add(entry)
        if commit:
            db.commit()
            db.refresh(entry)
        return entry

    def list_audit_logs(
        self,
        db: Session,
        *,
        action_type: Optional[str] = None,
        admin_id: Optional[int] = None,
        search: Optional[str] = None,
        days: Optional[int] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        query = select(AdminAuditLog)

        if action_type:
            query = query.where(AdminAuditLog.action_type == action_type.strip().upper())
        if admin_id is not None:
            query = query.where(AdminAuditLog.admin_user_id == admin_id)
        if search:
            term = f"%{search.strip()}%"
            query = query.where(
                AdminAuditLog.summary.ilike(term) | AdminAuditLog.admin_email.ilike(term)
            )
        if days and days > 0:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            query = query.where(AdminAuditLog.created_at >= cutoff)

        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * limit
        rows = (
            db.execute(
                query.order_by(desc(AdminAuditLog.created_at), desc(AdminAuditLog.id))
                .offset(offset)
                .limit(limit)
            )
            .scalars()
            .all()
        )
        pages = math.ceil(total / limit) if total > 0 else 1

        return {
            "logs": rows,
            "total": int(total),
            "page": page,
            "limit": limit,
            "pages": pages,
        }


audit_service = AuditService()
