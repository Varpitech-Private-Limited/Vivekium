"""The stored session recording's status values.

No session is recorded since W-106, so no status moves any more; these are
the values a recording stored before it can hold (the database CHECK,
migration 0081, also keeps older ones legal so every row still loads).

    recording -> uploaded -> compressing -> storing -> ready

A failure state names the step that failed.
"""
from __future__ import annotations

RECORDING = "recording"
UPLOADED = "uploaded"
COMPRESSING = "compressing"
STORING = "storing"
READY = "ready"

UPLOAD_FAILED = "upload_failed"
COMPRESSION_FAILED = "compression_failed"
STORAGE_FAILED = "storage_failed"

WORKING_STATUSES = (RECORDING, UPLOADED, COMPRESSING, STORING, READY)
FAILURE_STATUSES = (UPLOAD_FAILED, COMPRESSION_FAILED, STORAGE_FAILED)
STATUSES = WORKING_STATUSES + FAILURE_STATUSES
