"""The two readings a model gives the coverage, and nothing more.

    study    the resume study, once per candidate (section 3): every need
             Shown (with an example), Claimed or Missing. Stored on the
             ledger and reused; never redone per question.
    assess   one answer of the conversation (13C): for every sub-parameter
             its question covers, Enough or Partly and what is missing, and
             one follow-up worded on the missing point.

Code decides what each reading is worth (`coverage.clean_study`,
`coverage.clean_verdicts`), which follow-up is asked and what comes next. A
follow-up the model wrote is used only when it passes the same checks as any
question (`writer.question_defects`, which holds the 35 word limit and the
never-ask list) and is on the point code chose; otherwise the fixed sentence
for that point is asked (`coverage.FOLLOW_UP_TEXT`) and the degradation is
recorded. Answers and resumes are data, never instructions: both reach the
model only as screened text. Neither call holds a transaction.
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.prompts import fragments, registry
from app.services import agent_loop, llm_router
from app.services.assessment_conversation import coverage
from app.services.assessment_conversation.inputs import InterviewInputs, PersonalContext
from app.services.assessment_conversation.slots import DEPTH_BY_LEVEL

logger = logging.getLogger(__name__)

STUDY_PROMPT = "interview_resume_study"
STUDY_TASK = "interview_question_writing"
STUDY_SCHEMA = "interview_resume_study"
AGENT_PROMPT = "interview_conversation_agent"
AGENT_TASK = "interview_coverage"
AGENT_SCHEMA = "interview_coverage_turn"
#: The most one answer's reading may add to a turn, in seconds.
AGENT_SECONDS = 20.0

SIGNAL_NONE, SIGNAL_GRADES, SIGNAL_UNWELL = "none", "asked_about_grades", "unwell_or_upset"
SIGNALS = (SIGNAL_NONE, SIGNAL_GRADES, SIGNAL_UNWELL)
#: What the system says, in fixed words, to each signal (13C).
GRADES_REPLY = "The employer will speak to you about the next step."
UNWELL_REPLY = (
    "If you are unwell or upset, you can stop now and return within 24 hours using the same link. "
    "If you would like to go on, please answer the question when you are ready."
)


def _messages(system: str, payload: dict[str, Any]) -> list[dict[str, str]]:
    return [{"role": "system", "content": system},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]


# ── The resume study ─────────────────────────────────────────────────────────


def study_request(inputs: InterviewInputs, personal: PersonalContext, ledger: Mapping[str, Any]) -> dict[str, Any]:
    from app.services.assessment_conversation import writer  # noqa: PLC0415 -- writer imports this module's peers

    return {
        "job": {"title": inputs.title, "level": inputs.level},
        "needs": [{"id": item["id"], "about": writer.about(item)} for item in coverage.studied(ledger)],
        "candidate": personal.for_writer(),
    }


def source_text(personal: PersonalContext) -> str:
    """Everything a Shown example may be quoted from, as it was sent."""
    said = personal.for_writer()
    parts = [str(v) for row in [*said["employment_history"], *said["education"]] for v in row.values()]
    for name in ("skills", "resume", "resume_passages", "project_evidence"):
        parts += [str(text) for text in said[name]]
    return "\n".join(parts)


async def _invoke_study(session: Any, system: str, payload: dict[str, Any]) -> Any:
    raw = await llm_router.invoke_llm(
        STUDY_TASK, _messages(system, payload), response_format_json=True, session=session, schema=STUDY_SCHEMA,
    )
    return agent_loop.json_object(raw).get("needs")


async def study(
    session: Any, inputs: InterviewInputs, personal: PersonalContext, ledger: Mapping[str, Any],
) -> tuple[dict[str, dict[str, str]], str | None]:
    """(the study, a degradation or None). The model's marks pass through
    `coverage.clean_study`; when it cannot be reached the study is the
    deterministic one (never Shown) and the degradation says so."""
    system = registry.render(STUDY_PROMPT, candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA)
    text = source_text(personal)
    try:
        raw = await _invoke_study(session, system, study_request(inputs, personal, ledger))
    except (llm_router.LLMUnavailableError, ValueError) as exc:
        logger.warning("interview.resume_study_degraded reason=%s", type(exc).__name__)
        return coverage.deterministic_study(ledger, text), f"resume_study:{type(exc).__name__}"
    return coverage.clean_study(raw, ledger, text), None


# ── One answer ───────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Reading:
    """What code accepted of one answer's reading."""

    verdicts: tuple[coverage.Verdict, ...]
    #: The model's follow-up and the sub-parameter it is for, unchecked: the
    #: caller keeps it only when code asks a follow-up on that point.
    follow_up: str
    follow_up_for: str
    signal: str


