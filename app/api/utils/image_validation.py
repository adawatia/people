"""Shared image-source validation for ERP employee photos and company branding logos.

Supports:
- HTTPS URLs (and safe app-relative paths beginning with a single ``/``)
- Base64 PNG/JPEG/WebP data URIs (``data:image/(png|jpeg|webp);base64,...``)
- Raw Base64-encoded PNG/JPEG/WebP payloads (e.g. Oracle BLOB ``UTL_ENCODE.BASE64_ENCODE``
  outputs), automatically normalized into a standard ``data:image/...;base64,...`` URI.

Raw SVG payloads and ``http://`` / ``javascript:`` URLs are rejected to preserve CSP
and prevent XSS.
"""

from __future__ import annotations

import base64
import binascii
import re
from urllib.parse import urlparse

MAX_IMAGE_BYTES = 250 * 1024  # 250 KB decoded ceiling
MAX_URL_LENGTH = 2048

_DATA_URI_RE = re.compile(
    r"^data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=\s]+)$",
    re.IGNORECASE,
)


def _detect_mime_from_bytes(raw: bytes) -> str | None:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


def validate_image_source(
    value: str | None,
    *,
    field_name: str = "image",
    max_bytes: int = MAX_IMAGE_BYTES,
) -> str | None:
    """Validate and normalize an image URL or Base64 payload."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    max_b64_chars = ((max_bytes + 2) // 3) * 4

    # 1. Explicit Data URI (PNG / JPEG / WebP only)
    if cleaned.lower().startswith("data:"):
        match = _DATA_URI_RE.match(cleaned)
        if not match:
            raise ValueError(
                f"{field_name} data URI must be a Base64-encoded PNG, JPEG, or WebP image."
            )
        b64_body = "".join(match.group(2).split())
        if len(b64_body) > max_b64_chars:
            raise ValueError(f"{field_name} exceeds maximum size of {max_bytes // 1024} KB.")
        try:
            decoded = base64.b64decode(b64_body, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError(f"{field_name} contains invalid Base64 image data.") from exc
        if len(decoded) == 0:
            raise ValueError(f"{field_name} image payload is empty.")
        if len(decoded) > max_bytes:
            raise ValueError(f"{field_name} exceeds maximum size of {max_bytes // 1024} KB.")
        detected = _detect_mime_from_bytes(decoded)
        if detected is None:
            raise ValueError(
                f"{field_name} bytes do not match a valid PNG, JPEG, or WebP image."
            )
        return f"data:image/{detected};base64,{b64_body}"

    # 2. HTTPS URL or safe single-slash local asset path
    if cleaned.startswith("/") and not cleaned.startswith("//"):
        if len(cleaned) > MAX_URL_LENGTH:
            raise ValueError(f"{field_name} path exceeds {MAX_URL_LENGTH} characters.")
        return cleaned

    lower = cleaned.lower()
    if lower.startswith("https://"):
        if len(cleaned) > MAX_URL_LENGTH:
            raise ValueError(f"{field_name} URL exceeds {MAX_URL_LENGTH} characters.")
        parsed = urlparse(cleaned)
        if not parsed.netloc:
            raise ValueError(f"{field_name} must be a valid HTTPS URL.")
        return cleaned

    if "://" in cleaned or lower.startswith(("http:", "javascript:", "vbscript:", "file:")):
        raise ValueError(f"{field_name} must use HTTPS, a local path, or Base64 PNG/JPEG/WebP data.")

    # 3. Raw Base64 string (common from Oracle UTL_ENCODE.BASE64_ENCODE / middleware)
    b64_candidate = "".join(cleaned.split())
    if len(b64_candidate) > max_b64_chars:
        raise ValueError(f"{field_name} exceeds maximum size of {max_bytes // 1024} KB.")
    try:
        decoded = base64.b64decode(b64_candidate, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(
            f"{field_name} must be a valid HTTPS URL, PNG/JPEG/WebP Data URI, or Base64 image string."
        ) from exc
    if len(decoded) == 0:
        raise ValueError(f"{field_name} image payload is empty.")
    if len(decoded) > max_bytes:
        raise ValueError(f"{field_name} exceeds maximum size of {max_bytes // 1024} KB.")
    detected = _detect_mime_from_bytes(decoded)
    if detected is None:
        raise ValueError(
            f"{field_name} raw Base64 payload must decode to a valid PNG, JPEG, or WebP image."
        )
    return f"data:image/{detected};base64,{b64_candidate}"
