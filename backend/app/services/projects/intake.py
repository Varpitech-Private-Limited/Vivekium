"""Project intake: validation and TEMPORARY staging of untrusted uploads.

The browser uploads each file straight to storage (rebuild phase 3, task 3.7):
`declare_upload` runs before the signed link, `check_upload` on arrival, and
`check_file_count` and `check_total_size` when the project is submitted. The staging prefix is
`project-intake/`, deliberately separate from the
durable `resumes/` and compliance prefixes: everything under it is transient
by contract and is deleted by the pipeline once derived evidence persists (an
object-store lifecycle rule on the prefix is the backstop for anything a crash
orphans). Nothing durable may ever reference a `project-intake/` key except
`candidate_projects.intake_objects_json`, whose whole job is to track what
still awaits deletion.

Validation raises HTTPException with candidate-safe copy, the same contract
`resume_storage` follows, and never names a storage vendor.
"""
from __future__ import annotations

import os
import re

from fastapi import HTTPException, status

from app.services.projects.formats import classify
from app.services.projects.limits import ProjectLimits

INTAKE_PREFIX = "project-intake"

_WORD_PATTERN = re.compile(r"\b[\w'-]+\b")

#: Extensions whose magic bytes are known and therefore CHECKED. A mismatch on
#: an archive is refused (we extract archives); a mismatch elsewhere degrades
#: in the parser, which is already total.
_SIGNATURES: dict[str, bytes] = {
    ".zip": b"PK",
    ".docx": b"PK",
    ".xlsx": b"PK",
    ".pdf": b"%PDF",
}


def _error(code: int, message: str) -> HTTPException:
    return HTTPException(status_code=code, detail=message)


def count_words(text: str) -> int:
    return len(_WORD_PATTERN.findall(text or ""))


def validate_description(description: str, limits: ProjectLimits) -> str:
    cleaned = (description or "").strip()
    if not cleaned:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Describe the project in a few sentences.",
        )
    words = count_words(cleaned)
    if words > limits.description_max_words:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"The project description must be {limits.description_max_words} "
            f"words or fewer. Yours is {words} words.",
        )
    return cleaned


def validate_name(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Give the project a name."
        )
    return cleaned[:160]


def _normalise_filename(filename: str | None) -> str:
    name = os.path.basename((filename or "").strip())
    if not name or len(name) > 255:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "One of the selected files has an invalid filename.",
        )
    return name


def declare_upload(
    filename: str | None, content_type: str | None, size_bytes: int,
    limits: ProjectLimits,
) -> str:
    """The checks one project file passes before its signed upload link is
    issued. A ZIP only (S-30); unsupported formats INSIDE it are recorded
    downstream."""
    name = _normalise_filename(filename)
    if not name.lower().endswith(".zip"):
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Upload your project as a ZIP file, or give a public GitHub link.",
        )
    if size_bytes > limits.max_file_bytes:
        raise _error(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The file {name} is larger than the per-file limit of "
            f"{limits.max_file_bytes // (1024 * 1024)} MB.",
        )
    return name


def check_upload(data: bytes, filename: str, limits: ProjectLimits) -> None:
    """The checks one uploaded file passes on arrival (rebuild phase 3, task
    3.7): empty, the per-file ceiling and the signature. Archive safety stays
    in the pipeline, which extracts."""
    if not data:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"The file {filename} is empty.",
        )
    if len(data) > limits.max_file_bytes:
        raise _error(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The file {filename} is larger than the per-file limit of "
            f"{limits.max_file_bytes // (1024 * 1024)} MB.",
        )
    extension = os.path.splitext(filename.lower())[1]
    signature = _SIGNATURES.get(extension)
    if signature and not data.startswith(signature):
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"The file {filename} does not match its declared format.",
        )


def durable_key(upload_id: str) -> str:
    """One object per upload, never content-addressed: the pipeline deletes a
    project's originals once its evidence persists, and two projects holding
    the same bytes must not share the object one of them deletes."""
    return f"{INTAKE_PREFIX}/{upload_id}"


def check_file_count(count: int, limits: ProjectLimits) -> None:
    if count > limits.max_files:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"A project can include at most {limits.max_files} files.",
        )


def check_total_size(sizes: list[int], limits: ProjectLimits) -> None:
    """The total ceiling over one project's files."""
    if sum(sizes) > limits.max_total_bytes:
        raise _error(
            status.HTTP_413_CONTENT_TOO_LARGE,
            "The project upload exceeds the total size limit of "
            f"{limits.max_total_bytes // (1024 * 1024)} MB.",
        )


def file_metadata(uploads: list) -> list[dict[str, object]]:
    """The metadata persisted on the project row: never content, never a key."""
    rows: list[dict[str, object]] = []
    for upload in uploads:
        cls = classify(upload.filename)
        rows.append(
            {
                "filename": upload.filename,
                "content_type": upload.mime_type,
                "size_bytes": upload.size_bytes,
                "family": cls.family,
                "label": cls.label,
                "supported": cls.supported,
            }
        )
    return rows


def intake_objects(uploads: list) -> list[dict[str, str]]:
    """[{key, filename}] for the project row's deletion ledger."""
    return [{"key": upload.key, "filename": upload.filename} for upload in uploads]
