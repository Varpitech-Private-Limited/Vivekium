"""Private S3-backed storage for customer compliance documents.

The sibling of `services/resume_storage`, and deliberately a separate module
rather than a parameter on it: a resume is a candidate artefact with its own
PDF/DOCX-only rule and its own folder, while a compliance record is a scan a
finance team produces — a photographed PAN card is a JPEG, and accepting one
must never widen what a resume upload will take.

Everything else mirrors resume_storage on purpose, because those behaviours
were chosen for good reasons and diverging would be a silent regression:

  * bytes never touch the application filesystem, nor this process: the
    browser uploads straight to storage and the bytes are checked on arrival
    (`services/direct_uploads`, rebuild phase 3 task 3.7);
  * the object key is the UPLOAD's id, so a retry after a lost response
    resolves to the asset already stored instead of creating a second one, and
    no two owners ever share an object;

Never name the vendor in user-facing copy (claude.md, 2026-07-26): every
message below states the limits, not where the bytes land.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from starlette.concurrency import run_in_threadpool

from app.services import object_storage

#: Scans and exports a finance team actually produces. DOCX is deliberately
#: absent — a compliance record is a signed/issued artefact, not an editable
#: document, and accepting one would invite an unsigned draft being filed as
#: the agreement.
ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_DOCUMENT_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    # Some browsers send this for a file picked from a file manager.
    "application/octet-stream",
}
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
OBJECT_PREFIX = "compliance"

#: Extension to the content type this store records.
MIME_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

#: Human-readable limits, used in the API description and the UI hint so the
#: two cannot drift apart.
UPLOAD_LIMITS_HINT = "PDF, JPG or PNG, up to 10 MB."


@dataclass(frozen=True)
class StoredDocument:
    public_id: str
    secure_url: str
    original_filename: str
    mime_type: str
    size_bytes: int
    uploaded_at: datetime
    sha256: str


def _error(code: int, message: str, *, retryable: bool = False) -> HTTPException:
    return HTTPException(
        status_code=code, detail={"message": message, "retryable": retryable}
    )


def _normalise_filename(filename: str | None) -> str:
    name = os.path.basename((filename or "").strip())
    if not name or len(name) > 255:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Choose a document file with a valid filename.",
        )
    return name


def assert_signature(data: bytes, extension: str) -> None:
    """Check the magic bytes, not just the extension.

    PUBLIC because a candidate's certificate upload needs exactly this check
    and must not carry a second implementation of it: a renamed executable
    given a .pdf extension is the whole reason the check exists, and two
    copies means one of them eventually loses a format.

    A renamed file is the ordinary case here (someone exports a scan and types
    a filename), and filing a corrupt PAN card that only reveals itself when
    the Provider clicks View is worse than refusing it at upload.
    """
    if extension == ".pdf" and not data.startswith(b"%PDF-"):
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The selected file is not a valid PDF.",
        )
    if extension in {".jpg", ".jpeg"} and not data.startswith(b"\xff\xd8\xff"):
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The selected file is not a valid JPEG image.",
        )
    if extension == ".png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The selected file is not a valid PNG image.",
        )


def declare_upload(
    filename: str | None, content_type: str | None, size_bytes: int
) -> str:
    """The checks a document passes before a signed upload link is issued.

    Returns the normalised filename; the bytes are checked on arrival
    (`check_upload`, rebuild phase 3 task 3.7).
    """
    name = _normalise_filename(filename)
    extension = os.path.splitext(name.lower())[1]
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Compliance documents must be {UPLOAD_LIMITS_HINT}",
        )
    if media_type and media_type not in ALLOWED_DOCUMENT_CONTENT_TYPES:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "The selected file type does not match a PDF, JPG or PNG document.",
        )
    if size_bytes > MAX_DOCUMENT_BYTES:
        raise _error(status.HTTP_413_CONTENT_TOO_LARGE, "Compliance documents must be 10 MB or smaller.")
    return name


def check_upload(data: bytes, filename: str) -> str:
    """The checks the uploaded bytes pass; returns the MIME type recorded."""
    extension = os.path.splitext(filename.lower())[1]
    if not data:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The selected document is empty."
        )
    if len(data) > MAX_DOCUMENT_BYTES:
        raise _error(
            status.HTTP_413_CONTENT_TOO_LARGE,
            "Compliance documents must be 10 MB or smaller.",
        )
    assert_signature(data, extension)
    return MIME_BY_EXTENSION[extension]


def durable_key(upload_id: str) -> str:
    """One object per upload, never per content: erasing one owner must not
    delete a copy another tenant still references."""
    return f"{OBJECT_PREFIX}/{upload_id}"


def document_from_upload(upload: Any) -> StoredDocument:
    """The document a checked direct upload became (`direct_uploads.claim`)."""
    return StoredDocument(
        public_id=upload.key,
        secure_url=upload.uri,
        original_filename=upload.filename,
        mime_type=upload.mime_type,
        size_bytes=upload.size_bytes,
        uploaded_at=upload.uploaded_at,
        sha256=upload.sha256,
    )


def _download(public_id: str) -> bytes:
    try:
        return object_storage.get_bytes(public_id)
    except object_storage.ObjectStorageError as exc:
        raise _error(
            status.HTTP_502_BAD_GATEWAY,
            "The document could not be loaded.",
        ) from exc


async def fetch_document_bytes(public_id: str) -> bytes:
    return await run_in_threadpool(_download, public_id)
