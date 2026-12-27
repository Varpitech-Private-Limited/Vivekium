"""What one interview's questions are written from, read once and split in two.

`InterviewInputs` describes the job and the hiring philosophy behind it.
`PersonalContext` is drawn from the candidate. Every text a candidate wrote is
screened (`safety.screen.prepare`) before any writer sees it, and pay is
removed from the job at the one place its request is assembled.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, CandidateQuestion
from app.models.candidate import JobCandidateLink, Profile
from app.models.job import Job
from app.services import assessment_contract, compensation_guard, evaluation_cycles, evidence_retrieval
from app.services.assessment_contract import AssessmentContract, ContractNotReady, ContractSkill
from app.services.assessment_conversation.slots import NO_CODE_LEVELS, level_of, skill_key
from app.services.hiring import runbook_data
from app.services.leadership.context import SOURCE_LABELS
from app.services.safety import screen

JD_MAX_CHARS = 6000
RESUME_MAX_CHARS = 5000
PROJECT_MAX_CHARS = 6000

#: The parsed facts a writer may read, in the order it reads them. A key that is
#: not named here is never sent, because a key can carry text too.
HISTORY_KEYS = ("company", "title", "start", "end")
EDUCATION_KEYS = ("degree", "institution", "year")
FACTS_MAX, SKILLS_MAX, FACT_MAX_CHARS = 20, 60, 200
#: Earlier answers a live question is written from, and how much of each.
EARLIER_MAX, ANSWER_MAX_CHARS = 6, 1500


@lru_cache(maxsize=1)
def vivekium_philosophy() -> tuple[dict[str, str], ...]:
    """The Vivekium Hiring Philosophy as a writer reads it: the five evaluation
    dimensions of RPN-PHIL-001 Part 9, by name and the question each asks.
    Read from `runbook_data`, which `test_runbook_parity.py` keeps true to the
    document. Words only: the rubric bands are numbers and are never sent."""
    return tuple(
        {"dimension": row["name"], "asks": row["question"]}
        for row in runbook_data.dimensions()["dimensions"].values()
    )


#: Words that say a job writes or reviews code (section 5): a language, a code
#: practice, or a software role. Matched whole, on the title and the skills
#: first, then the description.
CODE_SIGNAL = re.compile(
    r"(?<![\w.+#])(?:python|java|javascript|typescript|golang|kotlin|swift|scala|ruby|php|rust|c\+\+|c#|\.net|sql|"
    r"react|angular|node\.?js|django|flask|fastapi|spring|terraform|bash|shell scripting|"
    r"software (?:engineer|developer|development)|developer|programmer|programming|coding|code review|"
    r"back ?end|front ?end|full ?stack|devops|data engineer|machine learning engineer|sdet|test automation)(?![\w+#])",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class InterviewInputs:
    contract: AssessmentContract
    title: str
    level: str
    #: True when the job had no level saved and the contract's grade stood in.
    level_inferred: bool
    job_description: str
    outcomes: tuple[str, ...]
    leadership: tuple[dict[str, str], ...]
    #: The evaluation cycle all of this was read from, for the plan's record.
    cycle_id: uuid.UUID | None = None
    #: The job's tenant: a stored rubric is kept under it (`writer._rubric`).
    tenant_id: uuid.UUID | None = None

    @property
    def writes_code(self) -> bool:
        """Whether this job writes or reviews code, so a candidate is shown
        code to read (never to write). Never for Leadership or CXO."""
        if self.level in NO_CODE_LEVELS:
            return False
        said = " ".join([self.title, *(s.name for s in self.contract.skills), self.job_description[:JD_MAX_CHARS]])
        return bool(CODE_SIGNAL.search(said))

    def for_writer(self) -> dict[str, Any]:
        """The job as a writer reads it. Pay is removed here, at the one place
        the request is assembled."""
        return {
            "title": self.title,
            "level": self.level,
            "role_summary": compensation_guard.redact_text(self.contract.role_summary),
            "job_description": compensation_guard.redact_text(self.job_description)[:JD_MAX_CHARS],
            "outcomes_expected": [text for o in self.outcomes if (text := compensation_guard.redact_text(o))],
            # The lines from "Company leadership" are the company hiring philosophy.
            "what_leaders_need": [
                {"from": line["from"], "text": text}
                for line in self.leadership if (text := compensation_guard.redact_text(line["text"]))
            ],
            "vivekium_hiring_philosophy": list(vivekium_philosophy()),
        }


Facts = tuple[tuple[tuple[str, screen.Screened], ...], ...]


@dataclass(frozen=True)
class PersonalContext:
    """What a candidate wrote, as it is sent. Built by `personal_context`."""

    employment_history: Facts = ()
    education: Facts = ()
    skills: tuple[screen.Screened, ...] = ()
    #: The raw resume, only when nothing was parsed from it.
    resume: tuple[screen.Screened, ...] = ()
    #: The resume passages about the job's skills.
    resume_passages: tuple[screen.Screened, ...] = ()
    project_evidence: tuple[screen.Screened, ...] = ()
    #: (an earlier main question, the candidate's answer to it), for a question
    #: written during the interview. The question is ours; the answer is screened.
    earlier: tuple[tuple[str, screen.Screened], ...] = ()
    #: Reads that failed and text that was dropped, for the plan's record.
    degraded: tuple[str, ...] = ()

    def for_writer(self) -> dict[str, Any]:
        """Sent whole to every writer, because it was screened whole, and in
        the order it was screened. Never edit a text here."""
        said: dict[str, Any] = {
            name: [row for facts in getattr(self, name) if (row := {key: sent(text) for key, text in facts if sent(text)})]
            for name in ("employment_history", "education")
        }
        for name in ("skills", "resume", "resume_passages", "project_evidence"):
            said[name] = [text for item in getattr(self, name) if (text := sent(item))]
        return said

    def earlier_for_writer(self) -> list[dict[str, str]]:
        return [{"question": question, "answer": text} for question, answer in self.earlier if (text := sent(answer))]

    def claimed(self, skills: Sequence[ContractSkill]) -> frozenset[str]:
        """The `skill_key`s of the job's skills this resume names."""
        said = skill_key(" ".join(
            [sent(item) for item in (*self.skills, *self.resume, *self.resume_passages)]
            + [sent(text) for facts in self.employment_history for _, text in facts]
        ))
        return frozenset(key for s in skills if (key := skill_key(s.name)) and f" {key} " in f" {said} ")


