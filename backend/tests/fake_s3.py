"""An in-memory S3 client for the storage tests.

It implements exactly the calls `services/video/storage` and
`services/direct_uploads` make, with the
behaviour those calls rely on and nothing more:

  * aborting a multipart upload that is not in `uploads` answers
    `NoSuchUpload`;
  * every write records the encryption arguments it carried, so a test can
    assert the header the bucket policy demands;
  * `stubborn` keys survive a delete that returned success, which is the case
    only a HEAD can detect; `deny` keys answer 403 to everything, and
    `deny_head` keys answer 403 to a HEAD alone (a role that may delete but
    not read), which a strict HEAD must never read as "gone".

`install(monkeypatch)` points `object_storage.client()` at one instance and
sets the bucket settings the storage module refuses to run
without. The real module attribute is patched, never `sys.modules`
(claude.md, the Miti harness lesson).
"""
from __future__ import annotations

import hashlib
import pathlib
from typing import Any

from botocore.exceptions import ClientError

def _error(code: str, operation: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": code}}, operation)


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.uploads: dict[str, dict[str, Any]] = {}
        self.writes: list[dict[str, Any]] = []
        self.stubborn: set[str] = set()
        self.deny: set[str] = set()
        self.deny_head: set[str] = set()
        self.signed: list[dict[str, Any]] = []

    # ── guards ───────────────────────────────────────────────────────────
    def _check(self, key: str, operation: str) -> None:
        if key in self.deny:
            raise _error("403", operation)

    def _upload(self, key: str, upload_id: str, operation: str) -> dict[str, Any]:
        upload = self.uploads.get(upload_id)
        if upload is None or upload["key"] != key:
            raise _error("NoSuchUpload", operation)
        return upload

    def _etag(self, key: str) -> str:
        """The content hash, quoted as S3 returns it: new bytes, new ETag."""
        return '"' + hashlib.md5(self.objects[key]).hexdigest() + '"'  # noqa: S324

    # ── single objects ───────────────────────────────────────────────────
    def put_object(self, *, Bucket, Key, Body, ContentType, **sse) -> dict:
        self._check(Key, "PutObject")
        self.writes.append({"op": "PutObject", "key": Key, **sse})
        self.objects[Key] = bytes(Body)
        return {}

    def upload_file(self, filename, bucket, key, ExtraArgs=None) -> None:
        self._check(key, "PutObject")
        self.writes.append({"op": "upload_file", "key": key, **(ExtraArgs or {})})
        self.objects[key] = pathlib.Path(filename).read_bytes()

    def head_object(self, *, Bucket, Key) -> dict:
        self._check(Key, "HeadObject")
        if Key in self.deny_head:
            raise _error("403", "HeadObject")
        if Key not in self.objects:
            raise _error("404", "HeadObject")
        return {"ContentLength": len(self.objects[Key]), "ETag": self._etag(Key)}

    def get_object(self, *, Bucket, Key) -> dict:
        import io

        self._check(Key, "GetObject")
        if Key not in self.objects:
            raise _error("NoSuchKey", "GetObject")
        return {"Body": io.BytesIO(self.objects[Key]), "ETag": self._etag(Key)}

    def copy_object(self, *, Bucket, Key, CopySource, **kwargs) -> dict:
        self._check(Key, "CopyObject")
        source = CopySource["Key"]
        if source not in self.objects:
            raise _error("NoSuchKey", "CopyObject")
        match = kwargs.get("CopySourceIfMatch")
        if match is not None and match != self._etag(source):
            raise _error("PreconditionFailed", "CopyObject")
        self.writes.append({"op": "CopyObject", "key": Key, "source": source, **kwargs})
        self.objects[Key] = self.objects[source]
        return {}

    # ── signed links (rebuild phase 3, task 3.7) ─────────────────────────
    def generate_presigned_url(self, operation, Params, ExpiresIn) -> str:
        """Records what was signed. A test plays the browser by writing the
        bytes itself (`objects[...]`)."""
        self.signed.append({"op": operation, "expires": ExpiresIn, **Params})
        return f"https://signed.test/{operation}/{Params['Key']}"

    def delete_object(self, *, Bucket, Key) -> dict:
        self._check(Key, "DeleteObject")
        if Key not in self.stubborn:
            self.objects.pop(Key, None)
        return {}

    # ── multipart ────────────────────────────────────────────────────────

    def abort_multipart_upload(self, *, Bucket, Key, UploadId) -> dict:
        self._upload(Key, UploadId, "AbortMultipartUpload")
        del self.uploads[UploadId]
        return {}


def install(monkeypatch, store: FakeS3 | None = None) -> FakeS3:
    from app.core.config import get_settings
    from app.services import object_storage

    store = store or FakeS3()
    monkeypatch.setattr(object_storage, "client", lambda: store)
    settings = get_settings()
    monkeypatch.setattr(settings, "s3_bucket", "readypick-test-private")
    return store
