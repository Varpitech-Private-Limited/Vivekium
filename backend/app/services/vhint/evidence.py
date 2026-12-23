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
project line is what was read in the project's files and what its public history
shows, beside the candidate's claim that the work is theirs: having a project is
not proof of having made it. A candidate with no project has no line, and
nothing says so. A project explains a grade and never moves one: no `Unit` is
made from it, and `vhint.grading` sees only units.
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
from app.services.safety import screen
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
AUTHORSHIP_OPEN = "Who did the work is not established."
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

#: Where the report lists an answer. Aligned holds only what was right, so no
#: fault is ever read under it. An earlier assessment has no single answers:
#: its skills stand by their recorded grade.
ALIGNED, PARTIAL, GAPS = STANDINGS = ("aligned", "partial", "gaps")
_STANDING = {
    word.lower(): standing
    for standing, words in (
        (ALIGNED, (RIGHT, "Strongest choice", "Strong solution",
                   rating.GRADE_HIGHLY, rating.GRADE_MATCHING)),
        (PARTIAL, (PARTLY_RIGHT, "Acceptable choice", "Workable solution", rating.GRADE_PARTLY)),
        (GAPS, (WRONG, "Weak choice", "Harmful choice", "Weak solution", NO_RESPONSE,
                rating.GRADE_NOT)),
    )
    for word in words
}

_TASK_CHARS = 700
_SHOWS_CHARS = 700
_QUOTE_CHARS = 240
_ROWS_PER_LINE = 6
_NAME_CHARS = 120
_PROJECTS_PER_LINE = 2
_FINDINGS_PER_ROW = 3


def coding_result(band: str | None) -> str | None:
    """A coding review's band, as the transcript states it."""
    return {
        paper.BAND_STRONG: "Strong solution",
        paper.BAND_WORKABLE: "Workable solution",
        paper.BAND_WEAK: "Weak solution",
    }.get(band or "")


class FromCandidate(str):
    """Text a candidate wrote, or that was read from what they wrote. In a
    request it can be dropped by the screen (`prose.as_sent`); the rest of the
    request is only read beside it."""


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

    @property
    def standing(self) -> str | None:
        """Where the report lists it. None: an answer nobody could review."""
        return _STANDING.get(self.strength)


def clean(text: Any, limit: int | None = None) -> str:
    """Pay and characters nobody can see removed, the long dash made a hyphen;
    whole words up to `limit`."""
    cut = screen.visible(compensation_guard.redact_text(str(text or "")))
    cut = cut.replace(text_rules.EM_DASH, "-")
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
        return coding_result(paper.coding_band(record))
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
                # A review quotes the candidate's code; an option is the paper's own.
                shows=(FromCandidate if coding else str)(
                    clean(_shows(question, record), _SHOWS_CHARS)
                ),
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
            shows=FromCandidate(clean(dim.remark, _SHOWS_CHARS)),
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


# ── The projects ─────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ProjectEvidence:
    """What one project's files show about one skill. `label` ("Project 1") is
    all a prompt, a draft and the stored report know of the project; the name
    is the candidate's own text and is looked up when the report is read."""

    label: str
    found: tuple[str, ...]
    places: tuple[str, ...]
    #: What this project's own history shows about who did the work.
    history: str
    claim: str | None

    def for_writer(self) -> dict[str, Any]:
        return {
            "project": self.label, "found": [FromCandidate(text) for text in self.found],
            "who_did_it": FromCandidate(self.history),
        }


@dataclass(frozen=True)
class Projects:
    by_skill: Mapping[str, tuple[ProjectEvidence, ...]]
    #: {label: project id}. Stored beside the report; never in a prompt and
    #: never sent to a client.
    ids: Mapping[str, str]

    def of(self, skill: str) -> tuple[ProjectEvidence, ...]:
        return self.by_skill.get(skill, ())

    def for_writer(self) -> list[dict[str, Any]]:
        """Each project once, with everything it shows about any skill."""
        merged: dict[str, dict[str, Any]] = {}
        for items in self.by_skill.values():
            for item in items:
                entry = merged.setdefault(item.label, item.for_writer() | {"found": []})
                entry["found"] += [text for text in item.found if text not in entry["found"]]
        return list(merged.values())


