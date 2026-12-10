"""The object-created event of a direct upload (rebuild phase 3, task 3.7).

    pickready.verify_direct_upload   one object under `incoming/`

Storage emits the event to EventBridge, whose rule sends this task's wire
format (`{"task", "kwargs": {"key"}}`) to the `waiting-person` queue
(`infra/modules/storage`). The checks live in `services/direct_uploads`.
"""
from __future__ import annotations

from app.core.kv import KvUnavailable
from app.services.object_storage import ObjectStorageError
from app.workers.registry import Queue, task
from app.workers.runtime import _run


@task(
    name="pickready.verify_direct_upload",
    queue=Queue.WAITING_PERSON,
    rls="bypass",
    rls_reason="no database: reads the object store and the short-lived store only",
    max_attempts=3,
    retry_on=(ObjectStorageError, KvUnavailable),
    summary="Check a file a browser uploaded straight to storage",
)
def verify_direct_upload(key: str) -> dict:
    from app.services import direct_uploads

    return {"outcome": _run(direct_uploads.verify(key))}
