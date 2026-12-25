"""The stored session recordings' retention purge.

Carved out of `workers/tasks.py` on 2026-09-24 (PLAN-p3 WP0). `workers/tasks.py`
imports this module so importing the registry still registers every task.

    pickready.purge_assessment_media          data-duties, retention

No session is recorded since W-106, so the processing task and the recording
repair sweep are gone; recordings stored before it are purged here.
"""
from __future__ import annotations

import logging

from app.workers.registry import Queue, task
from app.workers.runtime import _run, worker_session as _worker_session

logger = logging.getLogger(__name__)


@task(
    name="pickready.purge_assessment_media",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def purge_assessment_media():
    """Hourly retention sweep: owner decision D4.

    A recording is purged at whichever comes first of its stored
    `media_purge_due_at` (the session end plus the retention setting) and its
    job's stored closure purge date. It asks the TABLE for both
    (`media_retention.due_recordings`), never a constant, and every deletion
    is HEAD-confirmed. The ROW survives with `media_deleted_at` stamped, so
    the record still says a recording existed and that its media is gone.

    One recording at a time, committing as it goes: a single transaction over
    the whole backlog would roll back deletions the object store has already
    performed and leave the counters disagreeing with the store. A deletion
    that does not confirm is counted and comes back next hour; there is no
    terminal failure state.
    """
    from app.services import assessment_media_retention as media_retention
    from app.services import deletion_requests

    async def _task():
        async with _worker_session() as session:
            due = await media_retention.due_recordings(session)
            purged = 0
            incomplete = 0
            for recording in due:
                outcome = await media_retention.delete_media_for_recording(
                    session, recording
                )
                await session.commit()
                if outcome.finished and outcome.failure is None:
                    purged += 1
                    continue
                incomplete += 1
                if recording.media_delete_failures >= deletion_requests.ATTEMPTS_BEFORE_ALARM:
                    logger.error(
                        "assessment_media.purge_stuck recording_id=%s failures=%d "
                        "failure=%s",
                        recording.id,
                        recording.media_delete_failures,
                        outcome.failure or "ObjectStillPresent",
                    )
            logger.info(
                "assessment_media.purged recordings=%d incomplete=%d",
                purged, incomplete,
            )
    _run(_task())
