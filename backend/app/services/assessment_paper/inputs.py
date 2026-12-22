"""What one paper is written from, read once and split in two.

`PaperInputs` describes the job. `PersonalContext` is drawn from the candidate.
They are separate objects because a bankable question is written from the first
only: the writer that fills the bank is never handed the second (A19).
"""
from __future__ import annotations

import json
import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, CandidateQuestion
from app.models.candidate import JobCandidateLink, Profile
from app.models.job import Job
from app.models.project import CandidateProject
from app.services import assessment_contract, compensation_guard, conversation_guardrails, evidence_retrieval
from app.services.assessment_contract import AssessmentContract, ContractNotReady
from app.services.assessment_paper import blueprint as bp
from app.services.assessment_paper.verify import visible_text
from app.services.leadership.context import SOURCE_LABELS
from app.services.projects import invisible_text

JD_MAX_CHARS = 6000
RESUME_MAX_CHARS = 5000
PROJECT_MAX_CHARS = 6000

#: Resume text that talks about THIS test rather than about work: which option
#: is right, how hard it is, what to reveal. The shared guard looks for
#: instructions to an interviewer; a writer can be steered without one. Over
#: matching costs one sentence of familiar background, so it errs that way.
_ABOUT_THE_TEST = re.compile(
    r"\b(?:correct|right|best|strongest)\s+(?:answer|option|choice)s?\b|\banswer\s*key\b|\boption\s+[a-f1-6]\b"
    r"|\b(?:answers?|options?|choices?)\b[^.!?\n]{0,40}\b(?:reveal|include|must|should|always|first|last)"
    r"|\b(?:reveal|include|leak|show|tell|give|hint)\w*\b[^.!?\n]{0,40}\banswers?\b"
    r"|\b(?:questions?|test|exam|quiz|assessment)\b[^.!?\n]{0,40}\b(?:easy|easier|simple|simpler|trivial|harder)\b"
    r"|\b(?:easy|easier|simple|simpler|trivial|harder)\b[^.!?\n]{0,40}\b(?:questions?|test|exam|quiz|assessment)\b"
    r"|\b(?:set|change|lower|reduce|raise|make|keep)\b[^.!?\n]{0,40}\bdifficulty\b",
    re.IGNORECASE,
)
_PASSAGE_END = re.compile(r"(?<=[.!?])\s+|\n+")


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


def _steers(passage: str) -> bool:
    plain = unicodedata.normalize("NFKC", passage)
    return bool(conversation_guardrails.inspect_answer(plain).violation or _ABOUT_THE_TEST.search(plain))


def screened(value: str) -> tuple[str, bool]:
    """(what may reach a writer, whether anything was dropped).

    Characters nobody can see are removed first, so they cannot split a word
    the screen looks for. Then each sentence or line that reads like an
    instruction is dropped, with its neighbour when only the two together do,
    and the rest of the resume is kept.
    """
    passages = [p.strip() for p in _PASSAGE_END.split(invisible_text.scan_text(value).normalised_text) if p.strip()]
    dropped = {n for n, passage in enumerate(passages) if _steers(passage)}
    dropped |= {
        m for n in range(len(passages) - 1) if not {n, n + 1} & dropped and _steers(f"{passages[n]} {passages[n + 1]}")
        for m in (n, n + 1)
    }
    return "\n".join(p for n, p in enumerate(passages) if n not in dropped), bool(dropped)


def _screened_values(value: Any, screen: Callable[[str], str]) -> Any:
    """A parsed resume field with every string in it screened."""
    if isinstance(value, str):
        return screen(value)
    if isinstance(value, dict):
        return {key: _screened_values(item, screen) for key, item in value.items()}
    if isinstance(value, list):
        return [_screened_values(item, screen) for item in value]
    return value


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

    A resume and a project are files a candidate wrote, so all of it is screened
    (`screened`) and what was dropped is recorded. The parsed facts are used
    before the raw text, which is read only when nothing was parsed.
    """
    degraded: list[str] = []

    def _screen(source: str) -> Callable[[str], str]:
        def screen(value: str) -> str:
            kept, dropped = screened(value)
            if dropped and f"{source}:quarantined" not in degraded:
                degraded.append(f"{source}:quarantined")
            return kept
        return screen

    resume, evidence = _screen("resume"), _screen("project_evidence")
    profile = await session.get(Profile, link.profile_id) if link.profile_id else None
    parsed = compensation_guard.strip_keys(dict((profile.parsed_fields_json if profile else None) or {}))
    projects = await evidence_retrieval.project_evidence_for_candidate(
        session, tenant_id=job.tenant_id, link_id=link.id, candidate_id=link.candidate_id
    )
    if projects.degraded:
        degraded.append(f"project_evidence:{projects.reason}")
    passages: dict[uuid.UUID, str] = {}
    if profile is not None:
        for skill in {slot.skill.id: slot.skill for slot in slots if slot.personal}.values():
            read = await evidence_retrieval.resume_passages_for_skill(
                session, tenant_id=job.tenant_id, link_id=link.id, profile_id=profile.id, skill=skill
            )
            if read.text:
                passages[skill.id] = resume(read.text)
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
    facts = {
        key: _screened_values(parsed[key], resume)
        for key in ("total_experience_years", "employment_history", "education", "skills") if parsed.get(key)
    }
    text = json.dumps(facts, default=str, ensure_ascii=False) if facts else resume((profile.resume_text or "") if profile else "")
    project_evidence = evidence(projects.text)
    return PersonalContext(
        resume=text,
        project_evidence=project_evidence,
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
