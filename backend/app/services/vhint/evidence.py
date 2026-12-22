"""What the candidate did in the assessment, one unit per question.

The V-HINT Analysis is written from these units and from what the resume and
the projects say. A unit carries what the candidate's choice SHOWS and how
strong it was, in words: the paper's writer recorded that with every option, so
neither the model nor the reader is ever given an option letter or a question
number. Points stay internal and come from `miti.paper`, the one reading of a
paper answer.

An assessment taken before the paper has no per-question points. Its unit is
the graded skill: Miti's recorded score, its remark, and the questions asked.

EVIDENCE NEVER INVENTS. A resume line is quoted only when it names the skill. A
project line is what the analysis of the code observed, beside the candidate's
own description of their part, which is labelled as theirs: having a project is
not proof of having written it. A candidate with no project has no line, and
nothing says so.
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import CandidateQuestion
from app.models.assessment_paper import AssessmentCase
from app.services import compensation_guard, rating
from app.services.assessment_formats import types as question_types
from app.services.miti import paper
from app.services.miti.grades import ANSWER_UNANSWERED
from app.services.vhint import text_rules

SOURCE_ASSESSMENT = "Assessment"
SOURCE_CODING = "Coding"
SOURCE_RESUME = "Resume"
SOURCE_PROJECT = "Project"
SOURCE_EMPLOYER = "Employer input"
STATUS_OBSERVED = "Observed in assessment"
STATUS_CANDIDATE = "Candidate-reported"
STATUS_DOCUMENT = "Document-supported"
STATUS_EMPLOYER = "Employer-reported"
STATUS_CONTRADICTORY = "Contradictory"

NO_RESPONSE = "No response recorded"
RIGHT = "Right"
PARTLY_RIGHT = "Partly right"
WRONG = "Wrong"
#: A case option's hidden level, as the transcript states it.
CASE_RESULT = {
    "strongest": "Strongest choice",
    "acceptable": "Acceptable choice",
    "weak": "Weak choice",
    "harmful": "Harmful choice",
}
CODING_RESULT = {
    paper.BAND_STRONG: "Strong solution",
    paper.BAND_WORKABLE: "Workable solution",
    paper.BAND_WEAK: "Weak solution",
}

_TASK_CHARS = 700
_SHOWS_CHARS = 700
_QUOTE_CHARS = 240
_ROWS_PER_LINE = 6


@dataclass(frozen=True)
class Unit:
    """One assessed piece of evidence. `score` is internal and never leaves
    `vhint.grading`; `strength` is the word the writer is given."""

    id: str
    skill: str
    bucket: str
    source: str
    score: float | None
    weight: float
    strength: str
    task: str
    shows: str


def clean(text: Any, limit: int | None = None) -> str:
    """Pay removed and the long dash made a hyphen; whole words up to `limit`."""
    cut = compensation_guard.redact_text(str(text or "")).replace(text_rules.EM_DASH, "-")
    cut = " ".join(cut.split())
    if limit is None or len(cut) <= limit:
        return cut
    return cut[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def row(source: str, status: str, text: str) -> dict[str, str]:
    return {"source": source, "status": status, "text": text}


# ── The paper ────────────────────────────────────────────────────────────────


def options_text(payload: Mapping[str, Any], ids: Iterable[str]) -> list[str]:
    """The words of the chosen options, never their letters."""
    chosen = set(ids)
    return [str(o["text"]) for o in payload.get("options") or [] if o["id"] in chosen]


def chosen_ids(record: Any) -> list[str]:
    answer = (record.answer_json if record is not None else None) or {}
    if answer.get("selected_option_id"):
        return [answer["selected_option_id"]]
    return list(answer.get("selected_option_ids") or [])


def result_word(question: Any, record: Any) -> str | None:
    """How the answer reads in the transcript. None: a coding answer whose
    review never succeeded, which is not assessed and carries no verdict."""
    item = paper.evaluate_question(question, record)
    if item.status == ANSWER_UNANSWERED:
        return NO_RESPONSE
    if question.question_type == question_types.CODING:
        return CODING_RESULT.get(paper.coding_band(record))
    if question.question_type == question_types.CASE_SINGLE:
        picked = set(chosen_ids(record))
        level = next(
            o["level"] for o in question.payload_json["options"] if o["id"] in picked
        )
        return CASE_RESULT[level]
    return {100: RIGHT, 0: WRONG}.get(item.score, PARTLY_RIGHT)


def _quoted(texts: Sequence[str]) -> str:
    return " and ".join(f'"{text.rstrip(".")}"' for text in texts)


def _shows(question: Any, record: Any) -> str:
    """What the answer shows about the candidate, in one or two sentences."""
    result = result_word(question, record)
    if result == NO_RESPONSE:
        return f"{NO_RESPONSE}."
    payload = question.payload_json or {}
    if question.question_type == question_types.CODING:
        review = record.ai_evaluation_json or {}
        parts = [str(review.get("reasoning") or "")]
        for label, key in (("Strengths", "strengths"), ("Gaps", "gaps")):
            if review.get(key):
                parts.append(f"{label}: {'; '.join(str(v) for v in review[key])}.")
        return " ".join(part for part in parts if part) or "The code could not be reviewed."
    picked = chosen_ids(record)
    if question.question_type == question_types.CASE_SINGLE:
        return next(o["shows"] for o in payload["options"] if o["id"] in picked)
    keys = payload.get("correct_option_ids") or [payload.get("correct_option_id")]
    right = options_text(payload, [i for i in picked if i in keys])
    extra = options_text(payload, [i for i in picked if i not in keys])
    missed = options_text(payload, [i for i in keys if i not in picked])
    said = []
    if right:
        said.append(f"Correctly chose {_quoted(right)}.")
    if extra:
        said.append(f"Chose {_quoted(extra)}, which is not right.")
    if missed:
        said.append(f"Did not choose {_quoted(missed)}, which is right.")
    return " ".join(said)


async def cases(session: AsyncSession, link_id: uuid.UUID) -> dict[uuid.UUID, AssessmentCase]:
    rows = await session.scalars(
        select(AssessmentCase).where(AssessmentCase.job_candidate_link_id == link_id)
    )
    return {case.id: case for case in rows}


def paper_units(
    questions: Sequence[CandidateQuestion],
    answers: Mapping[str, Any],
    skills: Mapping[uuid.UUID, tuple[str, str]],
    situations: Mapping[uuid.UUID, AssessmentCase],
) -> list[Unit]:
    """One unit per question. `skills` is {contract skill id: (name, bucket)}."""
    units: list[Unit] = []
    for question in questions:
        if question.competency_id not in skills:
            continue
        name, bucket = skills[question.competency_id]
        record = answers.get(str(question.id))
        item = paper.evaluate_question(question, record)
        case = situations.get(question.case_id)
        task = f"{case.situation} {question.prompt}" if case is not None else question.prompt
        coding = question.question_type == question_types.CODING
        units.append(
            Unit(
                id=f"e{len(units) + 1}",
                skill=name,
                bucket=bucket,
                source=SOURCE_CODING if coding else SOURCE_ASSESSMENT,
                score=None if item.score is None else float(item.score),
                weight=item.weight,
                strength=(result_word(question, record) or "Not assessed").lower(),
                task=clean(task, _TASK_CHARS),
                shows=clean(_shows(question, record), _SHOWS_CHARS),
            )
        )
    return units


# ── An assessment taken before the paper ─────────────────────────────────────


def earlier_units(
    dimensions: Iterable[Any], asked: Mapping[str, Sequence[str]]
) -> list[Unit]:
    """One unit per graded skill of a conversation: Miti's recorded reading.
    `asked` is {skill name: the questions put to the candidate}."""
    return [
        Unit(
            id=f"e{index}",
            skill=dim.name,
            bucket=dim.category,
            source=SOURCE_ASSESSMENT,
            score=None if dim.score is None else float(dim.score),
            weight=1.0,
            strength=(rating.grade_for_percent(dim.score) or "Not assessed").lower(),
            task=clean(" ".join(asked.get(dim.name, ())), _TASK_CHARS),
            shows=clean(dim.remark, _SHOWS_CHARS),
        )
        for index, dim in enumerate(dimensions, 1)
    ]


# ── Rows for the reader ──────────────────────────────────────────────────────


def observed_rows(units: Sequence[Unit]) -> list[dict[str, str]]:
    """The assessment rows under one line. A text the report may not carry (a
    question about percentages, say) is replaced by a plain statement of the
    result, never edited into something the candidate did not choose."""
    rows = []
    for unit in units[:_ROWS_PER_LINE]:
        text = unit.shows
        if text_rules.breaks_reader_rules(text):
            text = f"An answer on {unit.skill} was recorded as: {unit.strength}."
        rows.append(row(unit.source, STATUS_OBSERVED, text))
    return rows


def _mentions(text: str, skill: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", text, re.IGNORECASE) is not None


def resume_rows(resume_text: str | None, skill: str) -> list[dict[str, str]]:
    """The first resume line that names the skill, as the candidate wrote it."""
    for line in re.split(r"[\r\n]+|(?<=[.;])\s+", resume_text or ""):
        text = clean(line, _QUOTE_CHARS)
        if len(text) > len(skill) and _mentions(text, skill) and not (
            text_rules.breaks_reader_rules(text)
        ):
            return [row(SOURCE_RESUME, STATUS_CANDIDATE, f'The resume states: "{text}"')]
    return []


def project_views(projects: Iterable[Any]) -> list[dict[str, Any]]:
    """The projects as the writer reads them. What the code shows is kept apart
    from what the candidate says they did."""
    from app.services.projects.context import recruiter_view  # noqa: PLC0415

    views = []
    for project in projects:
        view = recruiter_view(project)
        views.append(
            {
                "name": clean(view["name"], 120),
                "technologies": view["technologies"][:20],
                "observed_in_the_code": [
                    clean(text, _QUOTE_CHARS) for text in view["observed_evidence"][:6]
                ],
                "candidate_says_they_did": clean(view["candidate_description"], 600),
            }
        )
    return views


def projects_naming(views: Iterable[Mapping[str, Any]], skill: str) -> list[Mapping[str, Any]]:
    """The projects whose code shows the skill."""
    return [
        view for view in views
        if skill.casefold() in {str(t).casefold() for t in view["technologies"]}
        or any(_mentions(t, skill) for t in view["observed_in_the_code"])
    ]


def project_rows(views: Iterable[Mapping[str, Any]], skill: str) -> list[dict[str, str]]:
    rows = []
    for view in projects_naming(views, skill):
        observed = [t for t in view["observed_in_the_code"] if _mentions(t, skill)]
        shown = observed[0] if observed else f"The code uses {skill}."
        if text_rules.breaks_reader_rules(shown):
            shown = f"The code uses {skill}."
        rows.append(
            row(
                SOURCE_PROJECT, STATUS_DOCUMENT,
                f"{view['name']}: {shown} Who wrote each part is not established by the code.",
            )
        )
        said = view["candidate_says_they_did"]
        if said and not text_rules.breaks_reader_rules(said):
            rows.append(
                row(
                    SOURCE_PROJECT, STATUS_CANDIDATE,
                    f'{view["name"]}, as the candidate describes their part: "{clean(said, _QUOTE_CHARS)}"',
                )
            )
    return rows[:2]
