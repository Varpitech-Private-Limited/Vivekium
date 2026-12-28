"""Event ingestion: the browser reports, the server notes (build document
section 5, owner 2026-12-28).

A NOTE IS ONLY A NOTE. Nothing here warns the candidate, counts toward a
limit, pauses the clock or ends the conversation, and nothing here is read by
anything that grades. Every event is stored as a fact for the Conversation
notes (`report.py`), which decides what is shown and in what words.

TWO THINGS THE BROWSER IS NOT TRUSTED WITH
------------------------------------------
1. THE IDENTIFIER. A client may send only `catalog.CLIENT_EMITTABLE`; an event
   under a server identifier is refused on its own (`EventBatchIn.refused`)
   and the valid events beside it are stored.
2. THE ACT. Switching tab also leaves full screen, and the browser reports
   both. Leaving the screen again within `attempt_merge_seconds` of the last
   time is recorded as the same act (`NOTE_SAME_ACT`), so "left the screen
   three times" counts acts, not reports. A focus loss shorter than
   `focus_loss_ignore_under_seconds` is recorded with `NOTE_UNDER_IGNORE_WINDOW`
   and is not shown.

WHAT ENDS A SESSION. Only the candidate finishing (`completed`) and the
reconciler's abandonment sweep (`end_session`, `abandoned`). A session ended
before 2026-12-28 by its monitoring (`terminated_integrity`) or by the hiring
team after a third attempt (`terminated_warnings`) keeps that outcome; nothing
writes either now.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation
from app.models.proctoring import (
    ENDED_OUTCOMES,
    ProctoringEvent,
    ProctoringSession,
)
from app.schemas.proctoring import EventBatchIn, EventIn, HeartbeatOut, IngestOut
from app.services.assessment_conversation import pauses
from app.services.proctoring import catalog, state
from app.services.proctoring.config import ProctoringConfig, get_config

logger = logging.getLogger(__name__)

__all__ = [
    "CONVERSATION_TERMINATED",
    "NOTE_KEY",
    "NOTE_SAME_ACT",
    "NOTE_UNDER_IGNORE_WINDOW",
    "RateLimited",
    "SessionEnded",
    "note_for",
    "ingest",
    "apply_server_event",
    "heartbeat",
    "end_session",
]

#: `assessment_conversations.status` once a session has ended without the
#: candidate finishing (the abandonment sweep). The conversation is neither
#: active (the gate refuses it) nor completed (`completed_at` stays NULL, so
#: the credit reconciler settles it as incomplete, which is what it is).
CONVERSATION_TERMINATED = "terminated"

#: `metadata_json` key under which the server records what it made of an event.
#: Internal; the report reads it to decide what counts as an occurrence.
NOTE_KEY = "server_note"
#: Leaving the screen again inside the merge window: the same act.
NOTE_SAME_ACT = "same_act"
#: A focus loss too short to note.
NOTE_UNDER_IGNORE_WINDOW = "under_ignore_window"
#: The merge window's key in the short-lived store.
_AWAY_WINDOW = "away"
#: The short-lived store's markers for the second-device rule.
_PAGE = "page"
_PAGE_BEFORE = "page_before"
_SECOND_DEVICE_ONCE = "second_device"

_MS_PER_SECOND = 1000
_MAX_DURATION_MS = 2**31 - 1


class RateLimited(RuntimeError):
    """The browser exceeded `catalog.CLIENT_RATE_LIMIT_PER_MINUTE`."""


class SessionEnded(RuntimeError):
    """An event arrived for a session that is over."""


def _below(duration_ms: int | None, seconds: float) -> bool:
    """True when a MEASURED duration is under the rule. An unmeasured duration
    (None) is trusted as sent: the browser is the only party that timed it."""
    return duration_ms is not None and duration_ms < int(seconds * _MS_PER_SECOND)


async def note_for(ps: ProctoringSession, event: EventIn, config: ProctoringConfig) -> dict[str, Any]:
    """What the server makes of one client event: the server note, if any."""
    if event.event_type == "WINDOW_FOCUS_LOST" and _below(
        event.duration_ms, config.focus_loss_ignore_under_seconds
    ):
        return {NOTE_KEY: NOTE_UNDER_IGNORE_WINDOW}
    if event.event_type in catalog.AWAY:
        if await state.in_cooldown(ps.id, _AWAY_WINDOW):
            return {NOTE_KEY: NOTE_SAME_ACT}
        await state.start_cooldown(ps.id, _AWAY_WINDOW, config.attempt_merge_seconds)
    return {}


def _row(
    ps: ProctoringSession,
    event_type: str,
    *,
    occurred_at: datetime,
    duration_ms: int | None = None,
    confidence: float | None = None,
    question_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> ProctoringEvent:
    return ProctoringEvent(
        id=uuid.uuid4(),
        tenant_id=ps.tenant_id,
        proctoring_session_id=ps.id,
        event_type=event_type,
        occurred_at=occurred_at,
        duration_ms=duration_ms,
        path=catalog.PATH_NOTED,
        warning_issued=False,
        warning_number=None,
        confidence=confidence,
        question_id=question_id,
        metadata_json=dict(metadata or {}),
    )


async def end_session(
    session: AsyncSession,
    ps: ProctoringSession,
    *,
    outcome: str,
    reason_code: str | None,
    now: datetime,
) -> None:
    """Close the proctoring session and the conversation under it.

    The reconciler's abandonment sweep is the one caller. Any pause still open
    is closed at `now` (or at its own cap, if that came first): an ended
    conversation has no clock left to stop.
    """
    ps.outcome = outcome
    ps.ended_at = now
    ps.termination_reason = reason_code
    ps.updated_at = now
    # Decided in the statement: the candidate may have submitted since this
    # session read the row, and a submitted assessment stays completed.
    await session.execute(
        update(AssessmentConversation)
        .where(
            AssessmentConversation.id == ps.conversation_id,
            AssessmentConversation.completed_at.is_(None),
        )
        .values(status=CONVERSATION_TERMINATED)
        .execution_options(synchronize_session=False)
    )
    await session.get(AssessmentConversation, ps.conversation_id, populate_existing=True)
    await pauses.close_all_open(session, ps.conversation_id, at=now)
    await session.flush()
    await state.clear_session(ps.id)


async def ingest(
    session: AsyncSession,
    ps: ProctoringSession,
    batch: EventBatchIn,
    *,
    now: datetime,
) -> IngestOut:
    """One client batch. Raises `SessionEnded`, `RateLimited` or
    `state.StateUnavailable`; the API maps those to 409, 429 and 503."""
    if ps.outcome in ENDED_OUTCOMES:
        raise SessionEnded(ps.outcome)
    total = await state.count_in_minute(ps.id, now, len(batch.events))
    if total > catalog.CLIENT_RATE_LIMIT_PER_MINUTE:
        logger.warning(
            "proctoring.rate_limited session_id=%s minute_total=%d", ps.id, total
        )
        raise RateLimited(str(total))
    config = get_config()
    for event in batch.valid:
        note = await note_for(ps, event, config)
        session.add(
            _row(
                ps, event.event_type, occurred_at=event.occurred_at,
                duration_ms=event.duration_ms, confidence=event.confidence,
                question_id=event.question_id, metadata={**event.metadata, **note},
            )
        )
    await session.flush()
    logger.info(
        "proctoring.ingest session_id=%s received=%d stored=%d refused=%d",
        ps.id, len(batch.events), len(batch.valid), len(batch.refused),
    )
    return IngestOut(accepted=len(batch.valid), status=ps.outcome, refused=batch.refused)


async def apply_server_event(
    session: AsyncSession,
    ps: ProctoringSession,
    event_type: str,
    *,
    now: datetime,
    duration_ms: int | None = None,
    question_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Note a SERVER-derived event (the interviewer's conduct records)."""
    if catalog.spec_for(event_type).client_emittable:
        raise ValueError(f"{event_type!r} is a client event; send it through ingest")
    if ps.outcome in ENDED_OUTCOMES:
        raise SessionEnded(ps.outcome)
    session.add(
        _row(
            ps, event_type, occurred_at=now, duration_ms=duration_ms,
            question_id=question_id, metadata=metadata,
        )
    )
    await session.flush()


