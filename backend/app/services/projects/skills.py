"""Project evidence for one application's skills, for grading and the report.

Only what the readers found, and only where it bears on a skill of the job. A
candidate with no project, or with none that bears on a skill, gets an empty
list, which means nothing about them: no caller may lower a grade for it.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import JobCandidateLink
from app.models.project import CandidateProject
from app.services import assessment_contract, compensation_guard
from app.services.hiring import ontology
from app.services.projects.context import ready_projects
from app.services.projects.evidence import (
    IN_USE,
    EvidenceUnit,
    finding,
    opened,
    place,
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
    matched by the words inside it. The place is read too: it names the sheet."""
    return opened(
        " . ".join([unit.statement, *unit.names, unit.excerpt, unit.source_detail or ""])
    )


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


async def project_evidence_for_skills(
    session: AsyncSession, link_id: uuid.UUID
) -> list[dict[str, Any]]:
    """`[{skill, project, statement, path, contribution}]`, in the contract's
    skill order. `contribution` is the sentence about what the public history
    shows, never a claim that the candidate did the work."""
    link = await session.scalar(select(JobCandidateLink).where(JobCandidateLink.id == link_id))
    if link is None:
        return []
    projects = await ready_projects(session, link.candidate_id)
    if not projects:
        return []
    contract = await assessment_contract.load_contract(session, link.job_id)
    found: list[dict[str, Any]] = []
    for skill in contract.skills:
        for project in projects:
            for unit in supporting_units(project, skill.name)[:MAX_PER_SKILL_AND_PROJECT]:
                statement = compensation_guard.redact_text(finding(unit))
                if not statement:
                    continue
                found.append({
                    "skill": skill.name,
                    "project": project.name,
                    "statement": statement,
                    "path": place(unit),
                    "contribution": (project.contribution_json or {}).get("statement"),
                })
    return found
