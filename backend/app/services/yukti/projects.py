"""What a candidate's projects add to one reading, and how little.

The resume is read by the model and grounded word for word. Projects are not
sent to it: their findings were already read from the files, so matching them to
a skill is a lookup (`projects.skills.supporting_units`), and resume and project
stay apart from the first step to the stored tag.

* A project speaks only for a skill its files show. It never touches
  experience, role fit or the company's needs, and having projects adds nothing
  by itself.
* It can lift a skill the resume does not show to "some", never to "strong",
  and never lowers one. No project leaves the reading exactly as it was.
* It lifts nothing when the public history names other people and not the
  candidate, or the repository is a copy: the finding is still shown with the project, because
  the work may have been committed from another account.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from typing import Mapping, Sequence

from app.models.project import CandidateProject
from app.services import compensation_guard
from app.services.assessment_contract import ContractSkill
from app.services.projects import contribution
from app.services.projects.evidence import finding, place
from app.services.projects.skills import supporting_units
from app.services.yukti import config
from app.services.yukti.grounding import GroundedJudgement

#: Findings stored on a tag for one skill.
MAX_FINDINGS = 3


@dataclass(frozen=True)
class ProjectSupport:
    lifts: bool
    findings: tuple[Mapping[str, str], ...]


def _speaks_for_the_candidate(project: CandidateProject) -> bool:
    record = project.contribution_json or {}
    return record.get("finding") != contribution.NOT_NAMED and not record.get("is_copy")


def support_for(
    projects: Sequence[CandidateProject], skills: Sequence[ContractSkill]
) -> dict[uuid.UUID, ProjectSupport]:
    """The findings that bear on each skill. A skill with none is absent."""
    support: dict[uuid.UUID, ProjectSupport] = {}
    for skill in skills:
        found: list[Mapping[str, str]] = []
        lifts = False
        for project in projects:
            for unit in supporting_units(project, skill.name):
                statement = compensation_guard.redact_text(finding(unit))
                if statement:
                    found.append(
                        {"project": project.name, "statement": statement, "path": place(unit)}
                    )
                    lifts = lifts or _speaks_for_the_candidate(project)
        if found:
            support[skill.id] = ProjectSupport(lifts, tuple(found[:MAX_FINDINGS]))
    return support


def apply(
    judgement: GroundedJudgement, support: Mapping[uuid.UUID, ProjectSupport]
) -> GroundedJudgement:
    """The reading with the skills only a project shows lifted to "some"."""
    lifted = {
        entry.skill.id
        for entry in judgement.skills
        if entry.verdict == config.VERDICT_NONE
        and entry.skill.id in support
        and support[entry.skill.id].lifts
    }
    if not lifted:
        return judgement
    return replace(
        judgement,
        skills=tuple(
            replace(entry, verdict=config.VERDICT_SOME) if entry.skill.id in lifted else entry
            for entry in judgement.skills
        ),
        negative_skills=tuple(s for s in judgement.negative_skills if s.id not in lifted),
    )
