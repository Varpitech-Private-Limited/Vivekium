"""Deleting stored assessment media, on top of the shared S3 client.

No session is recorded and no spoken answer is uploaded since W-106, so what
is left is what deletion of media stored before it needs: a strict HEAD, a
HEAD-confirmed delete, and the abort of a multipart upload a recording left
open. `services/object_storage` is the one S3 client and this module reuses it.

Every function is sync, exactly as `object_storage`'s are; API callers wrap
them in `run_in_threadpool` and worker callers run them directly.
"""
from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.services import object_storage


def _bucket() -> str:
    bucket = (get_settings().s3_bucket or "").strip()
    if not bucket:
        raise object_storage.ObjectStorageNotConfigured(
            "No object storage bucket is configured."
        )
    return bucket


def _error(action: str, exc: Exception) -> object_storage.ObjectStorageError:
    code = ""
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        code = str(response.get("Error", {}).get("Code", ""))
    return object_storage.ObjectStorageError(f"Object store {action} failed: {code}")


def abort_multipart(*, key: str, upload_id: str) -> None:
    """Discard an upload and every part it holds. A no-op answer from the
    store for an upload that no longer exists is success: the parts are gone
    either way, and the bucket's abort-incomplete rule is the backstop."""
    from botocore.exceptions import ClientError  # noqa: PLC0415

    try:
        object_storage.client().abort_multipart_upload(
            Bucket=_bucket(), Key=key, UploadId=upload_id
        )
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in {"NoSuchUpload", "404"}:
            return
        raise _error("AbortMultipartUpload", exc) from exc



# ── Reads and verified deletion ──────────────────────────────────────────────


def exists(key: str) -> bool:
    """Whether an object is at `key`, by the strict HEAD below: a denied HEAD
    raises rather than reading as absent."""
    return head_size(key) is not None


#: The answers S3 gives a HEAD on a key that is not there. Nothing else means
#: absent: in particular a 403 is a missing GRANT, and reading it as "gone"
#: would let a worker with no permission confirm a deletion it never made.
_ABSENT_CODES = frozenset({"404", "NoSuchKey", "NotFound"})


def head_size(key: str) -> int | None:
    """The stored object's size, or None when the store says it is ABSENT.

    Stricter than `object_storage.exists` on purpose, and the difference is
    the reason this function exists: that helper serves a content-addressed
    PUT and reads a 403 as "not there for us", which is harmless before a
    conditional write and wrong after a delete. Here any answer other than
    not-found RAISES, so a denied or failed HEAD can never be mistaken for a
    confirmed absence.
    """
    from botocore.exceptions import ClientError  # noqa: PLC0415

    try:
        response: Any = object_storage.client().head_object(Bucket=_bucket(), Key=key)
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in _ABSENT_CODES:
            return None
        raise _error("HEAD", exc) from exc
    return int(response.get("ContentLength") or 0)


def delete_verified(key: str) -> bool:
    """Delete `key` and confirm with a HEAD that it is gone.

    The project-intake deletion contract: "the delete call returned" is the
    same class of non-evidence as "the pipeline was green", so the answer is
    the HEAD, not the delete. Returns True only when the store answers
    not-found afterwards; a refused DELETE or a HEAD that is anything but
    not-found RAISES `ObjectStorageError`, which every caller counts as a
    failure to retry. `object_storage.delete` is not used because it swallows
    every error (it exists to compensate a failed database write), and paired
    with a HEAD that reads 403 as absent it would have confirmed the deletion
    of an object a worker had no permission to touch.

    The bucket keeps a noncurrent version for one day under the lifecycle
    rule for these prefixes (`infra/modules/storage`), which is what turns this
    delete into a purge.
    """
    from botocore.exceptions import ClientError  # noqa: PLC0415

    try:
        object_storage.client().delete_object(Bucket=_bucket(), Key=key)
    except ClientError as exc:
        raise _error("DELETE", exc) from exc
    return head_size(key) is None
