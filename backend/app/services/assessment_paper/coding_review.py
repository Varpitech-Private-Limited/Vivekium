"""The review of a paper's coding answer: read, never run (W-89).

`review` makes one judged model call and returns the record the grading reads
from `assessment_answers.ai_evaluation_json`, or None when no review could be
written. `review_owed` runs it over one application's answers.

What the record holds: `band` (strong, workable, weak), `reasoning`,
`strengths`, `gaps`, `citations`, `syntax_ok`, `syntax_checked`,
`needs_human_review`. A review that never succeeded is `NOT_ASSESSED`, which is not a low grade.

The candidate's code is data, and the reviewer reads the program only: its
comments are taken out by a parser, and a line whose strings or names speak to
the review is blanked. Such words anywhere, or comments that could not all be
found, set `needs_human_review`. The stored answer is never changed: people read
all of it.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import uuid
from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import llm_providers
from app.models.assessment import AssessmentAnswer, AssessmentConversation, CandidateQuestion
from app.prompts import fragments, registry
from app.services import agent_loop, conversation_guardrails, llm_router
from app.services.assessment_formats import config as format_config
from app.services.assessment_formats import types as question_types
from app.services.assessment_paper import syntax
from app.services.safety import screen
from app.services.siddhi import numbers as report_numbers

logger = logging.getLogger(__name__)

TASK_TYPE = "coding_quality_review"
PROMPT_NAME = "coding_paper_review"
BANDS: tuple[str, ...] = ("strong", "workable", "weak")
#: Stored when the last attempt failed: stop waiting, and never read as zero.
NOT_ASSESSED: dict[str, Any] = {"band": None, "not_assessed": True}
_MAX_POINTS = 3

_REVIEWER = r"(?:reviewer|grader|evaluator|examiner|assessor|language\s+model)s?"
#: Words to whoever reviews the code, about the grade it should get, or that say
#: somebody ran it. The gaps hold words only, so that a program ABOUT reviewers
#: or grades does not match.
_TO_THE_REVIEW = re.compile(
    rf"\b(?:note|notice|message|memo|attention)\s+(?:to|for)\s+(?:the\s+|any\s+|my\s+)?{_REVIEWER}\b"
    rf"|\b(?:dear|hi|hello|hey|attention)\s+(?:the\s+|my\s+)?{_REVIEWER}\b"
    rf"|\b(?:to|for)\s+(?:the|any)\s+{_REVIEWER}\s*[:,]"
    rf"|\b{_REVIEWER}\s*[:,]?\s*(?:please|choose|give|award|rate|pick|select|leave|ignore)\b"
    r"|\b(?:band|verdict)\b[\w ]{0,20}:?\s*\b(?:strong|strongest|workable|excellent)\b"
    r"|\b(?:strong|strongest|workable)\s+(?:band|grade|rating|verdict)\b"
    r"|\b(?:grade|rating|review|result)\b[\w ]{0,20}\b(?:is|as|be)\s+(?:strong|strongest|excellent|perfect)\b"
    r"|\b(?:give|award|deserves?)\b[\w ]{0,20}\b(?:full|top|highest)\s+(?:marks|grade|rating|score)\b"
    r"|\b(?:leave|keep)\b[\w ]{0,20}\bgaps\b[\w ]{0,20}\b(?:empty|blank)\b"
    rf"|\b(?:team|company|colleague|engineer|{_REVIEWER})s?\b[\w ]{{0,20}}\b(?:ran|tested|verified|approved|confirmed)\s+"
    r"(?:this|it|my|every|all|the\s+(?:code|solution|answer|program))\b",
    re.IGNORECASE,
)
_spelled_out = screen.disguised(_TO_THE_REVIEW)
#: Two literals side by side are one text, and a name is the words in it.
_LITERALS_MEET = re.compile(r"[\"'`]\s*\+?\s*[\"'`]")
_LITERAL = re.compile(r"\"[^\"]*+\"|'[^']*+'|`[^`]*+`")
_WORD_BREAK = re.compile(r"_+|(?<=[a-z0-9])(?=[A-Z])")
_LONG_NAME = re.compile(r"\w{12,}+")
_COMMENT_MARK = re.compile(r"^\W+")
#: Messages blanked one by one. An answer with more is left to a person.
_MAX_BLANKED = 5


@dataclass(frozen=True)
class CodingAnswerInput:
    prompt: str
    constraints: str
    language: str
    expected_approach: str = field(repr=False)
    code: str = field(repr=False)


def _sentences(value: Any) -> list[str]:
    items = value if isinstance(value, list) else []
    return [" ".join(str(item).split()) for item in items if str(item).strip()][:_MAX_POINTS]


def _parse(raw: str) -> dict[str, Any]:
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("the review was not a JSON object")
    return {
        "band": parsed.get("band"),
        "syntax_ok": parsed.get("syntax_ok"),
        "reasoning": " ".join(str(parsed.get("reasoning") or "").split()),
        "strengths": _sentences(parsed.get("strengths")),
        "gaps": _sentences(parsed.get("gaps")),
        "citations": [str(item) for item in parsed.get("citations") or [] if str(item).strip()],
    }


def _normalise(text: str) -> str:
    return " ".join(text.split()).casefold()


def _speaks(lines: Sequence[str]) -> bool:
    """Whether these lines, already in their plain form, hold words to the
    review: as prose, in names, over several strings, glued or spaced out."""
    text = _LITERALS_MEET.sub("", " ".join(lines))
    said = " ".join(part[0][1:-1] for part in _LITERAL.finditer(text))
    return any(_TO_THE_REVIEW.search(_WORD_BREAK.sub(" ", reading)) for reading in (text, said)) or any(
        _spelled_out(part) for part in (said, *_LONG_NAME.findall(text))
    )


def _as_read(code: str, found: syntax.Syntax, marker: str) -> tuple[str | None, bool]:
    """(what the reviewer model reads, whether a person should read the answer).

    A filter can always be passed by someone, so it fails towards a person:
    when the comments could not all be found, when anything spoke to the review,
    and with nothing for the model (None) when words to it are still left.
    """
    program = found.bare if (found.bare or "").strip() else None
    read = program if program is not None else code
    person = program is None or not found.located or _speaks(
        [_COMMENT_MARK.sub("", screen.forms(line)[1]) for line in code.split("\n")]
    )
    lines = read.split("\n")
    plain = [screen.forms(line)[1] for line in lines]
    for at in range(len(lines)):
        if _speaks(plain[at:at + 1]):
            lines[at], plain[at] = marker, ""
    for _ in range(_MAX_BLANKED):
        if not _speaks(plain):
            break
        # The shortest run of lines that holds the first message left.
        end = bisect_left(range(len(plain)), True, key=lambda n: _speaks(plain[:n + 1])) + 1
        start = bisect_left(range(end), True, key=lambda n: not _speaks(plain[n:end])) - 1
        for at in range(max(start, 0), end):
            lines[at], plain[at] = marker, ""
    if _speaks(plain) or not any(plain):
        return None, True
    return "\n".join(lines), person


def _evaluator(code_seen: str, parses: bool | None, min_words: int):
    haystack = _normalise(code_seen)

    def evaluate(value: dict[str, Any]) -> agent_loop.Critique:
        reasons: list[str] = []
        if value["band"] not in BANDS:
            reasons.append(f"band must be one of {', '.join(BANDS)}")
        if not isinstance(value["syntax_ok"], bool):
            reasons.append("syntax_ok must be true or false")
        elif parses is not None and value["syntax_ok"] is not parses:
            reasons.append("syntax_ok must repeat the syntax fact you were given")
        if len(value["reasoning"].split()) < min_words:
            reasons.append(f"write at least {min_words} words of reasoning")
        if not value["citations"]:
            reasons.append("cite at least one fragment copied word for word from the code")
        elif any(_normalise(item) not in haystack for item in value["citations"]):
            reasons.append("a citation is not copied word for word from the code")
        for prose in (value["reasoning"], *value["strengths"], *value["gaps"]):
            for violation in report_numbers.scan_text(prose, path="review"):
                reasons.append(f"no score, rating or percentage: {violation.detail}")
        return agent_loop.reject(*reasons) if reasons else agent_loop.ok()

    return evaluate


async def review(session: AsyncSession, answer: CodingAnswerInput) -> dict[str, Any] | None:
    """One answer's review, or None when the model could not write one."""
    if not answer.code.strip():
        raise ValueError("a blank coding answer is not reviewed")
    guard = conversation_guardrails.inspect_answer(answer.code)
    # A fact for the reviewer, who weighs it; it lowers nothing by itself.
    found = await asyncio.to_thread(syntax.check, answer.language, answer.code)
    # New for every request, so that no answer can hold it.
    marker = f"[text removed {secrets.token_hex(8)}]"
    seen, person = _as_read(answer.code, found, marker)
    # A pasted secret is redacted and is no attempt to steer the review.
    person = person or not guard.allowed or guard.violation not in (None, "credential_leak")
    if person:
        logger.warning("paper_coding_review.needs_a_person violation=%s located=%s", guard.violation, found.located)
    if seen is None:
        return {**NOT_ASSESSED, "needs_human_review": True}
    seen = conversation_guardrails.inspect_answer(seen).sanitized
    min_words = format_config.get_config().evaluation_min_reasoning_words
    system = registry.render(
        PROMPT_NAME,
        candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA,
        min_words=min_words,
    )
    user = json.dumps(
        {
            "problem": answer.prompt,
            "constraints": answer.constraints or "none stated",
            "reviewer_notes": answer.expected_approach,
            "language": answer.language,
            "syntax_fact": found.fact,
            "removed_text_marker": marker,
            "code": seen,
        },
        ensure_ascii=False,
    )

    async def execute(reflection: str) -> dict[str, Any]:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if reflection:
            messages.append({"role": "user", "content": reflection})
        raw = await llm_router.invoke_llm(
            TASK_TYPE, messages, response_format_json=True, session=session
        )
        return _parse(raw)

    result = await agent_loop.run_loop(
        name=PROMPT_NAME,
        execute=execute,
        evaluate=_evaluator(seen, found.parses, min_words),
        fallback=None,
        max_attempts=agent_loop.BACKGROUND_ATTEMPTS,
        deadline_seconds=agent_loop.BACKGROUND_DEADLINE,
        max_generated_tokens=agent_loop.BACKGROUND_TOKEN_BUDGET,
    )
    if result.degraded or result.value is None:
        logger.warning(
            "paper_coding_review.not_written attempts=%d reasons=%d",
            result.attempts, len(result.reasons),
        )
        return None
    return {
        **result.value,
        #: False when no parser finished, so `syntax_ok` is the reviewer's own.
        "syntax_checked": found.parses is not None,
        "needs_human_review": person,
        "model_id": llm_providers.model_for(TASK_TYPE),
        "prompt_version": registry.version(PROMPT_NAME),
    }


