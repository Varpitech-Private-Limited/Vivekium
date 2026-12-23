"""Uploads straight to storage (rebuild phase 3, task 3.7).

A browser never posts a file to the API. A function's request body is capped at
6 MB, and a resume, a project archive or a chat attachment passing through code
costs a function its whole run. Instead:

1. `sign`: the browser declares the file (name, type, size). The kind's
   declaration checks run, an upload record is written to the short-lived
   store (`core/kv`) in state `pending`, and a link is signed for one PUT of
   exactly that size and type to `incoming/<upload id>`.
2. The browser PUTs the bytes to storage.
3. `verify`: storage's object-created event reaches the worker
   (`pickready.verify_direct_upload`, through EventBridge and the
   `waiting-person` queue). The checks that used to run in the request (type,
   size, signature) run on the bytes, and the record moves to `ready` or to
   `rejected` with the person's sentence. A rejected object is deleted.
4. `claim`: the route that uses the file (apply, compliance, project, chat)
   names the upload id. Only a `ready` upload of the right kind, owned by the
   caller, is accepted; it is copied to its durable key and the incoming
   object is deleted. NOTHING USES A FILE BEFORE ITS CHECKS PASS: the state on
   the record is the gate, and `pending` answers 409.

Uploads nobody claims are not kept: the record expires after a day and a
lifecycle rule on `incoming/` deletes the object (`infra/modules/storage`).

Video parts and spoken answers are signed by `services/video`, whose only
checks are the size and type the signature already enforces.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from app.core import kv
from app.services import company_logo, document_storage, object_storage, resume_storage
from app.services.projects import intake as project_intake
from app.services.projects import limits as project_limits
from app.services.projects import reading

logger = logging.getLogger(__name__)

INCOMING_PREFIX = "incoming"
#: How long a signed link may be used. Long enough for a slow connection to
#: send 25 MB, short enough that a copied link is not a lasting grant.
LINK_TTL_SECONDS = 900
#: How long an upload may wait to be used: an applicant uploads a resume and
#: then fills in the rest of the form.
RECORD_TTL_SECONDS = 24 * 3600

PENDING = "pending"
READY = "ready"
REJECTED = "rejected"

#: Chat attachments (moved from the request handler with the bytes). An
#: ALLOWLIST, because a denylist is a list of the formats somebody already
#: thought of.
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024
ALLOWED_ATTACHMENT_TYPES = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/webp",
        "text/plain",
        "text/csv",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
)

NOT_FOUND_DETAIL = "That upload was not found. Please upload the file again."
PENDING_DETAIL = "The file is still being checked. Please try again in a moment."
EMPTY_DETAIL = "The selected file is empty."
NOT_WHOLE_DETAIL = "The file did not arrive whole. Please upload it again."
UNCHECKED_DETAIL = (
    "This file could not be checked after several tries. Save it again and upload the new copy."
)
#: Checks of one file that may start. The queue delivers a message five times.
MAX_CHECKS = 3
CHANGED_DETAIL = "The file changed after it was checked. Please upload it again."


def _media_type(content_type: str | None) -> str:
    return (content_type or "").split(";", 1)[0].strip().lower()


def _declare_attachment(filename: str | None, content_type: str | None, size: int) -> str:
    media_type = _media_type(content_type)
    if media_type not in ALLOWED_ATTACHMENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"{media_type or 'That file type'} cannot be attached here.",
        )
    if size > MAX_ATTACHMENT_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Attachments are limited to {MAX_ATTACHMENT_BYTES // (1024 * 1024)}MB.",
        )
    return ((filename or "").strip() or "attachment")[:300]


#: A hiring manager's KPI or KRA file (V-HINT section 6): read once for the
#: outcome suggestion, then deleted at the lock. Text is extracted, so only
#: the two formats `projects.reading.read_document` reads.
MAX_KPI_BYTES = 10 * 1024 * 1024
KPI_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
_KPI_SIGNATURES = {".pdf": b"%PDF-", ".docx": b"PK"}


def _declare_kpi(filename: str | None, _content_type: str | None, size: int) -> str:
    name = os.path.basename((filename or "").strip())[:300] or "kpi"
    if os.path.splitext(name.lower())[1] not in KPI_TYPES:
        raise HTTPException(status_code=415, detail="Attach the KPI or KRA file as a PDF or DOCX.")
    if size > MAX_KPI_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"KPI or KRA files are limited to {MAX_KPI_BYTES // (1024 * 1024)}MB.",
        )
    return name


def _check_kpi(data: bytes, filename: str, _content_type: str) -> str:
    extension = os.path.splitext(filename.lower())[1]
    if extension not in KPI_TYPES or not data.startswith(_KPI_SIGNATURES[extension]):
        raise HTTPException(status_code=422, detail="The file is not a readable PDF or DOCX.")
    _assert_readable(data, filename)
    return KPI_TYPES[extension]


#: The candidate's own photo (owner 2026-12-21). Three image types, checked
#: by their first bytes on arrival, never by the declared type alone.
MAX_PHOTO_BYTES = 2 * 1024 * 1024
PHOTO_TYPES: dict[str, bytes] = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/webp": b"RIFF",
}


def _declare_photo(filename: str | None, content_type: str | None, size: int) -> str:
    if _media_type(content_type) not in PHOTO_TYPES:
        raise HTTPException(status_code=415, detail="Upload the photo as a JPEG, PNG or WebP image.")
    if size > MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Photos are limited to {MAX_PHOTO_BYTES // (1024 * 1024)}MB.",
        )
    return os.path.basename((filename or "").strip())[:300] or "photo"


def check_photo(data: bytes, _filename: str, content_type: str) -> str:
    """The recorded MIME type, when the bytes are the image they claim to be."""
    media_type = _media_type(content_type)
    signature = PHOTO_TYPES.get(media_type)
    webp_ok = media_type != "image/webp" or data[8:12] == b"WEBP"
    if signature is None or not data.startswith(signature) or not webp_ok:
        raise HTTPException(status_code=422, detail="The file is not a readable JPEG, PNG or WebP image.")
    return media_type


@dataclass(frozen=True)
class Kind:
    """One kind of upload: its checks before signing, on arrival, and its key."""

    name: str
    #: (filename, content type, declared size) -> normalised filename.
    declare: Callable[[str | None, str | None, int], str]
    #: (bytes, filename, content type) -> the MIME type recorded.
    check: Callable[[bytes, str, str], str]
    #: The record (with `sha256` and `id`) -> the durable object key.
    durable_key: Callable[[dict[str, Any]], str]


def _assert_readable(data: bytes, filename: str) -> None:
    """The file is read once before anything may use it, so the person hears of
    a refusal while the upload form is still in front of them."""
    try:
        reading.read_document(data, filename)
    except reading.DocumentRefused as exc:
        raise HTTPException(status_code=503 if exc.temporary else 422, detail=str(exc)) from exc


def _resume_check(data: bytes, filename: str, _content_type: str) -> str:
    mime_type = resume_storage.check_upload(data, filename)
    _assert_readable(data, filename)
    return mime_type


def _project_check(data: bytes, filename: str, content_type: str) -> str:
    project_intake.check_upload(data, filename, project_limits.from_settings())
    return content_type


_RESUME = dict(
    declare=resume_storage.declare_upload,
    check=_resume_check,
    durable_key=lambda record: resume_storage.durable_key(record["id"]),
)

KINDS: dict[str, Kind] = {
    kind.name: kind
    for kind in (
        # A candidate's own resume: main resume, apply, edit an application.
        Kind(name="resume", **_RESUME),
        # A resume a recruiter found elsewhere: one, or the data bank.
        Kind(name="sourced-resume", **_RESUME),
        Kind(
            name="compliance-document",
            declare=document_storage.declare_upload,
            check=lambda data, filename, _ct: document_storage.check_upload(data, filename),
            durable_key=lambda record: document_storage.durable_key(record["id"]),
        ),
        Kind(
            name="project-file",
            declare=lambda filename, ct, size: project_intake.declare_upload(
                filename, ct, size, project_limits.from_settings()
            ),
            check=_project_check,
            durable_key=lambda record: project_intake.durable_key(record["id"]),
        ),
        Kind(
            name="chat-attachment",
            declare=_declare_attachment,
            # Type and size are signed into the link and the size is
            # re-checked on arrival, so nothing more is read from the bytes.
            check=lambda _data, _filename, content_type: content_type,
            durable_key=lambda record: (
                f"conversations/{record['tenant_id']}/{record['sha256']}"
            ),
        ),
        Kind(
            name="company-logo",
            declare=company_logo.declare_upload,
            check=lambda data, filename, _ct: company_logo.check_upload(data, filename),
            durable_key=lambda record: company_logo.durable_key(
                record["tenant_id"], record["sha256"]
            ),
        ),
        Kind(
            name="candidate-photo",
            declare=_declare_photo,
            check=check_photo,
            durable_key=lambda record: f"candidate-photos/{record['id']}",
        ),
        Kind(
            name="kpi-file",
            declare=_declare_kpi,
            check=_check_kpi,
            durable_key=lambda record: f"vhint-kpi/{record['tenant_id']}/{record['id']}",
        ),
    )
}


@dataclass(frozen=True)
class VerifiedUpload:
    """A checked upload, at its durable key. What a route builds its row from."""

    upload_id: str
    kind: str
    key: str
    uri: str
    filename: str
    mime_type: str
    size_bytes: int
    sha256: str
    etag: str
    uploaded_at: datetime


def incoming_key(upload_id: str) -> str:
    return f"{INCOMING_PREFIX}/{upload_id}"


def _pk(upload_id: str) -> str:
    return f"upload:{upload_id}"


def _dump(record: dict[str, Any]) -> str:
    return json.dumps(record, sort_keys=True)


def _owner(user: Any) -> tuple[str, str]:
    return str(user.user_id), str(user.tenant_id or "")


def _message(exc: HTTPException) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        return str(detail.get("message") or "This file could not be accepted.")
    return str(detail)


async def sign(
    kind_name: str, user: Any, *, filename: str, content_type: str, size_bytes: int
) -> dict[str, Any]:
    """Run the kind's declaration checks and sign one PUT. Raises HTTPException."""
    kind = KINDS[kind_name]
    if size_bytes < 1:
        raise HTTPException(status_code=422, detail=EMPTY_DETAIL)
    name = kind.declare(filename, content_type, size_bytes)
    media_type = _media_type(content_type) or "application/octet-stream"
    upload_id = str(uuid.uuid4())
    user_id, tenant_id = _owner(user)
    record = {
        "id": upload_id,
        "kind": kind.name,
        "user_id": user_id,
        "tenant_id": tenant_id,
        "filename": name,
        "content_type": media_type,
        "size": int(size_bytes),
        "state": PENDING,
    }
    try:
        url, headers = await run_in_threadpool(
            object_storage.presigned_put,
            incoming_key(upload_id),
            content_type=media_type,
            size_bytes=int(size_bytes),
            ttl_seconds=LINK_TTL_SECONDS,
        )
        await kv.set(_pk(upload_id), _dump(record), RECORD_TTL_SECONDS)
    except (object_storage.ObjectStorageError, kv.KvUnavailable) as exc:
        logger.warning("direct_upload.sign_failed kind=%s error=%s", kind.name, type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Uploads are unavailable right now. Please try again shortly.",
        ) from exc
    return {"upload_id": upload_id, "url": url, "headers": headers}


