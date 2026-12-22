"""What one paper is written from, read once and split in two.

`PaperInputs` describes the job. `PersonalContext` is drawn from the candidate.
They are separate objects because a bankable question is written from the first
only: the writer that fills the bank is never handed the second (A19).
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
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
from app.services.assessment_paper import screen
from app.services.assessment_paper.verify import visible_text
from app.services.leadership.context import SOURCE_LABELS

JD_MAX_CHARS = 6000
RESUME_MAX_CHARS = 5000
PROJECT_MAX_CHARS = 6000

#: The parsed facts a writer may read, in the order it reads them. A key that is
#: not named here is never sent, because a key can carry text too.
HISTORY_KEYS = ("company", "title", "start", "end")
EDUCATION_KEYS = ("degree", "institution", "year")
FACTS_MAX, SKILLS_MAX, FACT_MAX_CHARS = 20, 60, 200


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
    #: The resume passages about the skills asked in personal situations.
    passages: tuple[str, ...] = ()

    def for_writer(self) -> dict[str, Any]:
        """Sent whole to every personal writer, because it was screened whole."""
        return {
            "resume": compensation_guard.redact_text(self.resume),
            "resume_passages": [compensation_guard.redact_text(text) for text in self.passages],
            "project_evidence": compensation_guard.redact_text(self.project_evidence),
        }


class _Candidate:
    """Everything a candidate wrote that one writer will read, collected in that
    order, then screened as the one text it will be (`screen.steering`)."""

    def __init__(self) -> None:
        self.parts: list[tuple[str, str]] = []
        self.dropped: set[int] = set()

    def add(self, source: str, text: str) -> int:
        self.parts.append((source, text))
        return len(self.parts) - 1

    def block(self, source: str, text: str, limit: int) -> list[int]:
        """Cut to size before it is screened: a cut brings two texts together."""
        return [self.add(source, piece) for piece in screen.pieces(compensation_guard.redact_text(text)[:limit])]

    def fact(self, value: Any) -> list[int]:
        """A parsed value: words or a number, never a structure."""
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            return []
        text = screen.visible(compensation_guard.redact_text(str(value)))[:FACT_MAX_CHARS].strip()
        return [self.add("resume", text)] if text else []

    def facts(self, rows: Any, keys: tuple[str, ...]) -> list[dict[str, list[int]]]:
        kept = [row for row in rows if isinstance(row, dict)][:FACTS_MAX] if isinstance(rows, list) else []
        return [{key: self.fact(row.get(key)) for key in keys} for row in kept]

    def screen(self) -> list[str]:
        """Decide what is dropped; returns the degradations to record."""
        self.dropped = screen.steering([text for _, text in self.parts])
        return [f"{source}:quarantined" for source in dict.fromkeys(self.parts[n][0] for n in sorted(self.dropped))]

    def text(self, parts: list[int]) -> str:
        return "\n".join(self.parts[n][1] for n in parts if n not in self.dropped)

    def rows(self, rows: list[dict[str, list[int]]]) -> list[dict[str, str]]:
        said = [{key: text for key, parts in row.items() if (text := self.text(parts))} for row in rows]
        return [row for row in said if row]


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
    costs the paper that context, never the paper, and is recorded.

    All of it is a file a candidate wrote, so it is screened as one text and what
    was dropped is recorded. The parsed facts are used before the raw text,
    which is read only when nothing was parsed.
    """
    degraded: list[str] = []
    profile = await session.get(Profile, link.profile_id) if link.profile_id else None
    parsed = compensation_guard.strip_keys(dict((profile.parsed_fields_json if profile else None) or {}))
    said = _Candidate()
    history = said.facts(parsed.get("employment_history"), HISTORY_KEYS)
    education = said.facts(parsed.get("education"), EDUCATION_KEYS)
    listed = parsed.get("skills")
    skills = [part for item in (listed if isinstance(listed, list) else [])[:SKILLS_MAX] for part in said.fact(item)]
    raw: list[int] = []
    if profile is not None and not said.parts:
        raw = said.block("resume", profile.resume_text or "", RESUME_MAX_CHARS)
    projects = await evidence_retrieval.project_evidence_for_candidate(
        session, tenant_id=job.tenant_id, link_id=link.id, candidate_id=link.candidate_id
    )
    if projects.degraded:
        degraded.append(f"project_evidence:{projects.reason}")
    passages: list[list[int]] = []
    if profile is not None:
        for skill in {slot.skill.id: slot.skill for slot in slots if slot.personal}.values():
            read = await evidence_retrieval.resume_passages_for_skill(
                session, tenant_id=job.tenant_id, link_id=link.id, profile_id=profile.id, skill=skill
            )
            if read.text:
                passages.append(said.block("resume", read.text, RESUME_MAX_CHARS))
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
    evidence = said.block("project_evidence", projects.text, PROJECT_MAX_CHARS)
    degraded += said.screen()
    facts = {
        "employment_history": said.rows(history), "education": said.rows(education),
        "skills": [text for part in skills if (text := said.text([part]))],
    }
    return PersonalContext(
        resume=said.text(raw) if raw else json.dumps(facts, ensure_ascii=False) if any(facts.values()) else "",
        project_evidence=said.text(evidence),
        project_names=tuple(dict.fromkeys(name.strip() for name in named if name.strip())),
        degraded=tuple(degraded),
        passages=tuple(text for parts in passages if (text := said.text(parts))),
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
