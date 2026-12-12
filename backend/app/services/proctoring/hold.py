"""The recruiter's decision after the third malpractice attempt (P-33).

    open_hold(session, ps, *, now, ref_id)       the third attempt: hold the exam
    is_held(session, ps)                         is it waiting for the recruiter?
    hold_out(session, ps)                        the candidate's waiting screen
    decide(session, ps, decision, *, actor_user_id, now, enqueue)
                                                 continue or stop
    end_at_closure(session, ps, *, now, enqueue) the job closed while it waited

THE HOLD IS A PAUSE ROW. An open `recruiter_decision` row in
`assessment_pauses` is the hold, exactly as an open `device_loss` row is the
device pause: no flag beside it to disagree with it. It has no cap, because the
clock stays held until a person answers; the turn timer subtracts it like every
other pause, and `gate.require_answerable` refuses an answer while it is open.

THE CANDIDATE MAY CLOSE THE PAGE AND COME BACK. The reconciler does not
abandon a held session (`workers/tasks_proctoring`); a held exam that nobody
decides ends with the job's closure (`end_at_closure`).

AFTER "CONTINUE" later attempts are recorded without a second hold: the
counter stays at its limit and `ingestion` notes each further act as
`no_warning_left`. Engineering choice recorded in `docs/spec/PROCTORING.md`.

The recruiter is told by email (`pickready.notify_proctoring_hold`, after the
commit) and on the job page, which lists the held assessments with Continue and
Stop (`GET /proctoring/jobs/{job_id}/held`). The report state of a held exam
reads `awaiting_decision` (`report.state_of`).
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.proctoring import (
    ENDED_OUTCOMES,
    OUTCOME_TERMINATED_WARNINGS,
    ProctoringEvent,
    ProctoringSession,
)
from app.schemas.proctoring import HoldOut
from app.services.assessment_conversation import pauses
from app.services.proctoring import catalog, phrasing

logger = logging.getLogger(__name__)

__all__ = [
    "DECISION_CONTINUE",
    "DECISION_STOP",
    "NotHeld",
    "open_hold",
    "is_held",
    "hold_out",
    "decide",
    "end_at_closure",
]

DECISION_CONTINUE = "continue"
DECISION_STOP = "stop"

Enqueue = Callable[[str], None]


class NotHeld(RuntimeError):
    """A decision arrived for an exam that is not waiting for one (already
    decided, ended, or never held). The API answers 409."""


async def open_hold(
    session: AsyncSession, ps: ProctoringSession, *, now: datetime, ref_id: uuid.UUID
) -> None:
    """Hold the exam with its clock stopped and tell the hiring team, after the
    commit, so a rolled-back attempt sends nobody an email."""
    from app.workers.dispatch import dispatch_after_commit  # noqa: PLC0415

    await pauses.open_pause(
        session, ps.conversation_id, pauses.PAUSE_RECRUITER_DECISION, at=now, ref_id=ref_id
    )
    dispatch_after_commit(session, "pickready.notify_proctoring_hold", args=[str(ps.id)])
    logger.info("proctoring.hold_opened session_id=%s", ps.id)


async def is_held(session: AsyncSession, ps: ProctoringSession) -> bool:
    if ps.outcome in ENDED_OUTCOMES:
        return False
    row = await pauses.unclosed_pause(
        session, ps.conversation_id, pauses.PAUSE_RECRUITER_DECISION
    )
    return row is not None


async def hold_out(session: AsyncSession, ps: ProctoringSession) -> HoldOut | None:
    if not await is_held(session, ps):
        return None
    return HoldOut(message=phrasing.HOLD_MESSAGE)


def _record(ps: ProctoringSession, event_type: str, now: datetime, metadata: dict) -> ProctoringEvent:
    return ProctoringEvent(
        id=uuid.uuid4(),
        tenant_id=ps.tenant_id,
        proctoring_session_id=ps.id,
        event_type=event_type,
        occurred_at=now,
        duration_ms=None,
        path=catalog.PATH_C,
        warning_issued=False,
        warning_number=None,
        confidence=None,
        question_id=None,
        metadata_json=metadata,
    )


async def _stop(
    session: AsyncSession,
    ps: ProctoringSession,
    reason: str,
    *,
    now: datetime,
    enqueue: Enqueue,
    metadata: dict,
) -> None:
    from app.services.proctoring import ingestion  # noqa: PLC0415 - ingestion imports this module

    session.add(_record(ps, reason, now, metadata))
    await ingestion.end_session(
        session, ps, outcome=OUTCOME_TERMINATED_WARNINGS, reason_code=reason, now=now
    )
    # Grade what was answered, after the commit (rule 4).
    enqueue(str(ps.job_candidate_link_id))


async def decide(
    session: AsyncSession,
    ps: ProctoringSession,
    decision: str,
    *,
    actor_user_id: uuid.UUID,
    now: datetime,
    enqueue: Enqueue,
) -> str:
    """Apply the recruiter's choice under the session's row lock and return the
    sentence that says what happened. Raises `NotHeld` when there is nothing to
    decide, so two recruiters pressing different buttons get one decision."""
    from app.services.proctoring import device_pause  # noqa: PLC0415

    if decision not in (DECISION_CONTINUE, DECISION_STOP):
        raise ValueError(f"{decision!r} is not a decision")
    await device_pause.lock(session, ps)
    if not await is_held(session, ps):
        raise NotHeld(str(ps.id))
    metadata = {"decided_by": str(actor_user_id)}
    if decision == DECISION_CONTINUE:
        await pauses.close_pause(
            session, ps.conversation_id, pauses.PAUSE_RECRUITER_DECISION, at=now
        )
        session.add(_record(ps, catalog.RECRUITER_CONTINUED, now, metadata))
        ps.updated_at = now
        await session.flush()
        logger.info("proctoring.hold_decided session_id=%s decision=continue", ps.id)
        return phrasing.DECISION_CONTINUED
    await _stop(session, ps, catalog.RECRUITER_STOPPED, now=now, enqueue=enqueue, metadata=metadata)
    logger.info("proctoring.hold_decided session_id=%s decision=stop", ps.id)
    return phrasing.DECISION_STOPPED


async def end_at_closure(
    session: AsyncSession, ps: ProctoringSession, *, now: datetime, enqueue: Enqueue
) -> bool:
    """End a held exam whose job closed before anyone decided. True when it
    ended one."""
    if not await is_held(session, ps):
        return False
    await _stop(session, ps, catalog.HOLD_ENDED_AT_CLOSURE, now=now, enqueue=enqueue, metadata={})
    logger.info("proctoring.hold_ended_at_closure session_id=%s", ps.id)
    return True