async def _load(upload_id: str) -> dict[str, Any] | None:
    raw = await kv.get(_pk(upload_id))
    return json.loads(raw) if raw else None


async def state(upload_id: uuid.UUID, user: Any) -> dict[str, Any]:
    """Where one of the caller's uploads stands: a word and, if refused, why."""
    record = await _load(str(upload_id))
    if record is None or (record["user_id"], record["tenant_id"]) != _owner(user):
        raise HTTPException(status_code=404, detail=NOT_FOUND_DETAIL)
    return {"state": record["state"], "message": record.get("message")}


def _upload_id_from_key(key: str) -> str:
    prefix = f"{INCOMING_PREFIX}/"
    if not key.startswith(prefix):
        raise ValueError(f"not an incoming upload key: {key}")
    return str(uuid.UUID(key[len(prefix):]))


async def verify(key: str) -> str:
    """The object-created event for `key`: run the kind's checks on the bytes.

    Returns the outcome word. A store or network failure raises, so the queue
    delivers the event again; a refused file is an answer, recorded on the
    record, and its object is deleted.
    """
    upload_id = _upload_id_from_key(key)
    raw = await kv.get(_pk(upload_id))
    if raw is None:
        # Nobody can claim it: the record expired or never existed.
        logger.warning("direct_upload.unknown_object upload_id=%s", upload_id)
        await run_in_threadpool(object_storage.delete, key)
        return "unknown"
    record = json.loads(raw)
    if record["state"] != PENDING:
        return "already_checked"
    kind = KINDS[record["kind"]]
    data, etag = await run_in_threadpool(object_storage.get_bytes_with_etag, key)
    # Counted before the check, so a check that takes the worker down is
    # counted too and the queue's next deliveries come to an end.
    record["checks"] = int(record.get("checks", 0)) + 1
    counted = _dump(record)
    if not await kv.compare_and_set(_pk(upload_id), raw, counted, RECORD_TTL_SECONDS):
        return "already_checked"
    raw = counted
    updated = dict(record)
    try:
        if record["checks"] > MAX_CHECKS:
            raise HTTPException(status_code=422, detail=UNCHECKED_DETAIL)
        if len(data) != int(record["size"]):
            raise HTTPException(status_code=422, detail=NOT_WHOLE_DETAIL)
        mime_type = await run_in_threadpool(
            kind.check, data, record["filename"], record["content_type"]
        )
    except HTTPException as exc:
        updated.update(state=REJECTED, message=_message(exc))
    else:
        updated.update(
            state=READY,
            mime_type=mime_type,
            sha256=hashlib.sha256(data).hexdigest(),
            etag=etag,
        )
    if not await kv.compare_and_set(_pk(upload_id), raw, _dump(updated), RECORD_TTL_SECONDS):
        return "already_checked"
    if updated["state"] == REJECTED:
        logger.info("direct_upload.rejected kind=%s upload_id=%s", kind.name, upload_id)
        await run_in_threadpool(object_storage.delete, key)
    return updated["state"]