def _history(rows: Sequence[Mapping[str, Any]]) -> str:
    """One project's statement about who did the work. None, or two that
    differ, establish nothing."""
    said = {clean(item["contribution"], _QUOTE_CHARS) for item in rows}
    return said.pop() if len(said) == 1 and "" not in said else AUTHORSHIP_OPEN


def group_projects(rows: Sequence[Mapping[str, Any]]) -> Projects:
    """The rows of `project_evidence_for_skills`, by skill and project ID. Two
    projects may share a name, and the history of one says nothing of the other."""
    of_project: dict[str, list[Mapping[str, Any]]] = {}
    grouped: dict[str, dict[str, list[Mapping[str, Any]]]] = {}
    for item in rows:
        of_project.setdefault(item["project_id"], []).append(item)
        grouped.setdefault(item["skill"], {}).setdefault(item["project_id"], []).append(item)
    return Projects(
        by_skill={
            skill: tuple(
                ProjectEvidence(
                    label=items[0]["project"],
                    found=tuple(dict.fromkeys(clean(i["statement"], _QUOTE_CHARS) for i in items)),
                    places=tuple(dict.fromkeys(clean(i["path"], _QUOTE_CHARS) for i in items)),
                    history=_history(of_project[project_id]),
                    claim=clean(items[0]["ownership_claim"], _QUOTE_CHARS) or None,
                )
                for project_id, items in by_project.items()
            )
            for skill, by_project in grouped.items()
        },
        ids={items[0]["project"]: project_id for project_id, items in of_project.items()},
    )


def project_rows(found: Sequence[ProjectEvidence], skill: str) -> list[dict[str, str]]:
    """What the files show, then the candidate's claim that the work is theirs:
    two rows, because one is read and the other is only said."""
    rows = []
    for item in found[:_PROJECTS_PER_LINE]:
        usable = [text for text in item.found if not text_rules.breaks_reader_rules(text)]
        places = [text for text in item.places if not text_rules.breaks_reader_rules(text)]
        shown = "; ".join(usable[:_FINDINGS_PER_ROW]) or f"its files bear on {skill}"
        where = f" Read in {places[0]}." if places else ""
        rows.append(
            row(SOURCE_PROJECT, STATUS_DOCUMENT, f"{item.label}: {shown}.{where} {item.history}")
        )
        if item.claim:
            rows.append(row(SOURCE_PROJECT, STATUS_CANDIDATE, f"{item.label}: {item.claim}"))
    return rows


def with_project_names(
    content: Mapping[str, Any], ids: Mapping[str, str] | None, names: Mapping[str, str]
) -> dict[str, Any]:
    """The stored report for a person: each project's label becomes its name.

    `ids` is the analysis's `project_ids_json` ({label: id}) and `names` is
    `project_names` ({id: name}). A project that was deleted since, and a name
    that states a score or a place on the paper, keep the label.
    """
    shown = {}
    for label, project_id in (ids or {}).items():
        name = clean(names.get(project_id), _NAME_CHARS).replace('"', "'")
        if name and not text_rules.breaks_reader_rules(name):
            shared = [clean(names.get(i), _NAME_CHARS) for i in ids.values()].count(name) > 1
            shown[label] = f'the project "{name}"' + (f" ({label})" if shared else "")
    if not shown:
        return dict(content)
    labels = re.compile(
        rf"(^|[.!?]\s+)?\b({'|'.join(sorted(map(re.escape, shown), key=len, reverse=True))})\b"
    )

    def named(match: re.Match[str]) -> str:
        name = shown[match.group(2)]
        return name if match.group(1) is None else match.group(1) + name[0].upper() + name[1:]

    def resolve(value: Any) -> Any:
        if isinstance(value, Mapping):
            return {key: resolve(item) for key, item in value.items()}
        if isinstance(value, list):
            return [resolve(item) for item in value]
        return labels.sub(named, value) if isinstance(value, str) else value

    # Only the parts that were written from the evidence can name a project.
    return dict(content) | {key: resolve(content[key]) for key in ("overall", "parameters")}