async def _second_device(
    session: AsyncSession, ps: ProctoringSession, page_id: str, now: datetime, gap_seconds: int
) -> None:
    """Note the conversation open in two places at once, once per session.

    Each page sends its own random id with its heartbeat. A page that comes
    back after another took over, while that other one is still heartbeating,
    means two pages are running together. A page simply reopened (a reload in
    a new tab, a closed laptop opened again) never comes back to an older id,
    so it is not noted.
    """
    current = await state.recall(ps.id, _PAGE)
    stamp = f"{page_id}|{int(now.timestamp())}"
    if current is None:
        await state.remember(ps.id, _PAGE, stamp)
        return
    current_id, _, heard = current.partition("|")
    if current_id == page_id:
        await state.remember(ps.id, _PAGE, stamp)
        return
    before = await state.recall(ps.id, _PAGE_BEFORE)
    recent = heard.isdigit() and now.timestamp() - int(heard) <= gap_seconds
    if before == page_id and recent and await state.claim_once(ps.id, _SECOND_DEVICE_ONCE):
        session.add(_row(ps, "SECOND_DEVICE_DETECTED", occurred_at=now))
        logger.info("proctoring.second_device session_id=%s", ps.id)
    await state.remember(ps.id, _PAGE_BEFORE, current_id)
    await state.remember(ps.id, _PAGE, stamp)


