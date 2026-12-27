"""Which leadership input applies to a job, and the frozen copy a contract carries.

Owner spec 2026-09-29, sections 20 and 21.

WHAT IT IS FOR (owner 2026-12-20, W-54). Ranking candidates, and writing and
scoring their assessment. Never drafting, saving or publishing a job: Sutra's
skills draft does not read it.

TWO READS, NEVER CONFUSED
-------------------------
* `resolve_for_job` is LIVE: the latest saved version of each leader the job
  answers to. Save Skills writes it as a `job_leadership_contexts` row, and
  `refresh` brings that row up to date before every ranking run and at the
  first application, so a leader who writes AFTER the job was published is
  still heard.
* `FrozenLeadership` is what an `AssessmentContract` carries. Once a candidate
  has applied the snapshot names one row for good: Yukti, the question writer,
  Miti and the V-HINT Analysis read THIS, so a version saved next month never
  moves how an applied candidate is assessed (spec 21, rule 37.9).

AN ENHANCEMENT LAYER, NOT A DEPENDENCY (spec 20)
------------------------------------------------
Missing input blocks nothing. With no applicable line the answer is None, and
every consumer then sends the request it sent before Leadership Intelligence
existed: the prompt KEY is absent, never present and empty.

WHAT A JOB READS, IN ORDER
--------------------------
One line from each leader in turn, the department's head first, then the
company leaders. In turn, because a reader takes only the first few lines and
must not hear one voice. Every line is re-judged against today's bar
(`compiler.kept_lines`), each leader is capped, and the whole is capped in lines
and characters so client-authored text can never dominate the instruction
above it.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from itertools import zip_longest
from typing import Any, Iterable, Mapping, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import CompanyDepartment
from app.models.enums import Role, UserStatus
from app.models.leadership import (
    AUTHOR_CEO,
    AUTHOR_FUNCTIONAL_HEAD,
    AUTHOR_MD,
    JobLeadershipContext,
    LeadershipProfile,
)
from app.models.user import User
from app.services import locks
from app.services.leadership import compiler

__all__ = [
    "CONTEXT_SCHEMA_VERSION",
    "FrozenLeadership",
    "LeadershipContext",
    "LeadershipLine",
    "MAX_CHARS_PER_LEADER",
    "MAX_CONTEXT_CHARS",
    "MAX_CONTEXT_LINES",
    "MAX_LINES_PER_LEADER",
    "ROLE_FOR_SOURCE",
    "SCOPE_COMPANY",
    "SCOPE_DEPARTMENT",
    "SOURCE_CEO",
    "SOURCE_FUNCTIONAL_HEAD",
    "SOURCE_LABELS",
    "SOURCE_MD",
    "SOURCES",
    "active_company_leaders",
    "active_head",
    "company_input",
    "private_statements",
    "company_profiles",
    "company_stand_in",
    "context_digest",
    "frozen_from_row",
    "latest_profile",
    "load_frozen",
    "profile_ids",
    "record_for_job",
    "refresh",
    "resolve_for_job",
    "same_input",
]

CONTEXT_SCHEMA_VERSION = 1

#: The provenance words a skill, a need and a report line carry (spec 22.2).
SOURCE_CEO = "leadership_ceo"
SOURCE_MD = "leadership_md"
SOURCE_FUNCTIONAL_HEAD = "leadership_functional_head"
SOURCES: tuple[str, ...] = (SOURCE_CEO, SOURCE_MD, SOURCE_FUNCTIONAL_HEAD)
#: RETIRED 2026-12-20 with the per-job role brief. Still in contexts frozen
#: before then, which candidates were assessed against, so it is still readable.
SOURCE_ROLE_BRIEF = "role_brief"
ROLE_FOR_SOURCE: dict[str, str] = {
    SOURCE_CEO: AUTHOR_CEO,
    SOURCE_MD: AUTHOR_MD,
    SOURCE_FUNCTIONAL_HEAD: AUTHOR_FUNCTIONAL_HEAD,
}
_SOURCE_FOR_ROLE = {role: source for source, role in ROLE_FOR_SOURCE.items()}
#: How a reader is told whose expectation a line is. The SIDE, not a title: a
#: Founder and a CEO both write for the company, a CFO for their department.
SOURCE_LABELS: dict[str, str] = {
    SOURCE_CEO: "Company leadership",
    SOURCE_MD: "Company leadership",
    SOURCE_FUNCTIONAL_HEAD: "Department head",
    SOURCE_ROLE_BRIEF: "Role brief",
}

SCOPE_COMPANY = "company"
SCOPE_DEPARTMENT = "department"

#: Per LEADER, two lines from each of their three fields, so nobody crowds
#: anybody out; then the whole, however many company leaders there are.
MAX_LINES_PER_LEADER = 6
MAX_CHARS_PER_LEADER = 1200
MAX_CONTEXT_LINES = 18
MAX_CONTEXT_CHARS = 3600


@dataclass(frozen=True)
class LeadershipLine:
    ref: str            # "l1".. stable within one context
    source: str         # one of SOURCES
    scope: str          # SCOPE_COMPANY | SCOPE_DEPARTMENT
    list_name: str      # one of compiler.LISTS
    text: str
    profile_id: str
    version: int

    def as_json(self) -> dict[str, Any]:
        return {
            "ref": self.ref,
            "source": self.source,
            "scope": self.scope,
            "list": self.list_name,
            "text": self.text,
            "profile_id": self.profile_id,
            "version": self.version,
        }


@dataclass(frozen=True)
class LeadershipContext:
    """The compiled leadership context of one job. Never empty: no lines is None."""

    department_id: str | None
    department_name: str | None
    lines: tuple[LeadershipLine, ...]
    #: {source: {"profile_id": str, "version": int}} for every source that
    #: contributed at least one line, naming the FIRST profile of each: two
    #: founders share a source, and every line carries its own profile id.
    sources: dict[str, dict[str, Any]] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {
            "schema_version": CONTEXT_SCHEMA_VERSION,
            "department_id": self.department_id,
            "department_name": self.department_name,
            "sources": {key: dict(value) for key, value in sorted(self.sources.items())},
            "lines": [line.as_json() for line in self.lines],
        }

    @classmethod
    def from_json(cls, payload: Mapping[str, Any]) -> "LeadershipContext":
        return cls(
            department_id=payload.get("department_id"),
            department_name=payload.get("department_name"),
            lines=tuple(
                LeadershipLine(
                    ref=str(item["ref"]),
                    source=str(item["source"]),
                    scope=str(item["scope"]),
                    list_name=str(item["list"]),
                    text=str(item["text"]),
                    profile_id=str(item["profile_id"]),
                    version=int(item["version"]),
                )
                for item in payload.get("lines") or []
            ),
            sources={
                str(key): dict(value)
                for key, value in (payload.get("sources") or {}).items()
            },
        )

    @property
    def supplied_sources(self) -> frozenset[str]:
        return frozenset(line.source for line in self.lines)

    def prompt_lines(self) -> list[dict[str, str]]:
        """What a model prompt is given: the source, the scope and the text.
        Never an id, a version or a person's name."""
        return [
            {"source": line.source, "scope": line.scope, "text": line.text}
            for line in self.lines
        ]

    def profile_id(self, source: str) -> str | None:
        entry = self.sources.get(source)
        return str(entry["profile_id"]) if entry else None


