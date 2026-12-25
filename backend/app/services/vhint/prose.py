"""The model calls of the V-HINT Analysis: what each is told and what is refused.

WHAT A MODEL DECIDES. Which working area a question bears on (`tag`), and the
words of the report. Never a grade: every grade arrives here as a word that
code has computed, and a draft that names another is sent back.

WHAT A MODEL IS TOLD. For each question: the skill, the task, what the choice
shows and how strong it was. Never an option letter, a question number, a
score or a pay amount. The tagging call is not told how the candidate did, so
the grouping cannot follow the result. Candidate text travels as JSON data, the
prompts say it is never an instruction, and `as_sent` screens every request
whole, as the last step before it leaves.

Every call is one bounded loop. A draft that breaks a rule goes back with the
rule it broke; when no draft passes, `VHintGenerationFailed` is raised and
nothing is written.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.prompts import registry
from app.services import agent_loop, compensation_guard, llm_router, rating
from app.services.agent_loop import Defect
from app.services.projects.evidence import steering_lines
from app.services.safety import screen
from app.services.vhint import spec, text_rules
from app.services.vhint.evidence import (
    ALIGNED,
    GAPS,
    PARTIAL,
    STANDINGS,
    FromCandidate,
    Unit,
)
from app.services.vhint.grading import Line, Overall, Parameter, Tags
from app.services.vhint.predictions import Reading

logger = logging.getLogger(__name__)

TASK_TYPE = "report_synthesis"
TAG_PROMPT = "vhint_tagging"
WRITE_PROMPT = "vhint_writing"
OVERALL_PROMPT = "vhint_overall"
JOIN_STAY_PROMPT = "vhint_join_stay"

#: Seconds each stage may take. The stages run one after another, and their
#: sum stays inside the long worker's 900 second limit
#: (infra/modules/functions, worker-long) with room for the database work.
_TAG_DEADLINE = 150.0
_WRITE_DEADLINE = 390.0
_OVERALL_DEADLINE = 230.0
#: For every section written a second time, together (`settle`).
_REWRITE_DEADLINE = 110.0
#: Generated tokens one writing loop may use: a parameter with many skills is
#: about four thousand a draft, and three drafts must fit.
_PROSE_TOKEN_BUDGET = 24_000

_NONE = "none"
#: Internal points this far apart under one line are evidence that disagrees.
_DISAGREEMENT = 60.0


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


@dataclass(frozen=True)
class Support:
    """What the resume and the projects say about one line, for the writer."""

    resume: tuple[str, ...] = ()
    projects: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True)
class Context:
    brief: Brief
    #: {line name: Support}; a line nothing else speaks to is absent.
    support: Mapping[str, Support] = field(default_factory=dict)
    #: What the candidate reports about past roles; no pay.
    history: tuple[str, ...] = ()
    projects: tuple[Mapping[str, Any], ...] = ()
    #: Given names a text may repeat although they carry a figure.
    names: tuple[str, ...] = ()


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
         "content": json.dumps(as_sent(payload), ensure_ascii=False)},
    ]
    if reflection:
        messages.append({"role": "user", "content": reflection})
    raw = await llm_router.invoke_llm(
        TASK_TYPE, messages, response_format_json=True, session=session, schema=prompt
    )
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("the reply was not a JSON object")
    return parsed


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


# ── Which area a question bears on ───────────────────────────────────────────


async def tag(
    session: AsyncSession, *, brief: Brief, units: Sequence[Unit],
    outcomes: Sequence[Mapping[str, str]],
) -> Tags:
    """The working area and the outcome each question bears on. Decided from
    the task alone: how the candidate did is not in the request."""
    if not units:
        return Tags()
    keys = {key: {axis for axis, _ in areas} for key, areas in spec.AXES.items()}
    outcome_ids = {o["id"] for o in outcomes}
    payload = {
        "job": brief.payload(),
        "parameters": [
            {"key": key, "label": label, "purpose": purpose,
             "areas": {axis: spec.AXIS_MEANING[axis] for axis, _ in spec.AXES[key]}}
            for key, label, purpose in spec.REPORT_PARAMETERS if key in spec.AXES
        ],
        "outcomes": [{"id": o["id"], "text": o["text"]} for o in outcomes],
        "questions": [{"id": u.id, "skill": u.skill, "task": u.task} for u in units],
    }

    def check(value: dict) -> list[Defect]:
        found = []
        for name, allowed in (*keys.items(), ("outcomes", outcome_ids)):
            chosen = _dict(value.get(name))
            for unit in units:
                if chosen.get(unit.id) not in allowed | {_NONE}:
                    found.append(Defect(
                        "tag", f"{name}.{unit.id}",
                        f"give {unit.id} in {name} one of: {', '.join(sorted(allowed) + [_NONE])}",
                    ))
        return found

    value = await run(
        "vhint_tagging", TAG_PROMPT, payload, check, session, deadline=_TAG_DEADLINE
    )

    def placed(name: str) -> dict[str, str]:
        return {u.id: value[name][u.id] for u in units if value[name][u.id] != _NONE}

    return Tags(axes={key: placed(key) for key in keys}, outcomes=placed("outcomes"))


# ── One parameter ────────────────────────────────────────────────────────────


def may_contradict(line: Line, support: Support) -> bool:
    """Whether this line's evidence can disagree with itself: the resume claims
    what the assessment did not show, or two answers point opposite ways."""
    scores = [unit.score for unit in line.units if unit.score is not None]
    if scores and max(scores) - min(scores) >= _DISAGREEMENT:
        return True
    return bool(support.resume) and line.grade in (rating.GRADE_PARTLY, rating.GRADE_NOT)


async def parameter(
    session: AsyncSession, block: Parameter, *, context: Context,
    said: Mapping[str, str] | None = None, leave: Sequence[str] = (),
    deadline: float = _WRITE_DEADLINE,
) -> dict[str, Any]:
    """The prose of one assessed parameter. `said` is what the finished
    sections already say, by place; `leave` the sentences of it to stay off."""
    label, purpose = next(
        (name, why) for key, name, why in spec.REPORT_PARAMETERS if key == block.key
    )
    lines = {line.id: line for line in block.lines if line.assessed}
    groups = [group for group in block.groups if group.score is not None]
    nothing = Support()
    disputed = {
        line.id for line in lines.values()
        if may_contradict(line, context.support.get(line.name, nothing))
    }
    payload = {
        "job": context.brief.payload(),
        "parameter": {"label": label, "purpose": purpose, "grade": block.grade,
                      "open_on": spec.OPENS_ON[block.key]},
        "groups": [
            {
                "key": group.key,
                "label": group.label,
                "grade": group.grade,
                "lines": [
                    {
                        "id": line.id,
                        "name": line.name,
                        "grade": line.grade,
                        "assessment": [
                            {"task": u.task, "shows": u.shows, "strength": u.strength,
                             "counts_as": u.standing or "not reviewed"}
                            for u in line.units
                        ],
                        "resume": list(context.support.get(line.name, nothing).resume),
                        "projects": list(context.support.get(line.name, nothing).projects),
                        "may_contradict": line.id in disputed,
                    }
                    for line in group.lines if line.assessed
                ],
            }
            for group in groups
        ],
        "not_assessed": [line.name for line in block.lines if not line.assessed]
        + [g.label for g in block.groups if g.score is None and not g.lines],
    }
    if block.key != spec.JOB_REQUIREMENTS:
        payload["candidate_history"] = list(context.history)
    if block.key == spec.PERFORMANCE_OUTCOMES:
        payload["projects"] = list(context.projects)
    if leave:
        payload["already_written"] = list(leave)
    # A note of the evidence copied into the report is a list, not a reading.
    known = dict(said or {}) | {f"the evidence {u.id}": u.shows for ln in lines.values() for u in ln.units}

    def check(value: dict) -> list[Defect]:
        return _parameter_defects(value, block, lines, groups, disputed, context.names, known)

    return await run(
        f"vhint_writing_{block.key}", WRITE_PROMPT, payload, check, session,
        deadline=deadline, tokens=_PROSE_TOKEN_BUDGET,
    )


def parameter_texts(value: Mapping[str, Any]) -> dict[str, str]:
    """Every text of one parameter's draft, by its place in the draft."""
    texts: dict[str, Any] = {}
    for line_id, entry in _dict(value.get("lines")).items():
        texts[f"lines.{line_id}.finding"] = _dict(entry).get("finding")
        for standing, text in _dict(_dict(entry).get("points")).items():
            texts[f"lines.{line_id}.points.{standing}"] = text
    texts |= {f"groups.{key}": text for key, text in _dict(value.get("groups")).items()}
    texts["remarks"] = value.get("remarks")
    for index, entry in enumerate(_list(value.get("contradictions"))):
        texts[f"contradictions[{index}].text"] = _dict(entry).get("text")
    for name in ("assumptions", "probes"):
        texts |= {f"{name}[{n}]": text for n, text in enumerate(_list(value.get(name)))}
    return {place: text for place, text in texts.items() if isinstance(text, str)}


