"""Whether a whole answer appeared at once, read from the answer field's
timings at submission (build document section 5, owner 2026-12-28).

WHAT ARRIVES, AND WHAT IS KEPT
------------------------------
The browser sends TIMINGS: the millisecond offset of every keydown and of
every backspace. It never sends a character; the answer is stored by the
assessment module. This module reduces the offsets to a few aggregates, writes
them into the one note it may record, and drops the offsets. The raw list is
never persisted, so there is nothing to reconstruct a typing rhythm from.

ONE NOTE, AND FAST TYPING IS FINE
---------------------------------
"Note only facts ... a whole answer appearing at once ... Fast typing is fine."
So there is one note, `WHOLE_ANSWER_AT_ONCE`, recorded at most once per answer,
when either of two plain facts holds:

    text without typing   the answer is longer than `low_ratio_min_length`
                          and the keys typed account for less than
                          `low_ratio_threshold` of it: the text arrived
                          without being typed
    all at once after a   no keystroke for `quick_answer_gap_seconds`, then at
    long gap              least `quick_answer_min_chars` typed within
                          `quick_answer_max_seconds`

How fast someone types, how steadily, and how they move the pointer are not
noted. The note never changes a grade and never ends the conversation.

A SPOKEN ANSWER IS NEVER JUDGED AS TYPING. The turn engine does not hand a
dictated answer's timings to this module (`turns._submit_text`).

THE KEYSTROKE LIST INCLUDES THE BACKSPACES. `keydown_offsets_ms` is every
key the field saw and `backspace_offsets_ms` is the subset that deleted, so
"characters typed" is the difference.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation
from app.models.proctoring import ProctoringEvent, ProctoringSession
from app.schemas.assessments import AnswerBehaviourIn
from app.services.proctoring import catalog
from app.services.proctoring.config import ProctoringConfig, get_config

logger = logging.getLogger(__name__)

__all__ = [
    "AnswerSummary",
    "summarise",
    "evaluate",
    "record_answer_behaviour",
]

_MS_PER_SECOND = 1000


@dataclass(frozen=True)
class AnswerSummary:
    """The aggregates one answer reduces to. Numbers, internal, never shown."""

    keystrokes: int
    corrections: int
    typed_chars: int
    final_length: int
    #: Characters typed divided by the final answer length; None when there is
    #: nothing to divide.
    typed_ratio: float | None
    #: The longest stretch with no keystroke, counting the wait from the field
    #: being focused to the first key.
    longest_gap_ms: int
    #: Characters typed after that stretch, and how long typing them took.
    typed_after_gap: int
    after_gap_ms: int


def _after_longest_gap(offsets: list[int], backspaces: list[int]) -> tuple[int, int, int]:
    """(longest gap, characters typed after it, time spent typing them). The
    wait before the first key counts as a gap: offsets start at the field's
    first focus."""
    if not offsets:
        return 0, 0, 0
    best_gap, start = offsets[0], 0
    for index in range(1, len(offsets)):
        gap = offsets[index] - offsets[index - 1]
        if gap > best_gap:
            best_gap, start = gap, index
    tail = offsets[start:]
    corrections = sum(1 for b in backspaces if b >= tail[0])
    return best_gap, max(0, len(tail) - corrections), tail[-1] - tail[0]




def summarise(behaviour: AnswerBehaviourIn, final_length: int) -> AnswerSummary:
    """Reduce one answer's timings to aggregates. Pure."""
    offsets = sorted(int(v) for v in behaviour.keydown_offsets_ms)
    backspaces = sorted(int(v) for v in behaviour.backspace_offsets_ms)
    typed_chars = max(0, len(offsets) - len(backspaces))
    final_length = max(0, int(final_length))
    gap_ms, typed_after, after_ms = _after_longest_gap(offsets, backspaces)
    return AnswerSummary(
        keystrokes=len(offsets),
        corrections=len(backspaces),
        typed_chars=typed_chars,
        final_length=final_length,
        typed_ratio=(typed_chars / final_length) if final_length > 0 else None,
        longest_gap_ms=gap_ms,
        typed_after_gap=typed_after,
        after_gap_ms=after_ms,
    )


def evaluate(summary: AnswerSummary, config: ProctoringConfig) -> dict[str, Any] | None:
    """The aggregates of a `WHOLE_ANSWER_AT_ONCE` note, or None. Pure."""
    rules: list[str] = []
    if (
        summary.final_length > config.low_ratio_min_length
        and summary.typed_ratio is not None
        and summary.typed_ratio < config.low_ratio_threshold
    ):
        rules.append("text_without_typing")
    if (
        summary.longest_gap_ms >= config.quick_answer_gap_seconds * _MS_PER_SECOND
        and summary.typed_after_gap >= config.quick_answer_min_chars
        and summary.after_gap_ms <= config.quick_answer_max_seconds * _MS_PER_SECOND
    ):
        rules.append("all_at_once_after_gap")
    if not rules:
        return None
    return {
        "rules": rules,
        "typed_chars": summary.typed_chars,
        "final_length": summary.final_length,
        "gap_seconds": round(summary.longest_gap_ms / _MS_PER_SECOND),
    }


async def record_answer_behaviour(
    session: AsyncSession,
    proctoring_session: ProctoringSession,
    conversation: AssessmentConversation,
    question_id: uuid.UUID | None,
    behaviour: AnswerBehaviourIn,
    final_length: int,
) -> bool:
    """Note a whole answer that appeared at once. True when one was noted."""
    found = evaluate(summarise(behaviour, final_length), get_config())
    if found is None:
        return False
    now = datetime.now(timezone.utc)
    session.add(
        ProctoringEvent(
            tenant_id=proctoring_session.tenant_id,
            proctoring_session_id=proctoring_session.id,
            event_type="WHOLE_ANSWER_AT_ONCE",
            occurred_at=now,
            path=catalog.PATH_NOTED,
            warning_issued=False,
            question_id=question_id,
            metadata_json={**found, "conversation_id": str(conversation.id)},
        )
    )
    proctoring_session.updated_at = now
    await session.flush()
    logger.info(
        "proctoring.whole_answer session_id=%s question_id=%s rules=%s",
        proctoring_session.id, question_id, ",".join(found["rules"]),
    )
    return True