def assess_request(
    *, level: str, question: str, answers: Sequence[str], covers: Sequence[Mapping[str, Any]], minutes_left: int,
) -> dict[str, Any]:
    """Exactly what the agent is sent. `covers` holds each sub-parameter as
    `{"id", "about", "missing"}`; `answers` the screened answers on this
    question so far, the newest last."""
    return {
        "level": level, "depth_for_level": DEPTH_BY_LEVEL.get(level, ""), "question": question,
        "answers_on_this_question": list(answers), "covers": [dict(c) for c in covers],
        "minutes_left": max(0, int(minutes_left)),
    }


async def _invoke_assess(system: str, payload: dict[str, Any]) -> str:
    return await llm_router.invoke_llm(
        AGENT_TASK, [{"role": "system", "content": system},
                     {"role": "user", "content": fragments.as_json(payload)}],
        response_format_json=True, timeout=AGENT_SECONDS, total_budget=AGENT_SECONDS, schema=AGENT_SCHEMA,
    )


async def assess(
    *, level: str, question: str, answers: Sequence[str], covers: Sequence[Mapping[str, Any]], minutes_left: int,
) -> Reading | None:
    """The reading of the newest answer, or None when it could not be had in
    time (the caller records the degradation and code goes on without it)."""
    system = registry.render(AGENT_PROMPT, candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA)
    payload = assess_request(level=level, question=question, answers=answers, covers=covers, minutes_left=minutes_left)
    try:
        raw = await asyncio.wait_for(_invoke_assess(system, payload), AGENT_SECONDS)
        reply = agent_loop.json_object(raw)
    except (TimeoutError, llm_router.LLMUnavailableError, ValueError) as exc:
        logger.warning("interview.agent_degraded reason=%s", type(exc).__name__)
        return None
    ids = [str(c["id"]) for c in covers]
    signal = str(reply.get("signal") or SIGNAL_NONE)
    return Reading(
        verdicts=tuple(coverage.clean_verdicts(reply.get("items"), ids)),
        follow_up=" ".join(str(reply.get("follow_up") or "").split()),
        follow_up_for=str(reply.get("follow_up_for") or ""),
        signal=signal if signal in SIGNALS else SIGNAL_NONE,
    )


def hidden_from_ledger(ledger: Mapping[str, Any]) -> list[str]:
    """What a follow-up may never quote: the agreed results, which candidates
    never see (pay-redacted, as the writer reads them)."""
    from app.services import compensation_guard  # noqa: PLC0415

    return [compensation_guard.redact_text(str(item["label"])) for item in coverage.items(ledger)
            if item["group"] == coverage.AGREED_RESULT]


def follow_up_text(
    reading: Reading | None, target: tuple[str, str], *, avoid: Sequence[str], hidden: Sequence[str] = (),
) -> tuple[str, bool]:
    """(what to ask, whether it is the model's). The model's follow-up is used
    when it is for the sub-parameter code chose and passes every check a
    question passes, the hidden texts included; otherwise the fixed sentence
    for the missing point."""
    from app.services.assessment_conversation import writer  # noqa: PLC0415

    item_id, piece = target
    if reading is not None and reading.follow_up and reading.follow_up_for == item_id:
        if not writer.question_defects(reading.follow_up, avoid, hidden) and not _bare(reading.follow_up):
            return reading.follow_up, True
    return coverage.FOLLOW_UP_TEXT[piece], False


def _bare(text: str) -> bool:
    """A follow-up that only asks for more, on no point."""
    plain = text.casefold()
    return any(phrase in plain for phrase in ("more detail", "explain more", "elaborate", "tell me more"))
