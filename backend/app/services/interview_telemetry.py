"""Operator telemetry of the assessment conversation, as structured logs.

WHY A LOG LINE AND NOT A METRICS CLIENT
---------------------------------------
The backend runs on AWS Lambda, which ships stdout straight to CloudWatch
Logs. A structured `key=value` line IS the metric: it is queryable, already
retained, and needs no client or endpoint on the live request path of a
candidate mid-assessment.

THE LINES ARE OPERATOR DATA AND MUST NEVER REACH A CLIENT
---------------------------------------------------------
They carry counts and durations. They go to the log and nowhere else: never
into an API response, a response schema or a page. NEVER logged, under any
setting: answer text, question text, candidate name, candidate email.

IT MUST NEVER RAISE, AND NOT SILENTLY
-------------------------------------
Telemetry that can break the request it observes is worse than no telemetry.
A failed emitter writes `interview_telemetry.emit_failed` at WARNING with the
emitter and the exception CLASS, never the message: the message of an
exception raised while formatting a field can quote that field.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.models.assessment import AssessmentConversation

logger = logging.getLogger(__name__)

__all__ = [
    "AssistSignals",
    "record_assist",
    "record_voice_failure",
    "reference_similarity",
]

#: Longest a single logged value may be. A label, a key and a domain are all
#: short by construction, so anything longer is a caller mistake -- most
#: plausibly answer text arriving where a label was expected. Truncating bounds
#: the blast radius of that mistake to 64 characters instead of leaking a
#: paragraph of a candidate's answer into the log.
_MAX_VALUE_CHARS = 64


def _emit_failed(emitter: str, exc: BaseException) -> None:
    """The one record of a telemetry emitter that could not emit.

    The exception CLASS only: see the module docstring for why the message is
    never logged here.
    """
    logger.warning(
        "interview_telemetry.emit_failed emitter=%s err=%s",
        emitter,
        type(exc).__name__,
    )


def _scrub(value: Any) -> str:
    """One log-safe token: no whitespace, bounded length, never None.

    Whitespace is collapsed because the line is `key=value` and a value with a
    space in it silently breaks every query written against it -- the field
    after it reads as part of this one.
    """
    text = "unknown" if value is None else str(value)
    text = "_".join(text.split()) or "unknown"
    if len(text) > _MAX_VALUE_CHARS:
        text = text[:_MAX_VALUE_CHARS]
    return text


# ── Assisted-answer signals (setting ASSIST_SIGNALS; lane L4) ───────────────
#
# Internal telemetry ONLY. These lines never change a grade, are stored nowhere
# a grader, a report or a response reads, and are shown to nobody. They are
# signals for an operator studying the product, never a verdict: there is no
# "AI-written answer" judgement anywhere, and none may be built from them.

#: Words shorter than this are left out of the reference similarity.
_SIMILAR_MIN_CHARS = 4
#: The store key of one interview's times to first word, and how long it lives.
_ASSIST_KEY = "interview:assist:first_word:{conversation_id}"
_ASSIST_TTL_SECONDS = 7 * 24 * 3600


@dataclass(frozen=True)
class AssistSignals:
    """One answer's signals. Numbers for the log, never for a client."""

    conversation_id: str
    position: int
    #: Milliseconds from focusing the field to the first key, typed only.
    first_word_ms: int | None
    #: Variance of `first_word_ms` across this interview's typed answers so far.
    first_word_variance: float | None
    #: Blocked paste, drop and clipboard attempts on the field.
    pastes: int
    #: Word overlap (Jaccard) of the answer with the rubric's
    #: `what_good_looks_like`, 0 to 1.
    reference_similarity: float | None


def reference_similarity(answer: str, reference: str) -> float | None:
    """Jaccard overlap of the longer words of two texts, or None when the
    reference has none."""
    def words(text: str) -> set[str]:
        return {w for w in "".join(c if c.isalnum() else " " for c in text.casefold()).split()
                if len(w) >= _SIMILAR_MIN_CHARS}

    ref, said = words(reference), words(answer)
    return round(len(ref & said) / len(ref | said), 3) if ref else None


async def record_assist(
    *, conversation_id: Any, position: int, behaviour: Any, answer: str, rubric: Any,
) -> AssistSignals | None:
    """Compute and log one answer's signals; never raises. Reads nothing a
    grade reads and writes only the store key above and the log line."""
    from statistics import pvariance

    from app.core import kv

    try:
        offsets = list(getattr(behaviour, "keydown_offsets_ms", None) or [])
        first = int(offsets[0]) if offsets else None
        pastes = int(getattr(behaviour, "blocked_action_count", 0) or 0)
        good = (rubric or {}).get("what_good_looks_like") if isinstance(rubric, dict) else None
        similar = reference_similarity(answer, good) if isinstance(good, str) else None
        variance: float | None = None
        if first is not None:
            key = _ASSIST_KEY.format(conversation_id=conversation_id)
            try:
                seen = [*json.loads(await kv.get(key) or "[]"), first]
                await kv.set(key, json.dumps(seen[-100:]), _ASSIST_TTL_SECONDS)
                variance = round(pvariance(seen), 1) if len(seen) > 1 else None
            except (kv.KvUnavailable, ValueError) as exc:
                _emit_failed("assist_variance", exc)
        signals = AssistSignals(str(conversation_id), int(position), first, variance, pastes, similar)
        logger.info(
            "interview_telemetry.assist conversation_id=%s position=%s first_word_ms=%s "
            "first_word_variance=%s pastes=%s reference_similarity=%s",
            _scrub(signals.conversation_id), _scrub(signals.position), _scrub(signals.first_word_ms),
            _scrub(signals.first_word_variance), _scrub(signals.pastes), _scrub(signals.reference_similarity),
        )
        return signals
    except Exception as exc:  # noqa: BLE001 -- an observer never breaks the answer it observes
        _emit_failed("assist", exc)
        return None


#: Voice failures kept for one application. Past it the page is answered the
#: same and nothing more is stored: the count per browser is already told.
MAX_VOICE_FAILURES = 20


async def record_voice_failure(
    session: AsyncSession, conversation: AssessmentConversation, *,
    candidate_id: uuid.UUID, code: str, browser: str,
) -> None:
    """The browser's speech service failed for this candidate: one
    `telemetry_events` row and one line, so the owner can count failures per
    browser and code (docs/operations/ASSESSMENT_RUNBOOK.md)."""
    from sqlalchemy import func, select  # noqa: PLC0415 -- the log emitters need no database

    from app.models.telemetry import TelemetryEvent  # noqa: PLC0415
    from app.services import telemetry_events  # noqa: PLC0415

    kept = (await session.execute(
        select(func.count()).select_from(TelemetryEvent).where(
            TelemetryEvent.tenant_id == conversation.tenant_id,
            TelemetryEvent.event_code == telemetry_events.EV_VOICE_FAILURE,
            TelemetryEvent.job_candidate_link_id == conversation.job_candidate_link_id,
        )
    )).scalar_one()
    if kept >= MAX_VOICE_FAILURES:
        return
    logger.warning(
        "interview.voice_failed conversation_id=%s browser=%s code=%s", conversation.id, browser, code,
    )
    await telemetry_events.emit(
        session, tenant_id=conversation.tenant_id, event_code=telemetry_events.EV_VOICE_FAILURE,
        job_id=conversation.job_id, candidate_id=candidate_id,
        job_candidate_link_id=conversation.job_candidate_link_id,
        payload={"conversation_id": str(conversation.id), "code": code, "browser": browser},
    )