async def settle(
    session: AsyncSession, drafts: Sequence[tuple[Parameter, dict[str, Any]]], *,
    context: Context, said: Mapping[str, str],
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """The parameters as one report. They were written side by side, so none knew
    what the others say; one that repeats a finished section, or opens like it,
    is written again with that text to stay off. Returns the drafts by parameter
    and everything the report now says, by place."""
    finished: dict[str, dict[str, Any]] = {}
    said = dict(said)
    until = time.monotonic() + _REWRITE_DEADLINE
    for block, draft in drafts:
        clashes = text_rules.repeated(parameter_texts(draft), said)
        if clashes:
            texts = parameter_texts(draft)
            logger.info("vhint.section_rewritten key=%s clashes=%d", block.key, len(clashes))
            draft = await parameter(
                session, block, context=context, said=said,
                leave=tuple(dict.fromkeys(texts[defect.location] for defect in clashes)),
                deadline=max(until - time.monotonic(), 1.0),
            )
        finished[block.key] = draft
        said |= {f"{block.key}.{place}": text for place, text in parameter_texts(draft).items()}
    return finished, said


def _parameter_defects(
    value: dict, block: Parameter, lines: Mapping[str, Line], groups, disputed: Collection[str],
    names: Collection[str], said: Mapping[str, str],
) -> list[Defect]:
    found: list[Defect] = []

    def prose(text: Any, location: str, low: int, high: int, grades: Collection[str] | None) -> None:
        found.extend(text_rules.check_prose(
            text, location=location, minimum=low, limit=high, names=names, grades=grades
        ))

    written = _dict(value.get("lines"))
    for line_id, line in lines.items():
        entry = _dict(written.get(line_id))
        prose(entry.get("finding"), f"lines.{line_id}.finding",
              spec.FINDING_MIN_WORDS, spec.FINDING_MAX_WORDS, {line.grade})
        points = _dict(entry.get("points"))
        for standing in line.standings:
            prose(points.get(standing), f"lines.{line_id}.points.{standing}",
                  spec.CONSEQUENCE_MIN_WORDS, spec.CONSEQUENCE_MAX_WORDS, {line.grade})
        for standing in sorted(set(points) - set(line.standings)):
            found.append(Defect(
                "standing", f"lines.{line_id}.points.{standing}",
                f"remove lines.{line_id}.points.{standing}: no evidence of that line counts as it",
            ))
    remarks = _dict(value.get("groups"))

    def agrees(text: Any, location: str, covered: Iterable[Line]) -> None:
        listed = {standing for line in covered for standing in line.standings}
        found.extend(text_rules.check_denial(
            text, location=location, strengths=ALIGNED in listed, gaps=bool(listed & {PARTIAL, GAPS})
        ))

    agrees(value.get("remarks"), "remarks", block.lines)
    for group in groups:
        agrees(remarks.get(group.key), f"groups.{group.key}", group.lines)
        prose(remarks.get(group.key), f"groups.{group.key}",
              spec.GROUP_MIN_WORDS, spec.GROUP_MAX_WORDS,
              {group.grade, *(line.grade for line in group.lines)})
    prose(value.get("remarks"), "remarks", spec.REMARKS_MIN_WORDS, spec.REMARKS_MAX_WORDS,
          {block.grade, spec.NOT_ASSESSED, *(g.grade for g in block.groups),
           *(line.grade for line in block.lines)})
    for index, text in enumerate(_list(value.get("assumptions"))):
        prose(text, f"assumptions[{index}]", 1, spec.POINT_MAX_WORDS, None)
    if len(_list(value.get("assumptions"))) > spec.ASSUMPTIONS_MAX:
        found.append(Defect("count", "assumptions",
                            f"keep the {spec.ASSUMPTIONS_MAX} assumptions that matter most"))
    for index, entry in enumerate(_list(value.get("contradictions"))):
        entry = _dict(entry)
        if entry.get("line") not in disputed:
            found.append(Defect(
                "contradiction", f"contradictions[{index}]",
                "remove this contradiction: that line's evidence does not disagree",
            ))
        prose(entry.get("text"), f"contradictions[{index}].text", 1, spec.POINT_MAX_WORDS, None)
    found += text_rules.check_probes(value.get("probes"), location="probes", names=names)
    return found + text_rules.repeated(parameter_texts(value), said)


# ── The overall reading ──────────────────────────────────────────────────────


async def overall(
    session: AsyncSession, *, context: Context, result: Overall,
    blocks: Sequence[Mapping[str, Any]], said: Mapping[str, str],
) -> dict[str, Any]:
    """The opening page, written from the four finished parameters. `said` is
    what they and the two readings say, so the page never copies them. A
    strength or a gap names the points it rests on, so this page and the
    sections cannot disagree."""
    points: dict[str, list[str]] = {standing: [] for standing in STANDINGS}

    def numbered(standing: str, texts: Sequence[str]) -> list[dict[str, str]]:
        ids = [f"{standing}_{len(points[standing]) + n}" for n in range(1, len(texts) + 1)]
        points[standing] += ids
        return [{"id": point, "text": text} for point, text in zip(ids, texts)]

    payload = {
        "job": context.brief.payload(),
        "overall": {
            "grade": result.grade, "recommendation": result.recommendation,
            "confidence": result.confidence, "must_have_note": result.must_have_note,
            "conduct_note": result.conduct_note,
        },
        "parameters": [
            {key: block[key] for key in (
                "label", "grade", "confidence", "coverage", "remarks", "contradictions",
            )} | {standing: numbered(standing, block[standing]) for standing in STANDINGS}
            for block in blocks
        ],
    }

    def check(value: dict) -> list[Defect]:
        found = text_rules.check_prose(
            value.get("narrative"), location="narrative", minimum=spec.REMARKS_MIN_WORDS,
            limit=spec.REMARKS_MAX_WORDS, names=context.names,
        ) + text_rules.check_denial(
            value.get("narrative"), location="narrative", strengths=bool(points[ALIGNED]),
            gaps=bool(points[PARTIAL] + points[GAPS]),
        )
        texts = {"narrative": value.get("narrative") or ""}
        for name, rests_on in (
            ("strengths", points[ALIGNED]), ("gaps", points[PARTIAL] + points[GAPS]),
            ("focus", None),
        ):
            written = value.get(name)
            most = spec.POINTS_MAX if rests_on is None or rests_on else 0
            if not isinstance(written, list) or not min(most, 1) <= len(written) <= most:
                found.append(Defect(
                    "count", name,
                    f"return {name} as a list of one to {most} entries" if most
                    else f"return {name} as an empty list: no section has a point for it",
                ))
                continue
            for index, entry in enumerate(written):
                text = entry
                if rests_on is not None:
                    text, cited = _dict(entry).get("text"), _list(_dict(entry).get("from"))
                    if not cited or not all(point in rests_on for point in cited):
                        found.append(Defect(
                            "unsupported", f"{name}[{index}]",
                            f"give {name}[{index}] the ids of the points it rests on in `from`; "
                            f"{name} may rest only on: {', '.join(rests_on)}",
                        ))
                found += text_rules.check_prose(
                    text, location=f"{name}[{index}]", limit=spec.POINT_MAX_WORDS,
                    names=context.names,
                )
                texts[f"{name}[{index}]"] = str(text)
        return found + text_rules.repeated(texts, said)

    return await run(
        "vhint_overall", OVERALL_PROMPT, payload, check, session,
        deadline=_OVERALL_DEADLINE, tokens=_PROSE_TOKEN_BUDGET,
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
