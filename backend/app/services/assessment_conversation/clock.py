"""The one 90 minute clock of an interview. The server keeps it.

The clock is DERIVED, never counted: the start plus ninety minutes, plus any
extra time the employer allowed before the start (`extra_time_minutes`, for a
candidate who needs it, even beyond ninety), plus the time the pause record
stopped it (`pauses`, the one pause implementation). A `generation` pause (the
next question is being written) and a permitted `break` stop it: time spent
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

INTERVIEW_MINUTES = 90
#: The most extra time an employer can allow (the database CHECK holds it too).
MAX_EXTRA_MINUTES = 180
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
    #: The whole allowance in seconds: ninety minutes plus any extra time.
    total_seconds: int = INTERVIEW_MINUTES * 60

    @property
    def remaining_seconds(self) -> int:
        return max(0, math.ceil((self.deadline_at - self.now).total_seconds()))

    @property
    def elapsed_seconds(self) -> int:
        """Interview time used so far: the allowance less what is left."""
        return max(0, self.total_seconds - self.remaining_seconds)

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
    started_at: datetime, intervals: Sequence[pauses.Interval], until: datetime | None, extra_minutes: int = 0,
) -> datetime:
    """Ninety running minutes, plus extra time, after the start. A pause that
    began after the time was already over gives nothing back; overlaps count
    once."""
    deadline = started_at + timedelta(minutes=INTERVIEW_MINUTES + max(0, extra_minutes))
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


#: A permitted break or a lost connection (Final Build Document section 4
#: and 5). Written by `returns` when the candidate comes back.
PAUSE_BREAK = pauses.PAUSE_BREAK
#: The pauses that stop the interview clock: the wait for a question and a
#: permitted break, nothing else. A `warning`, `device_loss` or `transcription`
#: row is ignored: a lost microphone only hides the mic button (W-106).
COUNTED: frozenset[str] = frozenset({pauses.PAUSE_GENERATION, PAUSE_BREAK})


def read(
    started_at: datetime, intervals: Sequence[pauses.Interval], now: datetime, *, extra_minutes: int = 0,
) -> Clock:
    intervals = [item for item in intervals if item.reason in COUNTED]
    deadline = _deadline(started_at, intervals, now, extra_minutes)
    running = sorted(
        item.reason for item in intervals if item.open_at(now) and item.start < deadline
    )
    return Clock(
        now=now,
        deadline_at=deadline,
        latest_at=max(deadline, _deadline(started_at, intervals, None, extra_minutes)),
        total_seconds=(INTERVIEW_MINUTES + max(0, extra_minutes)) * 60,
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
    return read(conversation.started_at, intervals, now, extra_minutes=int(conversation.extra_time_minutes or 0))


def store_deadline(
    session: AsyncSession, conversation: AssessmentConversation, clock: Clock
) -> None:
    """Write the deadline down and ask for a sweep at it, when it has moved."""
    grace = timedelta(seconds=get_settings().assessment_submit_grace_seconds)
    if conversation.deadline_at != clock.latest_at:
        conversation.deadline_at = clock.latest_at
        schedule_once_after_commit(session, SWEEP_TASK, clock.latest_at + grace)
