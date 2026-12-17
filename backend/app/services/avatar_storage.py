"""
Secure Server-Side Avatar Upload Validation & Storage Helper for StudyOrbit AI.
Validates magic bytes (JPG/PNG/WebP), enforces 5 MB limit, sanitizes filenames,
prevents path traversal, and safely cleans up replaced user avatars.
"""

import base64
import re
import uuid
from pathlib import Path
from typing import Optional, Tuple
from fastapi import status

from app.core.exceptions import AppException

MAX_AVATAR_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_-]+\.(png|jpg|jpeg|webp)$")

# Store uploaded avatars in backend/uploads/avatars cleanly isolated from source code
AVATAR_UPLOAD_DIR = (
    Path(__file__).resolve().parent.parent.parent / "uploads" / "avatars"
).resolve()


def detect_image_type_from_magic(raw: bytes) -> Optional[str]:
    """Detects verified raster image type using binary file signatures (magic bytes)."""
    if len(raw) >= 8 and raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if len(raw) >= 3 and raw[:3] == b"\xff\xd8\xff":
        return "jpg"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


def validate_image_bytes(raw: bytes, declared_mime: Optional[str] = None) -> Tuple[str, bytes]:
    """Validates non-empty size <= 5 MB and real PNG/JPEG/WebP magic bytes."""
    if not raw or len(raw) == 0:
        raise AppException(
            message="Uploaded avatar file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="EMPTY_AVATAR_FILE",
        )
    if len(raw) > MAX_AVATAR_BYTES:
        raise AppException(
            message="Avatar image exceeds the maximum allowed size of 5 MB.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="AVATAR_TOO_LARGE",
        )
    if declared_mime and "svg" in declared_mime.lower():
        raise AppException(
            message="SVG avatars are blocked for security reasons. Please upload PNG, JPG, or WebP.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_AVATAR_FORMAT",
        )

    detected = detect_image_type_from_magic(raw)
    if not detected:
        raise AppException(
            message="Unsupported or corrupt image file. Only genuine JPG, PNG, and WebP images are allowed.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_AVATAR_FORMAT",
        )
    return detected, raw


def cleanup_user_avatar_files(user_id: int) -> None:
    """Deletes any previously stored avatar files owned by user_id."""
    if not AVATAR_UPLOAD_DIR.exists():
        return
    prefix = f"user_{user_id}_"
    for entry in AVATAR_UPLOAD_DIR.iterdir():
        try:
            if entry.is_file() and entry.name.startswith(prefix) and entry.resolve().is_relative_to(AVATAR_UPLOAD_DIR):
                entry.unlink(missing_ok=True)
        except Exception:
            pass


def save_avatar_bytes(user_id: int, raw: bytes, declared_mime: Optional[str] = None) -> str:
    """Validates and writes user avatar cleanly, returning API file route path."""
    ext, clean_bytes = validate_image_bytes(raw, declared_mime=declared_mime)
    AVATAR_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    cleanup_user_avatar_files(user_id)

    filename = f"user_{user_id}_{uuid.uuid4().hex[:12]}.{ext}"
    target = (AVATAR_UPLOAD_DIR / filename).resolve()
    if not target.is_relative_to(AVATAR_UPLOAD_DIR):
        raise AppException("Invalid avatar storage path.", status_code=400, code="INVALID_PATH")

    target.write_bytes(clean_bytes)
    return f"/api/v1/profile/avatar/file/{filename}"


def resolve_avatar_file_path(filename: str) -> Path:
    """Strictly resolves an uploaded avatar file path with path-traversal protection."""
    clean_name = filename.strip()
    if "/" in clean_name or "\\" in clean_name or ".." in clean_name or not SAFE_FILENAME_RE.match(clean_name):
        raise AppException("Invalid avatar filename.", status_code=status.HTTP_400_BAD_REQUEST, code="INVALID_FILENAME")

    target = (AVATAR_UPLOAD_DIR / clean_name).resolve()
    if not target.is_relative_to(AVATAR_UPLOAD_DIR) or not target.is_file():
        raise AppException("Avatar file not found.", status_code=status.HTTP_404_NOT_FOUND, code="AVATAR_NOT_FOUND")
    return target


def validate_avatar_url_payload(avatar_url: str) -> str:
    """
    Validates base64 data URL (PNG/JPG/WebP <= 5 MB magic bytes verified)
    or strict HTTPS URL. Blocks javascript:, data:image/svg+xml, etc.
    """
    val = (avatar_url or "").strip()
    if not val:
        return ""

    if val.startswith("data:"):
        m = re.match(r"^data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=\s]+)$", val, re.IGNORECASE)
        if not m:
            raise AppException(
                message="Invalid base64 image format. Only PNG, JPG, and WebP data URLs are allowed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_AVATAR_FORMAT",
            )
        declared_sub = f"image/{m.group(1).lower()}"
        try:
            raw = base64.b64decode(m.group(2), validate=True)
        except Exception:
            raise AppException(
                message="Malformed base64 image payload.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_AVATAR_FORMAT",
            )
        validate_image_bytes(raw, declared_mime=declared_sub)
        return val

    if val.startswith("https://") or val.startswith("/api/v1/profile/avatar/file/"):
        if len(val) > 2048:
            raise AppException("Avatar URL is too long.", status_code=400, code="INVALID_AVATAR_URL")
        return val

    raise AppException(
        message="Avatar must be a validated JPG/PNG/WebP image upload, base64 data URL, or HTTPS URL.",
        status_code=status.HTTP_400_BAD_REQUEST,
        code="INVALID_AVATAR_URL",
    )
