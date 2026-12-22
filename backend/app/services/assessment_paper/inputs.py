"""What one paper is written from, read once and split in two.

`PaperInputs` describes the job. `PersonalContext` is drawn from the candidate.
They are separate objects because a bankable question is written from the first
only: the writer that fills the bank is never handed the second (A19).
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, CandidateQuestion
from app.models.candidate import JobCandidateLink, Profile
from app.models.job import Job
from app.models.project import CandidateProject
from app.services import assessment_contract, compensation_guard, evidence_retrieval
from app.services.assessment_contract import AssessmentContract, ContractNotReady
from app.services.assessment_paper import blueprint as bp
from app.services.assessment_paper.verify import visible_text
from app.services.leadership.context import SOURCE_LABELS

JD_MAX_CHARS = 6000
RESUME_MAX_CHARS = 5000
PROJECT_MAX_CHARS = 6000


@dataclass(frozen=True)
class PaperInputs:
    contract: AssessmentContract
    title: str
    level: str
    #: True when the job had no level saved and the contract's grade stood in.
    level_inferred: bool
    is_it: bool
    role_family: str
    job_description: str
    outcomes: tuple[str, ...]
    leadership: tuple[dict[str, str], ...]

    def for_writer(self) -> dict[str, Any]:
        """The job as a writer reads it. Pay is removed here, at the one place
        the request is assembled."""
        return {
            "title": self.title,
            "level": self.level,
            "role_summary": compensation_guard.redact_text(self.contract.role_summary),
            "job_description": compensation_guard.redact_text(self.job_description)[:JD_MAX_CHARS],
            "outcomes_expected": [compensation_guard.redact_text(o) for o in self.outcomes],
            "what_leaders_need": [
                {"from": line["from"], "text": compensation_guard.redact_text(line["text"])}
                for line in self.leadership
            ],
        }


@dataclass(frozen=True)
class PersonalContext:
    resume: str = ""
    project_evidence: str = ""
    #: Names no question may carry (A10).
    project_names: tuple[str, ...] = ()
    #: Reads that failed, recorded in the paper's composition record.
    degraded: tuple[str, ...] = ()
    #: skill id: the resume passages about it.
    passages: dict[uuid.UUID, str] = field(default_factory=dict)

    def for_writer(self, skill_ids: set[uuid.UUID]) -> dict[str, Any]:
        return {
            "resume": compensation_guard.redact_text(self.resume)[:RESUME_MAX_CHARS],
            "resume_passages": [
                compensation_guard.redact_text(text)
                for skill_id, text in self.passages.items() if skill_id in skill_ids
            ],
            "project_evidence": compensation_guard.redact_text(self.project_evidence)[:PROJECT_MAX_CHARS],
        }


async def read_inputs(
    session: AsyncSession, job: Job, conversation: AssessmentConversation
) -> PaperInputs:
    """The job side of a paper: today the locked skills contract with its frozen
    leadership context, plus the job's level, outcomes and description.

    THE ONE PLACE AN EVALUATION CYCLE IS READ. When `job_evaluation_cycles`
    exists (0166), this function reads the cycle bound to the application and
    nothing else in the package changes.
    """
    contract = await assessment_contract.load_contract_for_conversation(session, conversation.id)
    if not contract.locked and not await assessment_contract.skills_saved(session, job.id):
        raise ContractNotReady()
    if not {"must_have", "behavioural"} <= {skill.bucket for skill in contract.skills}:
        raise ContractNotReady(
            "The saved skills need at least one Must-have and one Behavioural "
            "skill before questions can be written."
        )
    level, inferred = bp.level_of(job.job_level, contract.grade)
    settings = job.vhint_settings
    leadership = contract.leadership
    return PaperInputs(
        contract=contract,
        title=job.title,
        level=level,
        level_inferred=inferred,
        is_it=bp.is_it_job(job),
        role_family=(bp.skill_key(job.department or "") or bp.skill_key(job.title))[:120],
        job_description=job.jd_markdown or "",
        outcomes=tuple(
            str(item["text"]) for item in (settings.outcomes_json if settings else []) if item.get("text")
        ),
        leadership=tuple(
            {"from": SOURCE_LABELS[line.source], "text": line.text}
            for line in (leadership.context.lines if leadership else ())
        ),
    )


async def read_personal(
    session: AsyncSession, job: Job, link: JobCandidateLink, slots: tuple[bp.Slot, ...]
) -> PersonalContext:
    """The candidate side, through the typed evidence layer. A read that fails
    costs the paper that context, never the paper, and is recorded."""
    profile = await session.get(Profile, link.profile_id) if link.profile_id else None
    parsed = compensation_guard.strip_keys(dict((profile.parsed_fields_json if profile else None) or {}))
    projects = await evidence_retrieval.project_evidence_for_candidate(
        session, tenant_id=job.tenant_id, link_id=link.id, candidate_id=link.candidate_id
    )
    degraded = [f"project_evidence:{projects.reason}"] if projects.degraded else []
    passages: dict[uuid.UUID, str] = {}
    if profile is not None:
        for skill in {slot.skill.id: slot.skill for slot in slots if slot.personal}.values():
            read = await evidence_retrieval.resume_passages_for_skill(
                session, tenant_id=job.tenant_id, link_id=link.id, profile_id=profile.id, skill=skill
            )
            if read.text:
                passages[skill.id] = read.text
            if read.degraded:
                degraded.append(f"resume_passages:{read.reason}")
    # Names only, to keep them OUT of every question. The evidence itself is
    # read through the tool layer above.
    named = list((
        await session.execute(select(CandidateProject.name).where(CandidateProject.candidate_id == link.candidate_id))
    ).scalars())
    named += [
        str(item.get("name") or item.get("title") or "") if isinstance(item, dict) else ""
        for item in parsed.get("projects") or []
    ]
    history = {key: parsed.get(key) for key in ("total_experience_years", "employment_history", "education")}
    return PersonalContext(
        resume="\n".join(filter(None, [
            json.dumps(history, default=str)[:2000] if any(history.values()) else "",
            (profile.resume_text or "") if profile else "",
        ])),
        project_evidence=projects.text,
        project_names=tuple(dict.fromkeys(name.strip() for name in named if name.strip())),
        degraded=tuple(degraded),
        passages=passages,
    )


async def seen_by(
    session: AsyncSession, job: Job, link: JobCandidateLink
) -> tuple[list[str], set[uuid.UUID]]:
    """What this candidate reads on their other applications to this company:
    the text of every question, and the bank items among them (A20)."""
    rows = (
        await session.execute(
            select(CandidateQuestion)
            .join(JobCandidateLink, JobCandidateLink.id == CandidateQuestion.job_candidate_link_id)
            .where(
                JobCandidateLink.candidate_id == link.candidate_id,
                CandidateQuestion.tenant_id == job.tenant_id,
                CandidateQuestion.job_candidate_link_id != link.id,
            )
        )
    ).scalars().all()
    texts = [visible_text({"prompt": row.prompt, "payload": row.payload_json or {}}) for row in rows]
    return texts, {row.bank_item_id for row in rows if row.bank_item_id}
