"""The one 60 minute clock of an interview. The server keeps it.

The clock is DERIVED, never counted: the start plus sixty minutes plus the time
the pause record stopped it (`pauses`, the one pause implementation). Only a
`generation` pause (the next question is being written) stops it: time spent
waiting for a question is not interview time. A `warning` pause (a proctoring
warning is on screen) is recorded and never stops it. There is no clock per
question.

`assessment_conversations.deadline_at` is that answer written down for the
sweep, with a pause still open counted to the moment it can last run to, so a
sweep at `deadline_at` never closes an interview early.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.assessment import AssessmentConversation
from app.services.assessment_conversation import pauses
from app.workers.schedule import schedule_once_after_commit

INTERVIEW_MINUTES = 60
#: The sweep that closes an interview whose time is over, browser or no browser.
SWEEP_TASK = "pickready.reconcile_interviews"


@dataclass(frozen=True)
class Clock:
    """`deadline_at` counts a running pause up to now, so what is left stands
    still while the pause runs. `latest_at` counts it to its cap."""

    now: datetime
    deadline_at: datetime
    latest_at: datetime
    paused: bool
    pause_reason: str | None

    @property
    def remaining_seconds(self) -> int:
        return max(0, math.ceil((self.deadline_at - self.now).total_seconds()))

    @property
    def time_is_up(self) -> bool:
        return not self.paused and self.now >= self.deadline_at

    @property
    def expired(self) -> bool:
        """Past the deadline and the grace an answer sent in time may need to
        arrive. Never while paused."""
        grace = timedelta(seconds=get_settings().assessment_submit_grace_seconds)
        return not self.paused and self.now > self.deadline_at + grace


def _deadline(
    started_at: datetime, intervals: Sequence[pauses.Interval], until: datetime | None
) -> datetime:
    """Sixty running minutes after the start. A pause that began after the
    time was already over gives nothing back; overlaps count once."""
    deadline = started_at + timedelta(minutes=INTERVIEW_MINUTES)
    cursor = started_at
    for interval in sorted(intervals, key=lambda item: item.start):
        start = max(interval.start, cursor)
        if start >= deadline:
            break
        ends = [moment for moment in (interval.end, until) if moment is not None]
        end = min(ends) if ends else start
        if end > start:
            deadline += end - start
            cursor = end
    return deadline


#: The pauses that stop the interview clock: the wait for a question, nothing
#: else. A `warning`, `device_loss` or `transcription` row is ignored: a lost
#: microphone only hides the mic button (W-106).
COUNTED: frozenset[str] = frozenset({pauses.PAUSE_GENERATION})


def read(started_at: datetime, intervals: Sequence[pauses.Interval], now: datetime) -> Clock:
    intervals = [item for item in intervals if item.reason in COUNTED]
    deadline = _deadline(started_at, intervals, now)
    running = sorted(
        item.reason for item in intervals if item.open_at(now) and item.start < deadline
    )
    return Clock(
        now=now,
        deadline_at=deadline,
        latest_at=max(deadline, _deadline(started_at, intervals, None)),
        paused=bool(running),
        # A generation wait is the one the screen explains, so it is named first.
        pause_reason=(
            pauses.PAUSE_GENERATION if pauses.PAUSE_GENERATION in running
            else (running[0] if running else None)
        ),
    )


async def for_conversation(
    session: AsyncSession, conversation: AssessmentConversation, *, now: datetime
) -> Clock:
    if conversation.started_at is None:
        raise ValueError(f"interview {conversation.id} has not started, so it has no clock")
    intervals = await pauses.pauses_for_turn(session, conversation.id, since=conversation.started_at)
    return read(conversation.started_at, intervals, now)


def store_deadline(
    session: AsyncSession, conversation: AssessmentConversation, clock: Clock
) -> None:
    """Write the deadline down and ask for a sweep at it, when it has moved."""
    grace = timedelta(seconds=get_settings().assessment_submit_grace_seconds)
    if conversation.deadline_at != clock.latest_at:
        conversation.deadline_at = clock.latest_at
        schedule_once_after_commit(session, SWEEP_TASK, clock.latest_at + grace)
