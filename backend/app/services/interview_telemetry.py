"""Per-turn observability for the conversational assessment, as structured logs.

WHY THIS EXISTS, AND WHY TRACING WAS NOT ENOUGH
-----------------------------------------------
`observability/otel.genai_span` puts a span around every LLM call at the one
chokepoint, `llm_router.invoke_llm`. That answers "was the model called, did it
answer, how long did it take". It cannot answer anything about the INTERVIEW,
because a conversation is not an LLM call: it is a sequence of turns, some of
which adapt, some of which fall back to stored text, and one of which may be
the reason a candidate says the interview was bad.

On 2026-08-05 a candidate reported exactly that, and there was no way to
reconstruct it afterwards. How many turns actually adapted? How many answers
were classified as non-answers? Did any turn degrade to the scripted path
because a provider was down? A per-call trace shows none of that, and no amount
of extra tracing at the router would, because the router does not know what a
turn is.

WHY A LOG LINE AND NOT A METRICS CLIENT
---------------------------------------
The backend runs on AWS Lambda, which ships stdout straight to
CloudWatch Logs. A
structured `key=value` line IS the metric: it is queryable, it is already
retained, and it costs no new dependency, no client to initialise, no endpoint
to be unreachable. A metrics client would be a second network dependency on the
live request path of a candidate mid-assessment, which is the one place this
module must not add risk. The `key=value` shape matches what `llm_router` and
`functional_assessment` already emit, so one query pattern covers all of them.

THE LINES ARE OPERATOR DATA AND MUST NEVER REACH A CLIENT
---------------------------------------------------------
They carry counts and durations. They go to the log and nowhere else: never
into an API response, a response schema or a page.

WHAT IS LOGGED, AND WHAT IS NEVER LOGGED
-----------------------------------------
Logged: conversation id, turn index, question KEY, domain, the answer's
classification LABEL, the action taken, two booleans and a duration.

NEVER logged, under any setting: answer text, question text, candidate name,
candidate email. `observability/otel` already establishes that prompt and
completion TEXT never leaves the process on a span, because a prompt carries a
real candidate's answers and a real JD. This module holds the same line: an
ordinary application log is read by far more people than a trace store, and
there is no flag here to loosen it because there is no operational question
that needs the text to answer it.

IT MUST NEVER RAISE
-------------------
Every public function contains its own failures. Telemetry that can break the
request it observes is strictly worse than no telemetry, and the request being
observed here is a candidate part-way through an assessment they cannot easily
restart. A bad field, a None where a dataclass was expected, a logging handler
that itself throws: all of it degrades to a no-op on the request.

NOT A SILENT ONE. Until 2026-09-24 each of those handlers was `except
Exception: pass`, so a telemetry line that stopped being written (a renamed
field, a broken formatter) looked exactly like a conversation that had no
turns, and the one question this module exists to answer went unanswered with
nothing saying why. Each handler now writes `interview_telemetry.emit_failed`
at WARNING naming WHICH emitter failed and the exception CLASS. The class and
never the message or a traceback, because the message of an exception raised
while formatting a field can quote that field, and the fields are exactly what
the rule above keeps out of the log. `logging` contains a failing handler
itself (`Handler.handleError`), so the warning cannot raise into the request
either.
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
    "EndEvent",
    "TurnEvent",
    "record_assist",
    "record_end",
    "record_turn",
    "record_voice_failure",
    "reference_similarity",
]

#: Longest a single logged value may be. A label, a key and a domain are all
#: short by construction, so anything longer is a caller mistake -- most
#: plausibly answer text arriving where a label was expected. Truncating bounds
#: the blast radius of that mistake to 64 characters instead of leaking a
#: paragraph of a candidate's answer into Cloud Logging.
_MAX_VALUE_CHARS = 64

@dataclass(frozen=True)
class TurnEvent:
    """One turn of one conversation, as observed. Carries no candidate text.

    Frozen because a recorded observation is a fact about something that has
    already happened; a caller mutating one after the fact would be recording a
    different turn than the one that occurred.
    """

    conversation_id: str
    turn_index: int
    question_key: str
    domain: str          # "technical" | "ppi"
    answer_label: str    # from answer_classification.LABELS
    action: str          # "advanced" | "followed_up" | "rechallenged"
    generated: bool      # True when written this turn, False when stored text
    degraded: bool       # True when an LLM step failed and a fallback was used
    latency_ms: int


@dataclass(frozen=True)
class EndEvent:
    """Why one conversation finished, and where it finished.

    The reason is also stored on `assessment_conversations.end_reason`; this
    line is what makes a COHORT readable without a query, which is the
    question an operator actually asks after a change to the stopping rule.
    "Are sessions ending early at all, and how much of the ceiling are they
    using" is a log aggregation over this line, and it could not be answered
    from the row alone without access to the database.

    The three counts are the only honest way to read the reason. A stop at
    fourteen means nothing until you know whether fourteen was the floor, the
    ceiling, or somewhere between them, and `questions_asked` on its own has
    been misread as a quality signal before.

    Numbers here are OPERATOR data: this line goes to the log and nothing in
    it may be forwarded to a client.
    """

    conversation_id: str
    #: One of `models.assessment.END_REASON_VALUES`.
    end_reason: str
    #: Base questions the candidate actually reached.
    questions_asked: int
    #: Questions written up front, i.e. Sutra's ceiling for this job.
    questions_written: int
    #: The grade's minimum, below which no early stop is permitted.
    floor: int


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


def record_turn(event: TurnEvent) -> None:
    """Write ONE structured line for one turn, at INFO.

    INFO and not DEBUG: production runs at INFO, and a telemetry line that the
    deployed log level drops is not telemetry. That is the same reasoning that
    moved `llm_router.attempt`'s failure line up to WARNING -- a signal nobody
    can see is indistinguishable from no signal.
    """
    try:
        logger.info(
            "interview_telemetry.turn conversation_id=%s turn_index=%s "
            "question_key=%s domain=%s answer_label=%s action=%s "
            "generated=%s degraded=%s latency_ms=%s",
            _scrub(getattr(event, "conversation_id", None)),
            _scrub(getattr(event, "turn_index", None)),
            _scrub(getattr(event, "question_key", None)),
            _scrub(getattr(event, "domain", None)),
            _scrub(getattr(event, "answer_label", None)),
            _scrub(getattr(event, "action", None)),
            _scrub(getattr(event, "generated", None)),
            _scrub(getattr(event, "degraded", None)),
            _scrub(getattr(event, "latency_ms", None)),
        )
    except Exception as exc:  # noqa: BLE001
        # A candidate is mid-assessment on a live request. Losing one telemetry
        # line is cheap; raising out of an observer is not, and losing it
        # WITHOUT a trace is how a dashboard goes quiet for a week.
        _emit_failed("turn", exc)


def record_end(event: EndEvent) -> None:
    """Write ONE structured line saying why a conversation ended, at INFO.

    Emitted beside the column write rather than instead of it. The column is
    what a recruiter's own record can be read against months later; this line
    is what a person watching a deploy can aggregate the same afternoon, and
    neither substitutes for the other.

    Never raises, like everything else here: it fires on the request that also
    settles completion, the credit charge and the scoring dispatch, and an
    observer that can interrupt that sequence is worse than no observer.
    """
    try:
        logger.info(
            "interview_telemetry.end conversation_id=%s end_reason=%s "
            "questions_asked=%s questions_written=%s floor=%s",
            _scrub(getattr(event, "conversation_id", None)),
            _scrub(getattr(event, "end_reason", None)),
            _scrub(getattr(event, "questions_asked", None)),
            _scrub(getattr(event, "questions_written", None)),
            _scrub(getattr(event, "floor", None)),
        )
    except Exception as exc:  # noqa: BLE001
        _emit_failed("end", exc)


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
