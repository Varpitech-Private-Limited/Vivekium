"""What Yukti's model may read: the job context and one candidate's resume.

Two builders and nothing else, so the one place that decides what reaches the
prompt is two functions a reviewer can read.

THE JOB CONTEXT (`job_context`)
-------------------------------
The job's skills come from the ASSESSMENT CONTRACT (`assessment_contract.
load_contract`): the saved skills, their hidden priorities and evidence lines,
the hidden role summary, and the digest that names exactly that content. So
Yukti ranks against the same skills Vaada asks about and Miti grades, and a
stored result records WHICH contract it was computed against (staleness is
derived from that digest, never from a timestamp).

Company needs come from the contract's FROZEN leadership context only: each
leader line is a NAMED need the model must cite resume evidence against. A job
with no leadership input has no named needs, and the company-need part is
excluded rather than scored.

NEVER READ: `jobs.compensation_json`, `jobs.level`, `jd_json.reportees`, any
customer's past hires. The job description is compensation-redacted line by
line (`compensation_guard`), because a pasted JD routinely carries a
"Compensation" section.

THE CANDIDATE INPUT (`candidate_input`)
---------------------------------------
The resume TEXT of the profile the link was made with, and nothing else: no
parsed-field dictionary (it carries employer and institution names as fields
and, from some parsers, a stated CTC), no profile-form aspects, no application
answers (`answers.py` turns those into words, never scored, never sent). The
text is anonymised (`yukti.anonymise`, name and employer and institution
blind), compensation-redacted, and cut to `RESUME_CHARS` on a LINE boundary.
With `YUKTI_WHOLE_RESUME_PASSAGES` on, a resume over `RESUME_CHARS` is not cut
at its head: `select_passages` picks, within the same budget, the lines of the
WHOLE resume that name each Must-have skill, then fills the rest from the top,
so evidence written on page three still reaches the model. Grounding then
checks quotes against the whole prepared resume (`CandidateInput.
grounding_text`), never against the passages alone. Still one resume per
prompt. What the candidate's projects show travels beside it and never enters
the prompt (`yukti.projects`).
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.services import (
    assessment_contract,
    compensation_guard,
    conversation_guardrails,
    evaluation_cycles,
)
from app.core.config import get_settings
from app.services.assessment_contract import ContractSkill
from app.services.hiring import ontology
from app.services.projects.context import ready_projects
from app.services.yukti import anonymise, config
from app.services.yukti.projects import ProjectSupport, support_for

__all__ = [
    "CandidateInput",
    "JobContext",
    "NamedNeed",
    "NotEvaluable",
    "PreparedResume",
    "candidate_input",
    "cut_on_line",
    "experience_band",
    "jd_text",
    "job_context",
    "prepare_resume",
    "select_passages",
]

#: The two buckets a resume is judged on. Behavioural skills are assessed in
#: the conversation, never from a resume (owner decision D2).
JUDGED_BUCKETS: tuple[str, ...] = (
    assessment_contract.BUCKET_MUST_HAVE,
    assessment_contract.BUCKET_NICE_TO_HAVE,
)

#: The structured JD keys the EMBEDDING text reads, in order. `reportees` and
#: `experience_years` are absent on purpose: `reportees` was dropped from the
#: product on 2026-07-28 and the band comes from the job's own columns.
_JD_JSON_KEYS: tuple[str, ...] = (
    "role",
    "responsibilities",
    "accountabilities",
    "education",
    "skills",
    "reporting_to",
)


@dataclass(frozen=True)
class NamedNeed:
    """One frozen leadership line the model may cite evidence against."""

    ref: str      # "n1".. opaque to the model, stable within one run
    source: str   # one of `config.NEED_SOURCES`
    text: str


@dataclass(frozen=True)
class JobContext:
    """Everything about the job a Yukti prompt may carry. Built once per run."""

    job_id: uuid.UUID
    title: str
    department: str | None
    grade_label: str
    experience_band: str | None
    jd_text: str
    role_summary: str
    skills: tuple[ContractSkill, ...]        # Must-have and Nice-to-have only
    all_skill_names: tuple[str, ...]         # every bucket, for the scrub guard
    needs: tuple[NamedNeed, ...]
    contract_digest: str
    contract_version: int
    jd_redacted: bool
    #: The frozen leadership context the needs were read from, or None.
    #: Provenance only (an id and a content digest; no number).
    leadership_context_id: str | None = None
    leadership_digest: str | None = None


@dataclass(frozen=True)
class CandidateInput:
    """One resume, ready for the prompt: anonymised, CTC-free, bounded."""

    link_id: uuid.UUID
    profile_id: uuid.UUID
    resume_text: str
    redacted: bool       # compensation lines were removed
    truncated: bool      # the text was cut at RESUME_CHARS
    neutralised: bool    # an instruction-shaped passage was neutralised
    #: What the candidate's projects show for each judged skill. Never in the
    #: prompt: `yukti.projects` applies it after the resume is grounded.
    projects: Mapping[uuid.UUID, ProjectSupport] = field(default_factory=dict)
    #: The text quotes are grounded against: the whole prepared resume when
    #: `passages` is set, else exactly `resume_text`. Never in the prompt.
    grounding_text: str = ""
    #: The prompt carries passages chosen from the whole resume, not its head.
    passages: bool = False

    def __post_init__(self) -> None:
        if not self.grounding_text:
            object.__setattr__(self, "grounding_text", self.resume_text)


@dataclass(frozen=True)
class NotEvaluable:
    """A link that cannot be read at all, and why (a `config.FAILURE_*`)."""

    link_id: uuid.UUID
    profile_id: uuid.UUID | None
    reason: str


# ── Pure helpers ─────────────────────────────────────────────────────────────


def experience_band(min_years: Any, max_years: Any) -> str | None:
    """"5 to 9 years", "5 or more years", "up to 3 years", or None."""
    if min_years is not None and max_years is not None:
        return f"{min_years} to {max_years} years"
    if min_years is not None:
        return f"{min_years} or more years"
    if max_years is not None:
        return f"up to {max_years} years"
    return None


def _grade_label(grade: str | None) -> str:
    # The one grade vocabulary. Imported lazily: `job_candidates` is the
    # ranked-table module and importing it at module scope would make every
    # reader of a Yukti constant load the ranked-table query.
    from app.services.job_candidates import grade_label  # noqa: PLC0415

    return grade_label(grade)


def cut_on_line(text: str, limit: int) -> tuple[str, bool]:
    """`text` cut to at most `limit` characters on a LINE boundary.

    Never mid-line: a model handed half a line completes it from its own
    priors, and a quote it copies from a cut line would not ground against the
    full resume either. A first line longer than the limit is the one case
    with nothing whole to keep; it is cut at the last word boundary inside the
    limit, because returning nothing would silence the resume entirely.
    """
    if len(text) <= limit:
        return text, False
    kept: list[str] = []
    used = 0
    for line in text.split("\n"):
        extra = len(line) + (1 if kept else 0)
        if used + extra > limit:
            break
        kept.append(line)
        used += extra
    if kept:
        return "\n".join(kept), True
    head = text[:limit]
    boundary = head.rfind(" ")
    return (head[:boundary] if boundary > 0 else head), True


_BLANK_RUN = re.compile(r"[ \t\u00a0]+")


def _tidy_lines(text: str) -> str:
    """Collapse runs of spaces inside each line and drop empty lines.

    The scrub replaces a name with a space, so without this a resume carries
    the ghost of every removed name as a double space the model may copy into
    a quote. Grounding normalises whitespace too; this keeps the prompt clean.
    """
    lines = (_BLANK_RUN.sub(" ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


@dataclass(frozen=True)
class PreparedResume:
    """One resume as the prompt will carry it, and what was done to it."""

    text: str
    redacted: bool       # compensation lines were removed
    truncated: bool      # the text was cut at RESUME_CHARS
    neutralised: bool    # an instruction-shaped passage was neutralised
    #: The whole prepared resume, before any cut: what grounding reads.
    full_text: str = ""
    #: `text` is passages chosen from `full_text`, not its head.
    passages: bool = False


#: The line put between two passages that are not adjacent in the resume. It
#: normalises to nothing, so a quote spanning it can never ground.
PASSAGE_GAP = "[...]"


def _line_affinity(line: str, name: str, terms: set[str]) -> int:
    """How strongly one resume line speaks to one skill. 0 is not at all."""
    overlap = len(terms & anonymise.terms(line))
    return overlap + (len(terms) + 1 if ontology.matches(name, line) else 0)


def select_passages(text: str, focus: Sequence[tuple[str, str]], limit: int) -> str:
    """At most `limit` characters of `text`, chosen for the skills in `focus`.

    `focus` is (skill name, evidence line) per Must-have skill, most important
    first. Deterministic: each skill's lines are ranked by `_line_affinity`
    (the skill named, then the share of its words), and skills take turns, one
    line each, so the first skill cannot spend the budget alone. What is left
    is filled from the top of the resume, which carries the summary and the
    latest role. Lines are emitted in resume order, whole, with `PASSAGE_GAP`
    between lines that were not adjacent. Each chosen line is costed with a gap
    beside it, so the result never exceeds `limit`.
    """
    lines = text.split("\n")
    gap_cost = len(PASSAGE_GAP) + 2
    ranked: list[list[int]] = []
    for name, evidence in focus:
        terms = anonymise.terms(f"{name} {evidence}")
        scored = [(_line_affinity(line, name, terms), i) for i, line in enumerate(lines)]
        ranked.append([i for score, i in sorted(scored, key=lambda p: (-p[0], p[1])) if score > 0])
    chosen: set[int] = set()
    budget = limit

    def take(index: int) -> None:
        nonlocal budget
        cost = len(lines[index]) + gap_cost
        if index not in chosen and lines[index].strip() and cost <= budget:
            chosen.add(index)
            budget -= cost

    depth = 0
    while any(depth < len(order) for order in ranked):
        for order in ranked:
            if depth < len(order):
                take(order[depth])
        depth += 1
    for index in range(len(lines)):
        if index not in chosen and len(lines[index]) + gap_cost > budget:
            break
        take(index)
    if not chosen:
        return cut_on_line(text, limit)[0]
    out: list[str] = []
    previous = -1
    for index in sorted(chosen):
        if out and index != previous + 1:
            out.append(PASSAGE_GAP)
        out.append(lines[index])
        previous = index
    return "\n".join(out)


def prepare_resume(
    resume_text: str | None,
    *,
    identities: Sequence[str],
    organisations: Sequence[str],
    protected_terms: Sequence[str],
    focus: Sequence[tuple[str, str]] = (),
    whole_resume_passages: bool = False,
    neutralise_gender: bool = False,
) -> PreparedResume:
    """One resume, ready for the prompt. Pure.

    ORDER MATTERS: anonymise first (the scrub needs the original line
    structure to find names), redact second (a CTC line goes whole), then the
    injection guard, tidy, and cut, so the character budget is spent on text
    that will actually be sent.

    A resume is a file a candidate uploaded, so it passes
    `conversation_guardrails.inspect_answer` exactly as a retrieved chunk does:
    an instruction-shaped passage is replaced by a visible marker and the run
    RECORDS that it happened. It is provenance, never a rejection (the
    2026-09-09 rule for hidden text), and grounding checks every quote against
    this same sanitised text, so nothing the model was not shown can ground.

    `whole_resume_passages` (the `YUKTI_WHOLE_RESUME_PASSAGES` setting, read by
    the caller) replaces the head cut of an over-long resume with
    `select_passages` over `focus`, within the same `RESUME_CHARS`.
    `neutralise_gender` (`YUKTI_NEUTRALISE_GENDERED_TERMS`) is passed to the scrub.
    """
    scrubbed = anonymise.anonymise(
        resume_text,
        identities=identities,
        organisations=organisations,
        protected_terms=protected_terms,
        neutralise_gender=neutralise_gender,
    )
    redaction = compensation_guard.redact(scrubbed)
    guard = conversation_guardrails.inspect_answer(redaction.text)
    tidy = _tidy_lines(guard.sanitized)
    cut, truncated = cut_on_line(tidy, config.RESUME_CHARS)
    passages = truncated and whole_resume_passages and bool(focus)
    if passages:
        cut = select_passages(tidy, focus, config.RESUME_CHARS)
    return PreparedResume(
        text=cut,
        redacted=redaction.removed,
        truncated=truncated,
        neutralised=guard.violation is not None,
        full_text=tidy if passages else cut,
        passages=passages,
    )


def _need_text(sentence: str) -> str | None:
    """A sentence usable as a need, or None (too short, too long, or pay)."""
    clean = " ".join(sentence.split())
    if len(clean.split()) < 3 or len(clean) > config.MAX_NEED_CHARS:
        return None
    if compensation_guard.mentions_compensation(clean):
        return None
    return clean


def needs_from_leadership(leadership: Any) -> tuple[NamedNeed, ...]:
    """Named needs from a contract's FROZEN leadership context. Pure.

    Never the live leadership input: a candidate is read against what the
    contract froze (spec 21). At most `MAX_LEADERSHIP_NEEDS`, in the context's
    own order (one line from each leader in turn, the department's head first).
    A line under three words, over `MAX_NEED_CHARS` (dropped WHOLE rather than
    cut) or stating pay is not a need; duplicates are dropped case-insensitively.
    """
    if leadership is None:
        return ()
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in leadership.context.lines:
        if line.source not in config.LEADERSHIP_NEED_SOURCES:
            continue
        text = _need_text(line.text)
        if text is None or text.casefold() in seen:
            continue
        seen.add(text.casefold())
        out.append((line.source, text))
        if len(out) >= config.MAX_LEADERSHIP_NEEDS:
            break
    return tuple(
        NamedNeed(f"n{index}", source, text) for index, (source, text) in enumerate(out, 1)
    )


def _clean_jd_value(value: Any) -> Any:
    """A structured JD value with every compensation-stating string removed."""
    value = compensation_guard.strip_keys(value)
    if isinstance(value, str):
        return compensation_guard.redact_text(value)
    if isinstance(value, list):
        return [
            _clean_jd_value(item)
            for item in value
            if not (isinstance(item, str) and compensation_guard.mentions_compensation(item))
        ]
    if isinstance(value, dict):
        return {key: _clean_jd_value(item) for key, item in value.items()}
    return value


def jd_text(job: Any) -> str:
    """The job, as text, for the JOB EMBEDDING. No compensation, no `level`.

    Replaces `matching._jd_text`, which read `jobs.level` (a pre-2026-07-28
    field no form collects) and `jd_json.reportees` (dropped the same day).
    The grade and the experience band are what the job states now.
    `scripts/reembed.py` mirrors this in SQL and `models/job.py` lists the
    columns it reads; both move with it (Phase 2 WP-B/WP-F).
    """
    jd = compensation_guard.strip_keys(dict(getattr(job, "jd_json", None) or {}))
    parts = [f"Job title: {job.title}"]
    if getattr(job, "department", None):
        parts.append(f"Department: {job.department}")
    parts.append(f"Grade: {_grade_label(getattr(job, 'assessment_grade', None))}")
    band = experience_band(
        getattr(job, "experience_min_years", None),
        getattr(job, "experience_max_years", None),
    )
    if band:
        parts.append(f"Experience: {band}")
    for key in _JD_JSON_KEYS:
        value = _clean_jd_value(jd.get(key))
        if value:
            parts.append(
                f"{key.replace('_', ' ').title()}: {json.dumps(value, default=str)}"
            )
    return compensation_guard.redact_text("\n".join(parts))


# ── The two builders ─────────────────────────────────────────────────────────


async def job_context(
    db: AsyncSession, job: Any, cycle: evaluation_cycles.EvaluationCycle
) -> JobContext:
    """The job, as the Yukti prompt reads it: what the CYCLE froze, never the
    live rows. Read once per run and cycle."""
    contract = await evaluation_cycles.contract_of(db, cycle)
    job = evaluation_cycles.job_as_frozen(job, cycle)
    # Needs come from the cycle's CONTRACT.
    needs = needs_from_leadership(contract.leadership)
    markdown = str(getattr(job, "jd_markdown", None) or "").strip()
    source = markdown or jd_text(job)
    redaction = compensation_guard.redact(source)
    jd_prompt, _ = cut_on_line(_tidy_lines(redaction.text), config.JD_CHARS)
    judged = tuple(s for s in contract.skills if s.bucket in JUDGED_BUCKETS)
    return JobContext(
        job_id=job.id,
        title=str(job.title or ""),
        department=getattr(job, "department", None) or None,
        grade_label=_grade_label(contract.grade),
        experience_band=experience_band(
            getattr(job, "experience_min_years", None),
            getattr(job, "experience_max_years", None),
        ),
        jd_text=jd_prompt,
        role_summary=compensation_guard.redact_text(contract.role_summary).strip(),
        skills=judged,
        all_skill_names=tuple(s.name for s in contract.skills),
        needs=needs,
        contract_digest=contract.digest,
        contract_version=contract.version,
        jd_redacted=redaction.removed,
        leadership_context_id=(
            str(contract.leadership.context_id) if contract.leadership is not None else None
        ),
        leadership_digest=(
            contract.leadership.digest if contract.leadership is not None else None
        ),
    )


async def candidate_input(
    db: AsyncSession, ctx: JobContext, link: Any, profile: Any | None
) -> CandidateInput | NotEvaluable:
    """One link's resume, ready for the prompt, or why it cannot be read.

    The profile passed in MUST be the one the link was made with; the caller
    (the matching run) owns that rule, and a mismatch here is refused rather
    than read, because scoring a different resume against this application is
    the audit #12 defect.
    """
    if profile is None:
        return NotEvaluable(link.id, None, config.FAILURE_NO_RESUME)
    if getattr(link, "profile_id", None) != profile.id:
        raise ValueError(
            f"link {link.id} was made with profile {link.profile_id}, "
            f"not {profile.id}: Yukti reads the resume the application carries"
        )
    identities = await anonymise.identities(db, getattr(profile, "candidate_id", None))
    settings = get_settings()
    prepared = prepare_resume(
        getattr(profile, "resume_text", None),
        identities=identities,
        organisations=anonymise.organisations_from(
            getattr(profile, "parsed_fields_json", None)
        ),
        protected_terms=ctx.all_skill_names,
        focus=_must_have_focus(ctx),
        whole_resume_passages=settings.yukti_whole_resume_passages,
        neutralise_gender=settings.yukti_neutralise_gendered_terms,
    )
    if not prepared.text.strip():
        return NotEvaluable(link.id, profile.id, config.FAILURE_NO_RESUME_TEXT)
    candidate_id = getattr(profile, "candidate_id", None)
    projects = await ready_projects(db, candidate_id) if candidate_id else []
    return CandidateInput(
        link_id=link.id,
        profile_id=profile.id,
        resume_text=prepared.text,
        redacted=prepared.redacted,
        truncated=prepared.truncated,
        neutralised=prepared.neutralised,
        projects=support_for(projects, ctx.skills),
        grounding_text=prepared.full_text,
        passages=prepared.passages,
    )


def _must_have_focus(ctx: JobContext) -> tuple[tuple[str, str], ...]:
    """(name, evidence line) per Must-have skill, most important first."""
    must = [s for s in ctx.skills if s.bucket == assessment_contract.BUCKET_MUST_HAVE]
    must.sort(key=lambda s: int(s.priority))
    return tuple((s.name, s.evidence_line or "") for s in must)