def sent(value: screen.Screened) -> str:
    if type(value) is not screen.Screened:
        raise TypeError("only text that `screen.prepare` returned is sent to a writer")
    return value.text


def personal_context(
    *, parsed: Mapping[str, Any], resume_text: str, passages: Sequence[str], project_evidence: str,
    degraded: tuple[str, ...], answers: Sequence[tuple[str, str]] = (),
) -> PersonalContext:
    """Everything a candidate wrote, prepared in one call, in the order it is
    sent: one request is screened whole, so no instruction forms across two of
    its texts."""
    texts: list[screen.Untrusted] = []

    def add(source: str, value: Any, limit: int) -> int:
        # Words or a number, never a structure and never a key.
        known = isinstance(value, (str, int, float)) and not isinstance(value, bool)
        texts.append(screen.Untrusted(source, str(value) if known else "", limit))
        return len(texts) - 1

    def rows(name: str, keys: tuple[str, ...]) -> list[list[tuple[str, int]]]:
        listed = [row for row in _listed(parsed.get(name)) if isinstance(row, dict)][:FACTS_MAX]
        return [[(key, add("resume", row.get(key), FACT_MAX_CHARS)) for key in keys] for row in listed]

    history, education = rows("employment_history", HISTORY_KEYS), rows("education", EDUCATION_KEYS)
    skills = [add("resume", item, FACT_MAX_CHARS) for item in _listed(parsed.get("skills"))[:SKILLS_MAX]]
    raw = [] if any(item.text for item in texts) else [add("resume", resume_text, RESUME_MAX_CHARS)]
    read = [add("resume", text, RESUME_MAX_CHARS) for text in passages]
    evidence = [add("project_evidence", project_evidence, PROJECT_MAX_CHARS)]
    asked = [(question, answer) for question, answer in answers if answer and answer.strip()][-EARLIER_MAX:]
    answered = [add("answer", answer, ANSWER_MAX_CHARS) for _, answer in asked]
    said, quarantined = screen.prepare(texts)

    def facts(found: list[list[tuple[str, int]]]) -> Facts:
        return tuple(tuple((key, said[at]) for key, at in row) for row in found)

    def some(found: list[int]) -> tuple[screen.Screened, ...]:
        return tuple(said[at] for at in found)

    return PersonalContext(
        employment_history=facts(history), education=facts(education), skills=some(skills), resume=some(raw),
        resume_passages=some(read), project_evidence=some(evidence),
        earlier=tuple((compensation_guard.redact_text(q), said[at]) for (q, _), at in zip(asked, answered)),
        degraded=(*degraded, *(f"{source}:quarantined" for source in quarantined)),
    )


