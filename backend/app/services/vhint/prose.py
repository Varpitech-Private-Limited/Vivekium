"""The model calls of the V-HINT Analysis: what each is told and what is refused.

WHAT A MODEL DECIDES. Agent D (`analyse`, Final Build Document section 13D)
gives each sub-parameter a grade word, a proof level, its source and a remark;
code checks every draft (`vhint.analysis`), applies the floor of honesty and
combines the grades (`vhint.grades`). A model never decides a part's grade or
the Overall grade.

WHAT A MODEL IS TOLD. The published job, the agreed results, the resume study
and the stored answers. Never a score or a pay amount. Candidate text travels
as JSON data, the prompt says it is never an instruction, and `as_sent`
screens every request whole, as the last step before it leaves.

Every call is one bounded loop. A draft that breaks a rule goes back with the
rule it broke; when no draft passes, `VHintGenerationFailed` is raised and
nothing is written.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.prompts import fragments, registry
from app.services import agent_loop, compensation_guard, llm_router
from app.services.agent_loop import Defect
from app.services.projects.evidence import steering_lines
from app.services.safety import screen
from app.services.vhint import spec, text_rules
from app.services.vhint.evidence import (
    FromCandidate,
)
from app.services.vhint.predictions import Reading

logger = logging.getLogger(__name__)

TASK_TYPE = "report_synthesis"
ANALYSIS_PROMPT = "vhint_analysis"
JOIN_STAY_PROMPT = "vhint_join_stay"

#: Seconds each stage may take. The four parts are written side by side, then
#: the summary page; their sum stays inside the long worker's 900 second limit
#: (infra/modules/functions, worker-long) with room for the database work.
PART_DEADLINE = 420.0
SUMMARY_DEADLINE = 240.0
#: Seconds for writing again, together, a part that repeated another.
REWRITE_DEADLINE = 120.0
_WRITE_DEADLINE = 390.0
#: Generated tokens one loop may use: a part with ten items is about three
#: thousand a draft, and three drafts must fit.
_ANALYSIS_TOKEN_BUDGET = 24_000
_PROSE_TOKEN_BUDGET = 24_000


class VHintGenerationFailed(RuntimeError):
    """No draft met the rules within the loop's budget. Nothing was written."""


@dataclass(frozen=True)
class Brief:
    """What every call is told about the job."""

    title: str
    level: str
    role_summary: str = ""
    leaders_need: tuple[str, ...] = ()
    about_the_employer: str = ""

    def payload(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "level": self.level,
            "level_focus": spec.LEVEL_FOCUS[self.level],
            "role_summary": self.role_summary,
            "leaders_need": list(self.leaders_need),
            "about_the_employer": self.about_the_employer,
        }


#: What a request says where a candidate's whole text was dropped.
_DROPPED = "Not given. The recorded text could not be used."


@dataclass(frozen=True)
class _Lines:
    """Where one text of the request stands among the screened lines."""

    start: int
    stop: int
    own: bool


def _steering(lines: Sequence[str], own: Collection[int]) -> set[int]:
    """Which of the candidate's lines to drop. Read twice until both readings
    are clean: the whole request, where the product's words may complete a half,
    and the candidate's lines alone, where those words would hide a split."""
    dropped: set[int] = set()
    while True:
        everything = [n for n in range(len(lines)) if n not in dropped]
        theirs = [n for n in everything if n in own]
        hit = {
            reading[n]
            for reading in (everything, theirs)
            for n in steering_lines([lines[at] for at in reading])
        }.intersection(theirs)
        if not hit:
            return dropped
        dropped |= hit


