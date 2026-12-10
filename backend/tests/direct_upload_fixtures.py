"""Test doubles for uploads that go straight to storage (rebuild phase 3, task 3.7).

Two layers, so each test fakes no more than it must:

* `MemoryKv` replaces the short-lived store (`core/kv`) with a dict, for the
  tests of `services/direct_uploads` itself (sign, verify, claim), which run
  against `fake_s3` too.
* `FakeUploads` replaces `direct_uploads.claim` and `claim_many` for the
  tests of a route that USES an upload. `add` runs the kind's REAL arrival
  checks on the bytes, so a route test still sees a bad PDF refused with the
  person's sentence; only the transport is skipped.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException

from app.services import direct_uploads


class MemoryKv:
    def __init__(self) -> None:
        self.items: dict[str, str] = {}

    async def get(self, pk: str, sk: str = "-") -> str | None:
        return self.items.get(pk)

    async def set(self, pk: str, value: str, ttl: int, sk: str = "-") -> None:
        assert ttl > 0
        self.items[pk] = value

    async def compare_and_set(
        self, pk: str, expected: str, value: str, ttl: int, sk: str = "-"
    ) -> bool:
        if self.items.get(pk) != expected:
            return False
        self.items[pk] = value
        return True

    def install(self, monkeypatch) -> "MemoryKv":
        from app.core import kv

        for name in ("get", "set", "compare_and_set"):
            monkeypatch.setattr(kv, name, getattr(self, name))
        return self


class FakeUploads:
    def __init__(self, store: Any = None) -> None:
        #: A `fake_s3.FakeS3`, for a route that reads the bytes back after the
        #: claim (the data bank reads each resume's contact details).
        self.store = store
        self.uploads: dict[str, tuple[str, Any]] = {}
        self.claimed: list[str] = []

    def add(
        self,
        kind: str,
        data: bytes,
        filename: str,
        content_type: str = "application/octet-stream",
        *,
        tenant_id: Any = None,
    ) -> str:
        """An upload whose arrival checks have run. Returns its id."""
        upload_id = str(uuid.uuid4())
        sha256 = hashlib.sha256(data).hexdigest()
        try:
            mime_type = direct_uploads.KINDS[kind].check(data, filename, content_type)
        except HTTPException as exc:
            self.uploads[upload_id] = (kind, exc)
            return upload_id
        record = {"id": upload_id, "sha256": sha256, "tenant_id": str(tenant_id or "")}
        key = direct_uploads.KINDS[kind].durable_key(record)
        if self.store is not None:
            self.store.objects[key] = data
        self.uploads[upload_id] = (
            kind,
            direct_uploads.VerifiedUpload(
                upload_id=upload_id,
                kind=kind,
                key=key,
                uri=f"s3://readypick-test-private/{key}",
                filename=filename,
                mime_type=mime_type,
                size_bytes=len(data),
                sha256=sha256,
                etag="test-etag",
                uploaded_at=datetime.now(timezone.utc),
            ),
        )
        return upload_id

    async def claim(self, upload_id: uuid.UUID, *, kind: str, user: Any):
        found = self.uploads.get(str(upload_id))
        if found is None or found[0] != kind:
            raise HTTPException(status_code=404, detail=direct_uploads.NOT_FOUND_DETAIL)
        outcome = found[1]
        if isinstance(outcome, HTTPException):
            raise HTTPException(
                status_code=422, detail=direct_uploads._message(outcome)  # noqa: SLF001
            )
        self.claimed.append(str(upload_id))
        return outcome

    async def claim_many(self, upload_ids, *, kind: str, user: Any, check_sizes=None):
        found = [await self.claim(upload_id, kind=kind, user=user) for upload_id in upload_ids]
        if check_sizes is not None:
            check_sizes([upload.size_bytes for upload in found])
        return found

    def install(self, monkeypatch) -> "FakeUploads":
        monkeypatch.setattr(direct_uploads, "claim", self.claim)
        monkeypatch.setattr(direct_uploads, "claim_many", self.claim_many)
        return self