@dataclass(frozen=True)
class FrozenLeadership:
    """The leadership context a contract was saved with. Read, never re-resolved."""

    context_id: uuid.UUID
    version: int
    digest: str
    context: LeadershipContext
    #: {job_competencies.id as str: source} for the skills saved with it.
    skill_sources: dict[str, str]

    def source_of(self, skill_id: uuid.UUID | str) -> str | None:
        return self.skill_sources.get(str(skill_id))

    def is_leadership_skill(self, skill_id: uuid.UUID | str) -> bool:
        return self.source_of(skill_id) in SOURCES


def context_digest(compiled_context: Mapping[str, Any], skill_sources: Mapping[str, str]) -> str:
    """sha256 over the frozen content: the compiled context and the sources."""
    encoded = json.dumps(
        {"context": compiled_context, "skill_sources": dict(skill_sources)},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def frozen_from_row(row: JobLeadershipContext) -> FrozenLeadership:
    return FrozenLeadership(
        context_id=row.id,
        version=row.version,
        digest=row.digest,
        context=LeadershipContext.from_json(row.compiled_context_json or {}),
        skill_sources={str(k): str(v) for k, v in (row.skill_sources_json or {}).items()},
    )


# ── The live resolution ──────────────────────────────────────────────────────


async def latest_profile(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    author_user_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> LeadershipProfile | None:
    """The version in force of one stream: a department's, or a person's
    company-wide one."""
    query = select(LeadershipProfile).where(LeadershipProfile.tenant_id == tenant_id)
    if department_id is not None:
        query = query.where(LeadershipProfile.department_id == department_id)
    else:
        query = query.where(
            LeadershipProfile.department_id.is_(None),
            LeadershipProfile.author_user_id == author_user_id,
        )
    return (
        await session.execute(
            query.order_by(
                LeadershipProfile.created_at.desc(), LeadershipProfile.version.desc()
            ).limit(1)
        )
    ).scalar_one_or_none()


async def company_profiles(
    session: AsyncSession, tenant_id: uuid.UUID
) -> list[tuple[User, LeadershipProfile | None]]:
    """Every company leader on the team with their version in force, longest
    serving first. Somebody who left or changed role no longer speaks for the
    company, so their input stops applying to jobs nobody has applied to."""
    leaders = (
        await session.execute(
            select(User)
            .where(
                User.tenant_id == tenant_id,
                User.role.in_((Role.ceo, Role.md)),
                User.status != UserStatus.disabled,
            )
            .order_by(User.created_at, User.id)
        )
    ).scalars().all()
    return [
        (leader, await latest_profile(session, tenant_id, author_user_id=leader.id))
        for leader in leaders
    ]


def _lines(profiles: Sequence[LeadershipProfile]) -> tuple[LeadershipLine, ...]:
    """The capped lines of these profiles, one from each in turn."""
    columns: list[list[tuple[LeadershipProfile, str, str]]] = []
    for profile in profiles:
        taken: list[tuple[LeadershipProfile, str, str]] = []
        chars = 0
        for list_name, text in compiler.kept_lines(profile.compiled_json):
            if len(taken) < MAX_LINES_PER_LEADER and chars + len(text) <= MAX_CHARS_PER_LEADER:
                taken.append((profile, list_name, text))
                chars += len(text)
        columns.append(taken)
    lines: list[LeadershipLine] = []
    total = 0
    for turn in zip_longest(*columns):
        for entry in turn:
            if entry is None:
                continue
            profile, list_name, text = entry
            if len(lines) >= MAX_CONTEXT_LINES or total + len(text) > MAX_CONTEXT_CHARS:
                return tuple(lines)
            total += len(text)
            lines.append(
                LeadershipLine(
                    ref=f"l{len(lines) + 1}",
                    source=_SOURCE_FOR_ROLE[profile.author_role],
                    scope=SCOPE_DEPARTMENT if profile.department_id else SCOPE_COMPANY,
                    list_name=list_name,
                    text=text,
                    profile_id=str(profile.id),
                    version=profile.version,
                )
            )
    return tuple(lines)


def _sources(lines: Iterable[LeadershipLine]) -> dict[str, dict[str, Any]]:
    sources: dict[str, dict[str, Any]] = {}
    for line in lines:
        sources.setdefault(
            line.source, {"profile_id": line.profile_id, "version": line.version}
        )
    return sources


async def active_company_leaders(
    session: AsyncSession, tenant_id: uuid.UUID
) -> list[tuple[User, LeadershipProfile | None]]:
    """The company leaders who can sign in, with what each last submitted. An
    invitation nobody accepted holds no role."""
    return [
        (leader, profile)
        for leader, profile in await company_profiles(session, tenant_id)
        if leader.status == UserStatus.active
    ]


async def active_head(
    session: AsyncSession, tenant_id: uuid.UUID, department_id: uuid.UUID
) -> User | None:
    """The head of one department who can sign in."""
    return (
        await session.execute(
            select(User)
            .where(
                User.tenant_id == tenant_id,
                User.role == Role.functional_head,
                User.department_id == department_id,
                User.status == UserStatus.active,
            )
            .order_by(User.created_at, User.id)
            .limit(1)
        )
    ).scalar_one_or_none()


async def company_stand_in(
    session: AsyncSession, tenant_id: uuid.UUID
) -> LeadershipProfile | None:
    """The latest company-wide version an administrator wrote for the empty
    seat."""
    return (
        await session.execute(
            select(LeadershipProfile)
            .where(
                LeadershipProfile.tenant_id == tenant_id,
                LeadershipProfile.department_id.is_(None),
                LeadershipProfile.on_behalf.is_(True),
            )
            .order_by(LeadershipProfile.version.desc(), LeadershipProfile.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def company_input(session: AsyncSession, tenant_id: uuid.UUID) -> list[LeadershipProfile]:
    """The company-wide input in force: what each company leader last submitted.

    While none of them has, the version an administrator wrote for the empty
    seat (`leadership_profiles.on_behalf`). A leader's own words replace it the
    moment they submit them."""
    own = [
        profile
        for _leader, profile in await company_profiles(session, tenant_id)
        if profile is not None
    ]
    if own:
        return own
    stand_in = await company_stand_in(session, tenant_id)
    return [stand_in] if stand_in is not None else []


async def private_statements(session: AsyncSession, tenant_id: uuid.UUID) -> list[str]:
    """Every leadership text this company saved, every version: private input
    a public job description must never repeat (build document item 11)."""
    rows = (
        await session.execute(
            select(
                LeadershipProfile.goals,
                LeadershipProfile.company_requirements,
                LeadershipProfile.department_requirements,
                LeadershipProfile.ideal_employee_expectations,
            ).where(LeadershipProfile.tenant_id == tenant_id)
        )
    ).all()
    return [text for row in rows for text in row if text]


async def resolve_for_job(session: AsyncSession, job: Any) -> LeadershipContext | None:
    """The job's leadership context as it stands NOW, or None when none applies."""
    tenant_id = job.tenant_id
    department_id: uuid.UUID | None = getattr(job, "department_id", None)
    profiles: list[LeadershipProfile] = []
    if department_id is not None:
        head = await latest_profile(session, tenant_id, department_id=department_id)
        if head is not None:
            profiles.append(head)
    profiles.extend(await company_input(session, tenant_id))
    lines = _lines(profiles)
    if not lines:
        return None
    department_name = None
    if department_id is not None:
        department = await session.get(CompanyDepartment, department_id)
        department_name = department.name if department is not None else None
    return LeadershipContext(
        department_id=str(department_id) if department_id else None,
        department_name=department_name,
        lines=lines,
        sources=_sources(lines),
    )


def profile_ids(context: LeadershipContext) -> dict[str, uuid.UUID | None]:
    """The three profile columns of a `job_leadership_contexts` row."""
    return {
        f"{ROLE_FOR_SOURCE[source]}_profile_id": (
            uuid.UUID(context.profile_id(source)) if context.profile_id(source) else None
        )
        for source in SOURCES
    }


# ── The job's frozen copy ────────────────────────────────────────────────────


async def record_for_job(
    session: AsyncSession,
    job: Any,
    context: LeadershipContext,
    skill_sources: Mapping[str, str],
) -> JobLeadershipContext:
    """Write the context one Save Skills was made with. INSERT only.

    The caller (`skills.save`) holds the job's SKILLS advisory lock, so the
    next version number cannot race another save of the same job;
    `uq_job_leadership_contexts_version` is the second line.
    """
    compiled = context.as_json()
    sources = {str(key): str(value) for key, value in sorted(skill_sources.items())}
    next_version = (
        await session.execute(
            select(func.coalesce(func.max(JobLeadershipContext.version), 0)).where(
                JobLeadershipContext.job_id == job.id
            )
        )
    ).scalar_one() + 1
    row = JobLeadershipContext(
        tenant_id=job.tenant_id,
        job_id=job.id,
        department_id=uuid.UUID(context.department_id) if context.department_id else None,
        version=next_version,
        compiled_context_json=compiled,
        skill_sources_json=sources,
        digest=context_digest(compiled, sources),
        **profile_ids(context),
    )
    session.add(row)
    await session.flush()
    return row


def _said(context: LeadershipContext | None) -> dict[str, Any] | None:
    """What the leaders said, without the department's display name: renaming a
    department is not new input, and must not put every ranking out of date."""
    if context is None:
        return None
    return {k: v for k, v in context.as_json().items() if k != "department_name"}


def same_input(a: LeadershipContext | None, b: LeadershipContext | None) -> bool:
    return _said(a) == _said(b)


async def refresh(session: AsyncSession, job: Any) -> None:
    """Bring an unlocked job's leadership context up to what the leaders say now.

    Called before a ranking run and at the first application, so input written
    after the skills were saved still counts. Idempotent: nothing is written
    when nothing changed. A job whose contract is locked is left alone: what a
    candidate applied to never moves. Takes the SKILLS lock, re-entrantly.
    """
    from app.services import assessment_contract  # noqa: PLC0415 (it imports this module)

    await locks.advisory_xact_lock(session, locks.SKILLS, job.id)
    await session.refresh(job)
    saved = job.assessment_context_json
    if (
        saved is None
        or job.framework_approved_at is None
        or await assessment_contract.is_locked(session, job.id)
    ):
        return
    frozen = await load_frozen(session, saved.get("leadership_context_id"))
    current = await resolve_for_job(session, job)
    if same_input(frozen.context if frozen else None, current):
        return
    updated = {key: value for key, value in saved.items() if key != "leadership_context_id"}
    if current is not None:
        row = await record_for_job(
            session, job, current, frozen.skill_sources if frozen is not None else {}
        )
        updated["leadership_context_id"] = str(row.id)
    job.assessment_context_json = updated
    await session.flush()
    contract = await assessment_contract.load_contract(session, job.id)
    job.assessment_context_json = {**updated, "skills_digest": contract.digest}
    await session.flush()


async def load_frozen(
    session: AsyncSession, context_id: uuid.UUID | str | None
) -> FrozenLeadership | None:
    """The frozen context a contract names, or None when it names none.

    RAISES `LookupError` when a named row cannot be read: a contract naming a
    leadership context nobody can show is not a contract to read past.
    """
    if context_id is None:
        return None
    row = await session.get(JobLeadershipContext, uuid.UUID(str(context_id)))
    if row is None:
        raise LookupError(f"job_leadership_contexts {context_id} is not readable")
    return frozen_from_row(row)