def as_sent(payload: Mapping[str, Any]) -> Any:
    """The request exactly as it leaves. Nothing may edit it after this.

    Pay is taken out of every text first: a skill name or a past role may state
    it as well as a resume (A-09). Then all of it is screened as the one text
    the model will read, in the order it will read it, because an instruction
    can be split over two fields that are harmless apart (`_steering`). Only the
    candidate's pieces are dropped: the job, the tasks and the grades are the
    product's own words.
    """
    lines: list[str] = []
    own_lines: set[int] = set()

    def read(value: Any) -> Any:
        if isinstance(value, Mapping):
            return {key: read(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [read(item) for item in value]
        if not isinstance(value, str):
            return value
        own = isinstance(value, FromCandidate)
        text = compensation_guard.redact_text(value)
        start = len(lines)
        lines.extend(screen.pieces(screen.visible(text)) if own else [text])
        if own:
            own_lines.update(range(start, len(lines)))
        return _Lines(start, len(lines), own)

    read_in = read(compensation_guard.strip_keys(payload))
    steering = _steering(lines, own_lines)
    dropped = 0

    def write(node: Any) -> Any:
        nonlocal dropped
        if isinstance(node, dict):
            return {key: write(item) for key, item in node.items()}
        if isinstance(node, list):
            written = [(item, write(item)) for item in node]
            return [text for item, text in written if not isinstance(item, _Lines) or text != _DROPPED]
        if not isinstance(node, _Lines):
            return node
        if not node.own:
            return lines[node.start]
        kept = [lines[n] for n in range(node.start, node.stop) if n not in steering]
        dropped += node.stop - node.start - len(kept)
        return " ".join(kept) or _DROPPED

    request = write(read_in)
    if dropped:
        logger.warning("vhint.candidate_text_screened dropped=%d", dropped)
    return request


async def invoke(
    prompt: str, payload: dict[str, Any], reflection: str, session: AsyncSession
) -> dict:
    messages = [
        {"role": "system", "content": registry.render(prompt)},
        {"role": "user",
         "content": fragments.as_json(as_sent(payload))},
    ]
    if reflection:
        messages.append({"role": "user", "content": reflection})
    raw = await llm_router.invoke_llm(
        TASK_TYPE, messages, response_format_json=True, session=session, schema=prompt
    )
    return agent_loop.json_object(raw)


async def run(
    name: str, prompt: str, payload: dict[str, Any], check, session: AsyncSession, *,
    deadline: float = agent_loop.BACKGROUND_DEADLINE,
    tokens: int = agent_loop.BACKGROUND_TOKEN_BUDGET,
) -> dict:
    """One bounded loop. `check(value)` returns the defects of a draft."""

    def evaluate(value: dict) -> agent_loop.Critique:
        defects = check(value)
        return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()

    result = await agent_loop.run_loop(
        name=name,
        execute=lambda reflection: invoke(prompt, payload, reflection, session),
        evaluate=evaluate,
        fallback=None,
        max_attempts=agent_loop.BACKGROUND_ATTEMPTS,
        deadline_seconds=deadline,
        max_generated_tokens=tokens,
    )
    if result.degraded or result.value is None:
        raise VHintGenerationFailed(
            f"{name}: no draft met the rules after {result.attempts} attempt(s): "
            f"{'; '.join(result.reasons[:5]) or result.error or 'no reason recorded'}"
        )
    return result.value


async def together(*calls):
    """Run the loops side by side; the first failure cancels the rest, so no
    model call keeps running for an analysis that will not be written."""
    tasks = [asyncio.ensure_future(call) for call in calls]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for running in tasks:
            running.cancel()


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list:
    return value if isinstance(value, list) else []


# ── Agent D: the V-HINT Analysis ─────────────────────────────────────────────


async def analyse(
    session: AsyncSession, name: str, payload: dict[str, Any], take, *, deadline: float,
) -> None:
    """One bounded loop of Agent D (`ANALYSIS_PROMPT`). `take(draft)` keeps
    what is right in a draft and returns the defects still open; the loop ends
    when none is. The kept answer is the caller's, so a later draft that
    breaks what an earlier one got right changes nothing."""
    await run(
        name, ANALYSIS_PROMPT, payload, take, session,
        deadline=deadline, tokens=_ANALYSIS_TOKEN_BUDGET,
    )


# ── Joining and stay ─────────────────────────────────────────────────────────


async def joining_and_stay(
    session: AsyncSession, *, title: str, readings: Sequence[Reading], names: Collection[str]
) -> dict[str, dict[str, Any]]:
    """The two readings that could be made. {} when neither could."""
    assessed = [reading for reading in readings if reading.assessed]
    if not assessed:
        return {}
    payload = {"job": {"title": title}} | {r.key: r.payload for r in assessed}

    def check(value: dict) -> list[Defect]:
        found: list[Defect] = []
        texts: dict[str, str] = {}
        for reading in assessed:
            entry = _dict(value.get(reading.key))
            for name, low, high in (
                ("statement", 1, spec.STATEMENT_MAX_WORDS),
                ("rationale", spec.REMARKS_MIN_WORDS, spec.REMARKS_MAX_WORDS),
            ):
                where = f"{reading.key}.{name}"
                found += text_rules.check_prose(
                    entry.get(name), location=where, minimum=low, limit=high, names=names
                )
                found += text_rules.check_section_words(entry.get(name), location=where)
                texts[where] = str(entry.get(name) or "")
            where = f"{reading.key}.probes"
            found += text_rules.check_probes(entry.get("probes"), location=where, names=names)
            for index, probe in enumerate(_list(entry.get("probes"))):
                found += text_rules.check_section_words(probe, location=f"{where}[{index}]")
        return found + text_rules.repeated(texts)

    return await run(
        "vhint_join_stay", JOIN_STAY_PROMPT, payload, check, session,
        deadline=_WRITE_DEADLINE, tokens=_PROSE_TOKEN_BUDGET,
    )
