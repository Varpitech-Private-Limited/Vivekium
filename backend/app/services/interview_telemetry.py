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
The backend runs on ECS Fargate, whose awslogs driver ships stdout straight to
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

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

__all__ = [
    "EndEvent",
    "TurnEvent",
    "record_end",
    "record_turn",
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