def _listed(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


async def read_inputs(
    session: AsyncSession, job: Job, conversation: AssessmentConversation
) -> InterviewInputs:
    """The job side of an interview, from the evaluation cycle this application
    was matched in: its contract, description, level and outcomes as they were
    then. A later cycle, or an edit no cycle holds yet, is not this application's.

    `evaluation_cycles.inputs_for` decides what stands in where no cycle recorded it.
    """
    given = await evaluation_cycles.inputs_for(session, conversation.job_candidate_link_id)
    contract = await assessment_contract.load_contract_for_conversation(session, conversation.id)
    if not contract.locked and not await assessment_contract.skills_saved(session, job.id):
        raise ContractNotReady()
    if not {"must_have", "behavioural"} <= {skill.bucket for skill in contract.skills}:
        raise ContractNotReady(
            "The saved skills need at least one Must-have and one Behavioural "
            "skill before questions can be written."
        )
    job, settings = given.job, given.settings
    level, inferred = level_of(settings.job_grade if settings else None, contract.grade)
    leadership = contract.leadership
    return InterviewInputs(
        contract=contract,
        title=job.title,
        level=level,
        level_inferred=inferred,
        job_description=job.jd_markdown or "",
        outcomes=tuple(str(item["text"]) for item in (settings.outcomes_json if settings else []) if item.get("text")),
        leadership=tuple(
            {"from": SOURCE_LABELS[line.source], "text": line.text}
            for line in (leadership.context.lines if leadership else ())
        ),
        cycle_id=given.cycle.id if given.cycle is not None else None,
        tenant_id=job.tenant_id,
    )


async def read_personal(
    session: AsyncSession, job: Job, link: JobCandidateLink, skills: Sequence[ContractSkill],
    answers: Sequence[tuple[str, str]] = (),
) -> PersonalContext:
    """The candidate side, through the typed evidence layer. A read that fails
    costs the interview that context, never the interview, and is recorded.

    The parsed facts are used before the raw text, which is read only when
    nothing was parsed.
    """
    degraded: list[str] = []
    profile = await session.get(Profile, link.profile_id) if link.profile_id else None
    parsed = dict((profile.parsed_fields_json if profile else None) or {})
    projects = await evidence_retrieval.project_evidence_for_candidate(
        session, tenant_id=job.tenant_id, link_id=link.id, candidate_id=link.candidate_id
    )
    if projects.degraded:
        degraded.append(f"project_evidence:{projects.reason}")
    passages: list[str] = []
    if profile is not None:
        for skill in skills:
            read = await evidence_retrieval.resume_passages_for_skill(
                session, tenant_id=job.tenant_id, link_id=link.id, profile_id=profile.id, skill=skill
            )
            if read.text:
                passages.append(read.text)
            if read.degraded:
                degraded.append(f"resume_passages:{read.reason}")
    return personal_context(
        parsed=parsed, resume_text=(profile.resume_text if profile else None) or "", passages=passages,
        project_evidence=projects.text, degraded=tuple(degraded), answers=answers,
    )


async def seen_by(session: AsyncSession, job: Job, link: JobCandidateLink) -> list[str]:
    """The questions this candidate reads on their other applications to this
    company, so no interview repeats another (A20)."""
    return list((
        await session.execute(
            select(CandidateQuestion.prompt)
            .join(JobCandidateLink, JobCandidateLink.id == CandidateQuestion.job_candidate_link_id)
            .where(
                JobCandidateLink.candidate_id == link.candidate_id,
                CandidateQuestion.tenant_id == job.tenant_id,
                CandidateQuestion.job_candidate_link_id != link.id,
            )
        )
    ).scalars())