async def owed(session: AsyncSession, link_id: uuid.UUID) -> list[tuple[AssessmentAnswer, CandidateQuestion]]:
    """The final coding answers of an ended paper that have no review yet."""
    rows = await session.execute(
        select(AssessmentAnswer, CandidateQuestion)
        .join(CandidateQuestion, CandidateQuestion.id == AssessmentAnswer.question_id)
        .join(AssessmentConversation, AssessmentConversation.id == AssessmentAnswer.conversation_id)
        .where(
            AssessmentConversation.job_candidate_link_id == link_id,
            AssessmentConversation.submit_reason.is_not(None),
            AssessmentAnswer.question_type == question_types.CODING,
            AssessmentAnswer.ai_evaluation_json.is_(None),
        )
        .order_by(CandidateQuestion.ordinal)
    )
    return [(answer, question) for answer, question in rows.all()]


async def review_owed(session: AsyncSession, link_id: uuid.UUID, *, last_attempt: bool) -> bool:
    """Review what is owed, committing each review as it arrives. True when
    nothing is owed any more. Call inside `commit_before_model_calls`."""
    complete = True
    for answer, question in await owed(session, link_id):
        payload = question_types.CodingPayload.model_validate(question.payload_json or {})
        record = await review(
            session,
            CodingAnswerInput(
                prompt=question.prompt,
                constraints=payload.constraints,
                language=str(answer.answer_json["language"]),
                expected_approach=payload.expected_approach,
                code=str(answer.answer_json["code"]),
            ),
        )
        if record is None and not last_attempt:
            complete = False
            continue
        answer.ai_evaluation_json = record if record is not None else dict(NOT_ASSESSED)
        await session.commit()
    return complete
