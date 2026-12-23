"""Project evidence for one application's skills, for grading and the report.

Only what the readers found, and only where it bears on a skill of the job. A
candidate with no project, or with none that bears on a skill, gets an empty
list, which means nothing about them: no caller may lower a grade for it.
"""
from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import JobCandidateLink
from app.models.project import CandidateProject
from app.services import assessment_contract, compensation_guard
from app.services.hiring import ontology
from app.services.projects.context import label, ready_projects
from app.services.projects.evidence import (
    IN_USE,
    EvidenceUnit,
    finding,
    opened,
    place,
    steering_lines,
    unit_ref,
)
from app.services.projects.parsers import UNIT_TECHNOLOGY

#: Statements given for one skill from one project.
MAX_PER_SKILL_AND_PROJECT = 4


#: Words that say what is done to a subject and not what the subject is. Files
#: show "cash flow" and never "modelling", so a skill is looked up without them;
#: a skill made only of such words ("Project management") is not looked up.
_ACTIVITY = frozenset(
    """
    advanced analysis analytics applied architecture basic building coding data
    delivery design designing development engineering fundamentals implementation
    integration management modeling modelling operations optimisation
    optimization planning processing production programming project projects
    reporting software solutions strategy system systems technical technology
    testing tools
    """.split()
)


def _bears_on(skill_name: str, text: str) -> bool:
    if ontology.matches(skill_name, text):
        return True
    subject = [w for w in ontology.normalise(skill_name).split(" ") if w not in _ACTIVITY]
    return bool(subject) and ontology.matches(" ".join(subject), text)


def _names_the_technology(skill_name: str, unit: EvidenceUnit) -> bool:
    """A Kafka dependency bears on "Kafka stream processing"."""
    return unit.unit_type == UNIT_TECHNOLOGY and ontology.matches(
        unit.statement.removesuffix(IN_USE), skill_name
    )


def _searchable(unit: EvidenceUnit) -> str:
    """The unit's words with identifiers opened up, so `load_cashFlow` can be
    matched by the words inside it."""
    return opened(" . ".join([unit.statement, *unit.names, unit.excerpt]))


def supporting_units(
    project: CandidateProject, skill_name: str
) -> list[EvidenceUnit]:
    """The units of one project that bear on one skill: by their own words, or
    because the interpretation tied them to a capability that does."""
    units = [EvidenceUnit.from_json(row) for row in project.evidence_units_json or []]
    cited = {
        ref
        for capability in (project.ai_interpretation_json or {}).get("capabilities") or []
        if _bears_on(skill_name, capability["capability"])
        for ref in capability["evidence"]
    }
    return [
        unit
        for index, unit in enumerate(units)
        if unit_ref(index) in cited
        or _names_the_technology(skill_name, unit)
        or _bears_on(skill_name, _searchable(unit))
    ]


async def _projects_of(
    session: AsyncSession, link_id: uuid.UUID
) -> tuple[JobCandidateLink | None, list[CandidateProject]]:
    link = await session.scalar(select(JobCandidateLink).where(JobCandidateLink.id == link_id))
    return link, await ready_projects(session, link.candidate_id) if link else []


async def project_names(session: AsyncSession, link_id: uuid.UUID) -> dict[str, str]:
    """`{project_id: name}`, to show to a PERSON. The candidate typed the names,
    and two projects may share one, so nothing is sent to a model from here and
    nothing is grouped by it."""
    _, projects = await _projects_of(session, link_id)
    return {str(project.id): project.name for project in projects}


async def project_evidence_for_skills(
    session: AsyncSession, link_id: uuid.UUID
) -> list[dict[str, Any]]:
    """`[{skill, project_id, project, statement, path, contribution,
    ownership_claim}]`, in the contract's skill order, checked as the text a
    model will read.

    `project_id` is the only thing to group by. `project` is the neutral label
    "Project 1"; the real name is in `project_names`. `contribution` is the
    sentence about what the public history shows, never a claim that the
    candidate did the work, and `ownership_claim` says that they claim it."""
    link, projects = await _projects_of(session, link_id)
    if link is None or not projects:
        return []
    contract = await assessment_contract.load_contract_for_link(session, link.id, link.job_id)
    found: list[dict[str, Any]] = []
    for skill in contract.skills:
        for number, project in enumerate(projects, start=1):
            history = project.contribution_json or {}
            for unit in supporting_units(project, skill.name)[:MAX_PER_SKILL_AND_PROJECT]:
                # A README is headed with the project's name.
                names = tuple(n for n in unit.names if n.casefold() != project.name.casefold())
                statement = compensation_guard.redact_text(finding(replace(unit, names=names)))
                if not statement:
                    continue
                found.append({
                    "skill": skill.name,
                    "project_id": str(project.id),
                    "project": label(number),
                    "statement": statement,
                    "path": place(unit),
                    "contribution": history.get("statement"),
                    "ownership_claim": history.get("ownership_claim"),
                })
    # Read in the order a caller lists them, so an instruction spread over the
    # fields of one row, or over rows, is still found.
    fields = ("statement", "path", "contribution", "ownership_claim")
    steering = steering_lines([row[name] or "" for row in found for name in fields])
    return [row for n, row in enumerate(found) if n not in {line // len(fields) for line in steering}]