async def heartbeat(
    session: AsyncSession,
    ps: ProctoringSession,
    *,
    monitoring: dict[str, bool],
    now: datetime,
    page_id: str | None = None,
) -> HeartbeatOut:
    """A gap over `heartbeat_gap_seconds` is stated in the notes, never the end
    of the conversation: from here a candidate's dead network and this
    platform's own outage look identical. Two pages heartbeating together is a
    second device (`_second_device`)."""
    config = get_config()
    if ps.outcome in ENDED_OUTCOMES:
        return HeartbeatOut(
            status=ps.outcome, server_time=now,
            interval_seconds=config.heartbeat_interval_seconds,
        )
    previous = ps.last_heartbeat_at or ps.started_at or ps.consented_at
    gap_ms = int((now - previous).total_seconds() * _MS_PER_SECOND)
    if gap_ms > config.heartbeat_gap_seconds * _MS_PER_SECOND:
        # `duration_ms` is a 32-bit column, about 24 days.
        session.add(
            _row(ps, "MONITORING_INTERRUPTED", occurred_at=previous,
                 duration_ms=min(gap_ms, _MAX_DURATION_MS))
        )
        logger.info("proctoring.heartbeat_gap session_id=%s gap_ms=%d", ps.id, gap_ms)
    if page_id is not None:
        await _second_device(session, ps, page_id, now, config.heartbeat_gap_seconds)
    # A page back after time away: the gap is judged BEFORE this heartbeat
    # counts as a sign of presence, and kept (section 5, "Lost internet").
    from app.services.assessment_conversation import returns  # noqa: PLC0415 -- the engine reads proctoring

    await returns.mark_if_away(session, ps.conversation_id, now=now)
    ps.last_heartbeat_at = now
    ps.updated_at = now
    down = sorted(name for name, alive in monitoring.items() if alive is False)
    if down and await state.claim_once(ps.id, "heartbeat_integrity_warning"):
        # The server's record that a heartbeat said the page's checks were
        # down, once, so a browser whose events never arrive still leaves a
        # trace in the notes.
        session.add(
            _row(ps, "INTEGRITY_CHECK_WARNING", occurred_at=now,
                 metadata={"components": down, "source": "heartbeat"})
        )
    await session.flush()
    return HeartbeatOut(
        status=ps.outcome, server_time=now,
        interval_seconds=config.heartbeat_interval_seconds,
    )
