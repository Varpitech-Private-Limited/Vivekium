"""The company logo: what may be uploaded, where it lives, how it is addressed.

Uploaded by whoever holds `edit_company_profile` on the Company Profile page,
through the direct-upload flow like every other file (kind `company-logo`). It
is a private object; the only way to read it is
`GET /companies/logos/{tenant_id}`, which the public job page uses in place of
the company's initials.

SVG IS ALLOWED, AND IS THE RISKY ONE. An SVG is a document that can carry
script. Three controls, each enough on its own for the common case: the check
below refuses an SVG with script, event handlers or external references; the
route serves it under `Content-Security-Policy: sandbox` with `nosniff`; and
every surface renders it through `<img>`, where an SVG's script never runs.
"""
from __future__ import annotations

import os
import re

from fastapi import HTTPException, status

#: 1 MB. A logo larger than this is a photograph or an unoptimised export, and
#: the public page loads it for every visitor.
MAX_LOGO_BYTES = 1024 * 1024

LOGO_TYPES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}
UPLOAD_HINT = "PNG, JPEG, SVG or WebP, up to 1 MB."

_SVG_FORBIDDEN = re.compile(
    # Any href that is not an in-document "#fragment" reference.
    rb"<script|<foreignobject|javascript:|\son[a-z]+\s*=|<!entity|[\s:]href\s*=\s*(?![\"']?#)",
    re.IGNORECASE,
)


def _extension(filename: str | None) -> str:
    return os.path.splitext((filename or "").strip().lower())[1]


def declare_upload(filename: str | None, _content_type: str | None, size: int) -> str:
    """Refuse a wrong type or an oversized file before a link is signed."""
    name = os.path.basename((filename or "").strip())[:300] or "logo"
    if _extension(name) not in LOGO_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Upload the logo as {UPLOAD_HINT}",
        )
    if size > MAX_LOGO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="The logo must be 1 MB or smaller.",
        )
    return name


def _is_svg(data: bytes) -> bool:
    head = data[:1024].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    return (head.startswith(b"<?xml") or head.startswith(b"<svg")) and b"<svg" in data[:4096].lower()


def check_upload(data: bytes, filename: str) -> str:
    """The checks the uploaded bytes pass; returns the MIME type recorded."""
    extension = _extension(filename)
    if not data:
        raise HTTPException(status_code=422, detail="The selected logo is empty.")
    if len(data) > MAX_LOGO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="The logo must be 1 MB or smaller.",
        )
    valid = {
        ".png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": data.startswith(b"\xff\xd8\xff"),
        ".jpeg": data.startswith(b"\xff\xd8\xff"),
        ".webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP",
        ".svg": _is_svg(data),
    }.get(extension, False)
    if not valid:
        raise HTTPException(
            status_code=422, detail=f"The file is not a valid {extension.lstrip('.').upper() or 'image'}."
        )
    if extension == ".svg" and _SVG_FORBIDDEN.search(data):
        raise HTTPException(
            status_code=422,
            detail="This SVG contains scripts or links. Export it as a plain image and upload again.",
        )
    return LOGO_TYPES[extension]


def durable_key(tenant_id: str, sha256: str) -> str:
    return f"company-logos/{tenant_id}/{sha256}"


def public_path(tenant_id: object, sha256: str | None) -> str | None:
    """The logo's address relative to the API base, versioned by its content
    so a replaced logo is never served from a cache. None without a logo."""
    if not sha256:
        return None
    return f"/companies/logos/{tenant_id}?v={sha256[:16]}"


assert public_path("t", None) is None
assert public_path("t", "ab" * 32) == "/companies/logos/t?v=" + "ab" * 8
