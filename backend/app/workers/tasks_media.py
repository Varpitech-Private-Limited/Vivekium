"""The stored session recordings' purge.

Carved out of `workers/tasks.py` on 2026-09-24 (PLAN-p3 WP0). `workers/tasks.py`
imports this module so importing the registry still registers every task.

    pickready.purge_assessment_media          data-duties, retention

No session is recorded since W-106, and the owner removed video on 2026-12-28,
so every recording stored before it is purged here, with no retention wait.
"""
from __future__ import annotations

import logging

from app.workers.registry import Queue, task
from app.workers.runtime import _run, worker_session as _worker_session

logger = logging.getLogger(__name__)

#: The audit action written once per recording whose media the purge deleted.
MEDIA_PURGED = "assessment_media_purged"


@task(
    name="pickready.purge_assessment_media",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def purge_assessment_media() -> None:
    """Hourly purge of every stored recording (owner, 2026-12-28: no video).

    Every recording whose media is not yet deleted is due now
    (`media_retention.due_recordings`), and every deletion is HEAD-confirmed.
    The ROW survives with `media_deleted_at` stamped, so the record still says
    a recording existed and that its media is gone, and one `audit_log` row
    (ids only) is written in the same commit for each recording purged.

    One recording at a time, committing as it goes: a single transaction over
    the whole backlog would roll back deletions the object store has already
    performed and leave the counters disagreeing with the store. A deletion
    that does not confirm is counted and comes back next hour; there is no
    terminal failure state.
    """
    from app.services import assessment_media_retention as media_retention
    from app.services import deletion_requests
    from app.services.audit import audit

    async def _task() -> None:
        async with _worker_session() as session:
            due = await media_retention.due_recordings(session)
            purged = 0
            incomplete = 0
            for recording in due:
                outcome = await media_retention.delete_media_for_recording(
                    session, recording
                )
                done = outcome.finished and outcome.failure is None
                if done:
                    await audit(
                        session,
                        tenant_id=recording.tenant_id,
                        actor_user_id=None,
                        action=MEDIA_PURGED,
                        target_type="video_recording",
                        target_id=recording.id,
                        metadata={
                            "candidate_id": str(recording.candidate_id),
                            "conversation_id": str(recording.conversation_id),
                            "job_candidate_link_id": str(recording.job_candidate_link_id),
                            "objects_deleted": outcome.deleted,
                        },
                    )
                await session.commit()
                if done:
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
