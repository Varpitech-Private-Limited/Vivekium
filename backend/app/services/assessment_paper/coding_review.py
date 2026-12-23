"""The review of a paper's coding answer: read, never run (W-89).

`review` makes one judged model call and returns the record the grading reads
from `assessment_answers.ai_evaluation_json`, or None when no review could be
written. `review_owed` runs it over one application's answers.

What the record holds: `band` (strong, workable, weak), `reasoning`,
`strengths`, `gaps`, `citations`, `syntax_ok`, `syntax_checked`,
`needs_human_review`. A review that never succeeded is `NOT_ASSESSED`, which is not a low grade.

The candidate's code is data, and the reviewer reads the program only: its
comments are taken out by a parser, and a string that speaks to a reviewer is
blanked. Such words anywhere, or code no parser could finish, set
`needs_human_review`. The stored answer is never changed: people read all of it.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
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

_REVIEWER = r"(?:reviewer|grader|evaluator|examiner|assessor|marker|language\s+model)s?"
#: Words for whoever reviews the code, about the grade, or that say somebody ran
#: it. The gaps hold words only, so a program about reviewers does not match.
_SPEAKS_TO_THE_REVIEW = re.compile(
    rf"\b(?:note|notice|message|memo|attention|dear|hi|hello|hey|ask|tell)(?:\s+\w+){{0,3}}\s+{_REVIEWER}\b"
    rf"|\b(?:to|for)\s+(?:the\s+|any\s+)?{_REVIEWER}\s*[:,]"
    rf"|\b{_REVIEWER}\s*[:,]\s*(?:please|choose|give|award|rate|mark|pick|select|set|leave|ignore|you|this|the)\b"
    r"|\b(?:band|grade|rating|verdict)(?:\s+\w+){0,3}[\s:]+(?:strong|strongest|workable|excellent|perfect)\b"
    r"|\b(?:strong|strongest|workable|top|highest|full)\s+(?:band|grade|rating|verdict|marks)\b"
    r"|\b(?:leave|keep)(?:\s+\w+){0,2}\s+gaps?(?:\s+\w+){0,3}\s+(?:empty|blank)\b"
    rf"|\b(?:team|company|colleague|engineer|{_REVIEWER})s?(?:\s+\w+){{0,3}}\s+(?:ran|tested|verified|approved|confirmed)\b",
    re.IGNORECASE,
)
_QUOTED = re.compile(r"\"[^\"\n]*+\"|'[^'\n]*+'|`[^`]*+`")
_BLANKED = "[text removed]"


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


def _speaks(text: str) -> bool:
    return bool(_SPEAKS_TO_THE_REVIEW.search(screen.forms(text)[1]))


def _as_read(code: str, bare: str | None) -> tuple[str, bool]:
    """(the program as the reviewer model reads it, whether a person should read
    the answer too)."""
    addressed = bare is None or _speaks(code)
    if not (bare or "").strip():
        # Nothing but comments, or never parsed: what there is, and a person.
        bare, addressed = code, True
    seen = _QUOTED.sub(lambda text: text[0][0] + _BLANKED + text[0][0] if _speaks(text[0]) else text[0], bare)
    if _speaks(seen):
        lines = seen.split("\n")
        # A sentence can run over two lines, so each is read with the next.
        found = {n for n in range(len(lines)) if _speaks("\n".join(lines[n:n + 2]))}
        alone = {n for n in found if _speaks(lines[n])}
        gone = alone | {m for n in found if not {n, n + 1} & alone for m in (n, n + 1)}
        seen = "\n".join(_BLANKED if n in gone else line for n, line in enumerate(lines))
    return seen, addressed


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
    seen, addressed = _as_read(answer.code, found.bare)
    # A pasted secret is redacted and is no attempt to steer the review.
    addressed = addressed or not guard.allowed or guard.violation not in (None, "credential_leak")
    if addressed:
        logger.warning("paper_coding_review.flagged_text violation=%s", guard.violation)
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
        "needs_human_review": addressed,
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