async def _ready_record(upload_id: uuid.UUID, kind: str, user: Any) -> dict[str, Any]:
    record = await _load(str(upload_id))
    if (
        record is None
        or record["kind"] != kind
        or (record["user_id"], record["tenant_id"]) != _owner(user)
    ):
        raise HTTPException(status_code=404, detail=NOT_FOUND_DETAIL)
    if record["state"] == PENDING:
        raise HTTPException(status_code=409, detail=PENDING_DETAIL)
    if record["state"] == REJECTED:
        raise HTTPException(status_code=422, detail=record.get("message") or NOT_WHOLE_DETAIL)
    return record


async def _move(record: dict[str, Any]) -> VerifiedUpload:
    """Copy a ready upload to its durable key and delete the incoming object."""
    kind = record["kind"]
    try:
        stored = await run_in_threadpool(
            object_storage.copy_if_absent,
            source_key=incoming_key(record["id"]),
            key=KINDS[kind].durable_key(record),
            content_type=record["mime_type"],
            metadata={
                "original_filename": record["filename"],
                "mime_type": record["mime_type"],
                "sha256": record["sha256"],
            },
            source_etag=record.get("etag"),
        )
    except object_storage.SourceChanged as exc:
        # The signed link outlives the check: bytes put after it are not the
        # bytes that passed. The object is dropped and the person starts over.
        await run_in_threadpool(object_storage.delete, incoming_key(record["id"]))
        raise HTTPException(status_code=422, detail=CHANGED_DETAIL) from exc
    except object_storage.ObjectStorageError as exc:
        raise HTTPException(
            status_code=503,
            detail="We could not securely store this file. Nothing was submitted; please retry.",
        ) from exc
    await run_in_threadpool(object_storage.delete, incoming_key(record["id"]))
    return VerifiedUpload(
        upload_id=record["id"],
        kind=kind,
        key=stored.key,
        uri=stored.uri,
        filename=record["filename"],
        mime_type=record["mime_type"],
        size_bytes=stored.size_bytes or int(record["size"]),
        sha256=record["sha256"],
        etag=stored.etag,
        uploaded_at=stored.created_at,
    )


async def claim(upload_id: uuid.UUID, *, kind: str, user: Any) -> VerifiedUpload:
    """The checked upload `upload_id`, moved to its durable key. Raises
    HTTPException: 404 not the caller's or not this kind, 409 still being
    checked, 422 refused (the person's sentence). Claiming twice is the same
    object, so a retried request after a lost response is harmless."""
    return await _move(await _ready_record(upload_id, kind, user))


async def claim_many(
    upload_ids: list[uuid.UUID],
    *,
    kind: str,
    user: Any,
    check_sizes: Callable[[list[int]], None] | None = None,
) -> list[VerifiedUpload]:
    """`claim` for a set of files. Every file must be ready, and `check_sizes`
    must accept their sizes, before any is moved."""
    records = [await _ready_record(upload_id, kind, user) for upload_id in upload_ids]
    if check_sizes is not None:
        check_sizes([int(record["size"]) for record in records])
    return [await _move(record) for record in records]
