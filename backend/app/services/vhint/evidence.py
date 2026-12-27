"""The candidate's recorded answers as the V-HINT Analysis quotes them.

`FromCandidate` marks text a candidate wrote, so a request screens it and never
reads it as an instruction. `clean` takes pay and invisible characters out of a
text before it is used. The paper's transcript words (`result_word`) and an
earlier report's project names (`with_project_names`) are read here too.
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Iterable, Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment_paper import AssessmentCase
from app.services import compensation_guard
from app.services.assessment_formats import types as question_types
from app.services.miti import paper
from app.services.miti.grades import ANSWER_UNANSWERED
from app.services.safety import screen
from app.services.vhint import text_rules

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

_NAME_CHARS = 120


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


def clean(text: Any, limit: int | None = None) -> str:
    """Pay and characters nobody can see removed, the long dash made a hyphen;
    whole words up to `limit`."""
    cut = screen.visible(compensation_guard.redact_text(str(text or "")))
    cut = cut.replace(text_rules.EM_DASH, "-")
    cut = " ".join(cut.split())
    if limit is None or len(cut) <= limit:
        return cut
    return cut[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "..."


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


async def cases(session: AsyncSession, link_id: uuid.UUID) -> dict[uuid.UUID, AssessmentCase]:
    rows = await session.scalars(
        select(AssessmentCase).where(AssessmentCase.job_candidate_link_id == link_id)
    )
    return {case.id: case for case in rows}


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
