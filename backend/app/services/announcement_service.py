"""
Admin Announcements Service for StudyOrbit AI (Phase 11).
Provides draft/publish/archive governance workflow, strict HTML/script sanitization,
audience targeting, and deduplicated in-app student notification delivery.
"""

from datetime import datetime, timezone
import html
import math
import re
from typing import Any, Dict, List, Optional
from fastapi import status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models.governance import AdminAnnouncement
from app.models.scheduling import Notification
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.services.audit_service import audit_service

VALID_PRIORITIES = {"low", "normal", "high", "urgent"}
VALID_AUDIENCES = {"all_students", "active_students", "onboarding_pending", "onboarding_completed"}
VALID_STATUSES = {"draft", "published", "archived"}

_SCRIPT_STYLE_RE = re.compile(r"<\s*(script|style)\b[^>]*>.*?<\s*/\s*\1\s*>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_JS_SCHEME_RE = re.compile(r"(javascript|vbscript|data\s*:\s*text/html)\s*:", re.IGNORECASE)


def sanitize_announcement_text(raw: str) -> str:
    """Sanitizes announcement text by stripping HTML tags, scripts, and unsafe URI schemes."""
    text = (raw or "").replace("\r\n", "\n")
    text = _SCRIPT_STYLE_RE.sub("", text)
    text = _HTML_TAG_RE.sub("", text)
    text = _JS_SCHEME_RE.sub("", text)
    text = html.unescape(text)
    # Remove remaining angle-bracket HTML fragments defensively
    text = text.replace("<", "").replace(">", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join(lines).strip()


class AnnouncementService:
    """Manages institutional announcements and notification dispatch."""

    def _validate_dates(
        self, publish_at: Optional[datetime], expires_at: Optional[datetime]
    ) -> None:
        if publish_at and expires_at:
            p_utc = publish_at if publish_at.tzinfo else publish_at.replace(tzinfo=timezone.utc)
            e_utc = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
            if e_utc <= p_utc:
                raise AppException(
                    "Expiry timestamp must be strictly after publication timestamp.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_ANNOUNCEMENT_DATES",
                )

    def _student_matches_audience(
        self,
        user: User,
        profile: Optional[StudentProfile],
        audience: str,
    ) -> bool:
        if user.role != "student" or not user.is_active:
            return False
        if profile and profile.notification_preferences:
            if profile.notification_preferences.get("in_app_notifications") is False:
                return False
        if audience in ("all_students", "active_students"):
            return True
        is_completed = bool(profile.onboarding_completed) if profile else False
        if audience == "onboarding_completed":
            return is_completed
        if audience == "onboarding_pending":
            return not is_completed
        return False

    def _dispatch_to_targeted_students(
        self, db: Session, ann: AdminAnnouncement
    ) -> int:
        now_utc = datetime.now(timezone.utc)
        if ann.status != "published":
            return 0
        if ann.publish_at:
            pub = ann.publish_at if ann.publish_at.tzinfo else ann.publish_at.replace(tzinfo=timezone.utc)
            if pub > now_utc:
                return 0
        if ann.expires_at:
            exp = ann.expires_at if ann.expires_at.tzinfo else ann.expires_at.replace(tzinfo=timezone.utc)
            if exp <= now_utc:
                return 0

        students = db.execute(
            select(User).where(User.role == "student", User.is_active.is_(True))
        ).scalars().all()
        if not students:
            return 0

        profiles = {
            p.user_id: p
            for p in db.execute(
                select(StudentProfile).where(StudentProfile.user_id.in_([s.id for s in students]))
            ).scalars().all()
        }

        dedup_key = f"announcement_{ann.id}"
        existing_uids = set(
            db.execute(
                select(Notification.user_id).where(Notification.dedup_key == dedup_key)
            ).scalars().all()
        )

        dispatched = 0
        for stu in students:
            if stu.id in existing_uids:
                continue
            prof = profiles.get(stu.id)
            if not self._student_matches_audience(stu, prof, ann.target_audience):
                continue
            db.add(
                Notification(
                    user_id=stu.id,
                    notification_type="admin_announcement",
                    title=ann.title,
                    message=ann.content,
                    related_entity_type="admin_announcement",
                    related_entity_id=ann.id,
                    dedup_key=dedup_key,
                    priority=ann.priority,
                    action_url="/#/notifications",
                    metadata_json={
                        "target_audience": ann.target_audience,
                        "priority": ann.priority,
                    },
                    is_read=False,
                )
            )
            dispatched += 1
        return dispatched

    def sync_published_announcements_for_student(
        self, db: Session, user_id: int
    ) -> int:
        """Delivers any active published announcements applicable to a specific student."""
        stu = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
        if not stu or stu.role != "student" or not stu.is_active:
            return 0

        prof = db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        ).scalar_one_or_none()

        now_utc = datetime.now(timezone.utc)
        published_anns = db.execute(
            select(AdminAnnouncement).where(AdminAnnouncement.status == "published")
        ).scalars().all()

        created = 0
        for ann in published_anns:
            if ann.publish_at:
                pub = ann.publish_at if ann.publish_at.tzinfo else ann.publish_at.replace(tzinfo=timezone.utc)
                if pub > now_utc:
                    continue
            if ann.expires_at:
                exp = ann.expires_at if ann.expires_at.tzinfo else ann.expires_at.replace(tzinfo=timezone.utc)
                if exp <= now_utc:
                    continue
            if not self._student_matches_audience(stu, prof, ann.target_audience):
                continue

            dedup_key = f"announcement_{ann.id}"
            exists = db.execute(
                select(Notification.id).where(
                    Notification.user_id == user_id,
                    Notification.dedup_key == dedup_key,
                )
            ).scalar_one_or_none()
            if exists:
                continue

            db.add(
                Notification(
                    user_id=user_id,
                    notification_type="admin_announcement",
                    title=ann.title,
                    message=ann.content,
                    related_entity_type="admin_announcement",
                    related_entity_id=ann.id,
                    dedup_key=dedup_key,
                    priority=ann.priority,
                    action_url="/#/notifications",
                    metadata_json={
                        "target_audience": ann.target_audience,
                        "priority": ann.priority,
                    },
                    is_read=False,
                )
            )
            created += 1
        return created

    def create_announcement(
        self,
        db: Session,
        admin_user: User,
        *,
        title: str,
        content: str,
        priority: str = "normal",
        target_audience: str = "all_students",
        publish_at: Optional[datetime] = None,
        expires_at: Optional[datetime] = None,
        publish_now: bool = False,
        ip_address: Optional[str] = None,
    ) -> AdminAnnouncement:
        clean_title = sanitize_announcement_text(title)
        clean_content = sanitize_announcement_text(content)
        if len(clean_title) < 3:
            raise AppException(
                "Announcement title must contain at least 3 valid text characters.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_ANNOUNCEMENT_TITLE",
            )
        if len(clean_content) < 5:
            raise AppException(
                "Announcement content must contain at least 5 valid text characters.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_ANNOUNCEMENT_CONTENT",
            )

        prio = (priority or "normal").strip().lower()
        aud = (target_audience or "all_students").strip().lower()
        if prio not in VALID_PRIORITIES:
            raise AppException("Invalid announcement priority.", status_code=400, code="INVALID_PRIORITY")
        if aud not in VALID_AUDIENCES:
            raise AppException("Invalid target audience.", status_code=400, code="INVALID_AUDIENCE")

        self._validate_dates(publish_at, expires_at)

        now_utc = datetime.now(timezone.utc)
        ann = AdminAnnouncement(
            title=clean_title[:200],
            content=clean_content,
            priority=prio,
            target_audience=aud,
            status="published" if publish_now else "draft",
            publish_at=publish_at or (now_utc if publish_now else None),
            expires_at=expires_at,
            published_at=now_utc if publish_now else None,
            created_by_user_id=admin_user.id,
            published_by_user_id=admin_user.id if publish_now else None,
        )
        db.add(ann)
        db.flush()

        audit_service.record_action(
            db,
            admin_user=admin_user,
            action_type="ANNOUNCEMENT_PUBLISHED" if publish_now else "ANNOUNCEMENT_CREATED",
            target_type="announcement",
            target_id=str(ann.id),
            summary=(
                f"Published announcement '{ann.title}' ({ann.priority}) to {ann.target_audience}."
                if publish_now
                else f"Saved draft announcement '{ann.title}' ({ann.priority})."
            ),
            details={"priority": prio, "target_audience": aud, "status": ann.status},
            ip_address=ip_address,
        )

        if publish_now:
            self._dispatch_to_targeted_students(db, ann)

        db.commit()
        db.refresh(ann)
        return ann

    def update_announcement(
        self,
        db: Session,
        admin_user: User,
        announcement_id: int,
        updates: Dict[str, Any],
        ip_address: Optional[str] = None,
    ) -> AdminAnnouncement:
        ann = db.execute(
            select(AdminAnnouncement).where(AdminAnnouncement.id == announcement_id)
        ).scalar_one_or_none()
        if not ann:
            raise AppException("Announcement not found.", status_code=404, code="ANNOUNCEMENT_NOT_FOUND")
        if ann.status == "archived":
            raise AppException("Archived announcements cannot be modified.", status_code=400, code="ANNOUNCEMENT_ARCHIVED")

        if updates.get("title") is not None:
            clean_t = sanitize_announcement_text(str(updates["title"]))
            if len(clean_t) < 3:
                raise AppException("Announcement title too short.", status_code=400, code="INVALID_ANNOUNCEMENT_TITLE")
            ann.title = clean_t[:200]
        if updates.get("content") is not None:
            clean_c = sanitize_announcement_text(str(updates["content"]))
            if len(clean_c) < 5:
                raise AppException("Announcement content too short.", status_code=400, code="INVALID_ANNOUNCEMENT_CONTENT")
            ann.content = clean_c
        if updates.get("priority") is not None:
            p = str(updates["priority"]).strip().lower()
            if p not in VALID_PRIORITIES:
                raise AppException("Invalid announcement priority.", status_code=400, code="INVALID_PRIORITY")
            ann.priority = p
        if updates.get("target_audience") is not None:
            a = str(updates["target_audience"]).strip().lower()
            if a not in VALID_AUDIENCES:
                raise AppException("Invalid target audience.", status_code=400, code="INVALID_AUDIENCE")
            ann.target_audience = a
        if "publish_at" in updates:
            ann.publish_at = updates["publish_at"]
        if "expires_at" in updates:
            ann.expires_at = updates["expires_at"]

        self._validate_dates(ann.publish_at, ann.expires_at)

        audit_service.record_action(
            db,
            admin_user=admin_user,
            action_type="ANNOUNCEMENT_UPDATED",
            target_type="announcement",
            target_id=str(ann.id),
            summary=f"Updated announcement '{ann.title}'.",
            details={"updated_fields": sorted(updates.keys())},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(ann)
        return ann

    def publish_announcement(
        self,
        db: Session,
        admin_user: User,
        announcement_id: int,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        ann = db.execute(
            select(AdminAnnouncement).where(AdminAnnouncement.id == announcement_id)
        ).scalar_one_or_none()
        if not ann:
            raise AppException("Announcement not found.", status_code=404, code="ANNOUNCEMENT_NOT_FOUND")
        if ann.status == "archived":
            raise AppException("Cannot publish an archived announcement.", status_code=400, code="ANNOUNCEMENT_ARCHIVED")

        now_utc = datetime.now(timezone.utc)
        if ann.expires_at:
            exp = ann.expires_at if ann.expires_at.tzinfo else ann.expires_at.replace(tzinfo=timezone.utc)
            if exp <= now_utc:
                raise AppException(
                    "Announcement expiry date is already in the past.",
                    status_code=400,
                    code="ANNOUNCEMENT_EXPIRED",
                )

        ann.status = "published"
        ann.published_at = ann.published_at or now_utc
        ann.publish_at = ann.publish_at or now_utc
        ann.published_by_user_id = admin_user.id

        dispatched = self._dispatch_to_targeted_students(db, ann)
        audit_service.record_action(
            db,
            admin_user=admin_user,
            action_type="ANNOUNCEMENT_PUBLISHED",
            target_type="announcement",
            target_id=str(ann.id),
            summary=f"Published announcement '{ann.title}' ({dispatched} new notifications delivered).",
            details={"dispatched_count": dispatched, "target_audience": ann.target_audience},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(ann)
        return {"announcement": ann, "dispatched_notifications": dispatched}

    def archive_announcement(
        self,
        db: Session,
        admin_user: User,
        announcement_id: int,
        ip_address: Optional[str] = None,
    ) -> AdminAnnouncement:
        ann = db.execute(
            select(AdminAnnouncement).where(AdminAnnouncement.id == announcement_id)
        ).scalar_one_or_none()
        if not ann:
            raise AppException("Announcement not found.", status_code=404, code="ANNOUNCEMENT_NOT_FOUND")

        ann.status = "archived"
        ann.archived_at = datetime.now(timezone.utc)

        audit_service.record_action(
            db,
            admin_user=admin_user,
            action_type="ANNOUNCEMENT_ARCHIVED",
            target_type="announcement",
            target_id=str(ann.id),
            summary=f"Archived announcement '{ann.title}'.",
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(ann)
        return ann

    def list_announcements(
        self,
        db: Session,
        *,
        status_filter: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        query = select(AdminAnnouncement)
        if status_filter and status_filter.strip().lower() in VALID_STATUSES:
            query = query.where(AdminAnnouncement.status == status_filter.strip().lower())

        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * limit
        rows = (
            db.execute(
                query.order_by(desc(AdminAnnouncement.created_at), desc(AdminAnnouncement.id))
                .offset(offset)
                .limit(limit)
            )
            .scalars()
            .all()
        )
        pages = math.ceil(total / limit) if total > 0 else 1
        return {"announcements": rows, "total": int(total), "page": page, "limit": limit, "pages": pages}


announcement_service = AnnouncementService()
