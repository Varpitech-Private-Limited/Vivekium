"""Siddhi writes the V-HINT Analysis, version 4.0 (design sections 1 and 4).

WHAT DECIDES WHAT
-----------------
* Grades: code (`vhint.grading`), from Miti's internal points. A model never
  chooses one (S-01).
* The prose: the model calls in `vhint.prose`, bounded and checked. A part no
  evidence reached is written by code and says so; no model is asked to fill
  it.
* Joining and stay: decided in code (`vhint.join_stay`), worded by a model
  that is never told anything about pay (A-09).
* The rest (header, briefs, transcript, the frozen proctoring section): code
  (`vhint.sections`), from the records.

The job, its settings and the employer are read through one reader,
`evaluation_cycles.inputs_for`: an application matched in a cycle is reported on
the locked settings that cycle kept, whatever the job says today.

An application no cycle kept settings for STILL GETS ITS REPORT, from the locked
skills contract. The report states what it was read from. On settings that are
not locked it is stored under version 0, and a later lock writes version 1
beside it.

`suggest_outcomes` and `suggest_role_offer` serve the job set-up screens,
before the lock.
"""
from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import llm_providers
from app.models.assessment import (
    AssessmentAnswer,
    AssessmentConversation,
    AssessmentMessage,
    CandidateQuestion,
    FunctionalSkillsReport,
    JobCompetency,
    ReportDimension,
)
from app.models.candidate import Candidate, JobCandidateLink, Profile
from app.models.job import Job
from app.models.vhint import JoinStayAnswers, VHintAnalysis
from app.prompts import registry
from app.services import assessment_contract, compensation_guard, cost_telemetry, credits, evaluation_cycles, rating
from app.services.activity import events as ev
from app.services.activity.stream import ActivityStream
from app.services.agent_loop import Defect
from app.services.miti import interview, paper
from app.services.projects.skills import project_evidence_for_skills
from app.services.vhint import (
    evidence,
    facts,
    grading,
    join_stay,
    likely,
    prose,
    sections,
    spec,
    text_rules,
)
from app.services.vhint.prose import VHintGenerationFailed
from app.services.vhint.text_rules import check_text

__all__ = [
    "SuggestedResults", "VHintGenerationFailed", "generate", "suggest_outcomes", "suggest_role_offer",
]

logger = logging.getLogger(__name__)

OUTCOMES_PROMPT = "vhint_outcomes"
ROLE_OFFER_PROMPT = "vhint_role_offer"

_ROLE_SUMMARY_CHARS = 1500
_EMPLOYER_CHARS = 1200
#: How many points a parameter lists under aligned, partial and gaps. Every
#: line is in the report; these are the ones the hiring manager reads first.
_POINTS = 6
#: A chart with more spokes than this cannot be read.
_CHART_POINTS = 8


def _redact(text: Any, limit: int | None = None) -> str:
    cleaned = compensation_guard.redact_text(str(text or ""))
    return cleaned[:limit] if limit else cleaned


@dataclass(frozen=True)
class Exchange:
    id: str
    question: str
    answer: str
    competency: str | None
    category: str | None


async def _exchanges(session: AsyncSession, link_id: uuid.UUID) -> list[Exchange]:
    """The base question-and-answer pairs of the assessment, in ask order.

    A follow-up reuses its parent's question key and is skipped: it is more
    evidence for the same question, not a new one.
    """
    conversation = (
        await session.execute(
            select(AssessmentConversation).where(
                AssessmentConversation.job_candidate_link_id == link_id
            )
        )
    ).scalars().first()
    if conversation is None:
        return []
    messages = (
        await session.execute(
            select(AssessmentMessage)
            .where(AssessmentMessage.conversation_id == conversation.id)
            .order_by(AssessmentMessage.ordinal)
        )
    ).scalars().all()
    competencies = {
        str(question_id): (name, category)
        for question_id, name, category in (
            await session.execute(
                select(CandidateQuestion.id, JobCompetency.name, JobCompetency.category)
                .join(JobCompetency, JobCompetency.id == CandidateQuestion.competency_id)
                .where(CandidateQuestion.job_candidate_link_id == link_id)
            )
        ).all()
    }
    out: list[Exchange] = []
    seen: set[str] = set()
    pending: AssessmentMessage | None = None
    for message in messages:
        if join_stay.is_join_stay_message(message.question_key):
            # Join and Stay turns are not evidence; their answers are read from
            # `join_stay_answers`, and a private answer is never quoted.
            continue
        if message.speaker == "agent":
            pending = message
            continue
        if pending is None:
            continue
        key = pending.question_key or ""
        if key and key not in seen:
            seen.add(key)
            name, category = competencies.get(key, (None, None))
            out.append(
                Exchange(f"q{len(out) + 1}", pending.content, message.content, name, category)
            )
        pending = None
    return out


# ── What the report is built from ────────────────────────────────────────────


@dataclass(frozen=True)
class _Source:
    """Everything read before the first model call, so none is read during."""

    link: JobCandidateLink
    given: evaluation_cycles.ApplicationInputs
    candidate: Candidate | None
    profile: Profile | None
    report: FunctionalSkillsReport
    contract: assessment_contract.AssessmentContract
    dimensions: tuple[ReportDimension, ...]
    is_paper: bool
    is_interview: bool
    #: Confirmed abuse and injection of an AI interview; nothing for any other.
    conduct: interview.Conduct
    units: tuple[evidence.Unit, ...]
    transcript: dict[str, Any]
    projects: evidence.Projects
    join_stay_answers: dict[str, Any]
    proctoring: dict[str, Any]

    @property
    def job(self) -> Any:
        return self.given.job

    @property
    def settings(self) -> evaluation_cycles.Settings | None:
        return self.given.settings

    @property
    def locked(self) -> bool:
        return self.settings is not None and self.settings.locked

    @property
    def level(self) -> str:
        if self.settings is not None and self.settings.job_grade:
            return self.settings.job_grade
        return spec.LEVEL_FOR_ASSESSMENT_GRADE[self.contract.grade]


async def _answers(session: AsyncSession, conversation_id: uuid.UUID) -> dict[str, Any]:
    return {
        str(answer.question_id): answer
        for answer in (
            await session.execute(
                select(AssessmentAnswer).where(AssessmentAnswer.conversation_id == conversation_id)
            )
        ).scalars()
    }


async def _questions(session: AsyncSession, link_id: uuid.UUID) -> list[Any]:
    return list(
        (
            await session.execute(
                select(CandidateQuestion)
                .where(CandidateQuestion.job_candidate_link_id == link_id)
                .order_by(CandidateQuestion.ordinal)
            )
        ).scalars()
    )


async def _load(
    session: AsyncSession, link: JobCandidateLink, report: FunctionalSkillsReport,
    given: evaluation_cycles.ApplicationInputs,
) -> _Source:
    conversation = (
        await session.execute(
            select(AssessmentConversation).where(
                AssessmentConversation.job_candidate_link_id == link.id
            )
        )
    ).scalars().one()
    contract = await assessment_contract.load_contract_for_conversation(session, conversation.id)
    dimensions = tuple(
        (
            await session.execute(
                select(ReportDimension)
                .where(ReportDimension.report_id == report.id)
                .order_by(ReportDimension.category, ReportDimension.ordinal)
            )
        ).scalars()
    )
    conduct = interview.Conduct()
    if interview.is_interview(conversation):
        questions = interview.issued(
            conversation, await _questions(session, link.id)
        )
        answers = await _answers(session, conversation.id)
        messages = (
            await session.execute(
                select(AssessmentMessage)
                .where(AssessmentMessage.conversation_id == conversation.id)
                .order_by(AssessmentMessage.ordinal)
            )
        ).scalars().all()
        asked: dict[str, list[str]] = {}
        names = {s.id: s.name for s in contract.skills}
        for question in questions:
            asked.setdefault(names.get(question.competency_id, ""), []).append(question.prompt)
        units = evidence.earlier_units(dimensions, asked)
        transcript = sections.interview_transcript(questions, answers, messages)
        conduct = await interview.conduct(session, conversation.id)
    elif paper.is_paper(conversation):
        questions = list(
            (
                await session.execute(
                    select(CandidateQuestion)
                    .where(CandidateQuestion.job_candidate_link_id == link.id)
                    .order_by(CandidateQuestion.ordinal)
                )
            ).scalars()
        )
        answers = await _answers(session, conversation.id)
        cases = await evidence.cases(session, link.id)
        units = evidence.paper_units(
            questions, answers, {s.id: (s.name, s.bucket) for s in contract.skills}, cases
        )
        transcript = sections.paper_transcript(questions, answers, cases)
    else:
        exchanges = await _exchanges(session, link.id)
        asked: dict[str, list[str]] = {}
        for exchange in exchanges:
            asked.setdefault(exchange.competency or "", []).append(exchange.question)
        units = evidence.earlier_units(dimensions, asked)
        transcript = sections.earlier_transcript([(e.question, e.answer) for e in exchanges])
    return _Source(
        link=link,
        given=given,
        candidate=await session.get(Candidate, link.candidate_id),
        profile=await session.get(Profile, link.profile_id) if link.profile_id else None,
        report=report,
        contract=contract,
        dimensions=dimensions,
        is_paper=paper.is_paper(conversation),
        is_interview=interview.is_interview(conversation),
        conduct=conduct,
        units=tuple(units),
        transcript=transcript,
        projects=evidence.group_projects(await project_evidence_for_skills(session, link.id)),
        join_stay_answers=(
            await session.execute(
                select(JoinStayAnswers.answers_json).where(
                    JoinStayAnswers.job_candidate_link_id == link.id
                )
            )
        ).scalar() or {},
        proctoring=await sections.proctoring(session, link.id),
    )


def _skills(source: _Source) -> list[grading.Skill]:
    """Every skill of the locked contract with Miti's recorded reading. A skill
    the graded report has no line for was never asked about."""
    scores = {(d.category, d.name): d.score for d in source.dimensions}
    return [
        grading.Skill(
            skill.name, skill.bucket, skill.priority,
            None if scores.get((skill.bucket, skill.name)) is None
            else float(scores[(skill.bucket, skill.name)]),
        )
        for skill in source.contract.skills
    ]


def _history(profile: Profile | None) -> tuple[str, ...]:
    """Past roles as the resume states them. No pay."""
    rows = ((profile.parsed_fields_json if profile else None) or {}).get("employment_history") or []
    said = []
    for row in rows[:8]:
        if isinstance(row, Mapping):
            title, company = (evidence.clean(row.get(key), 120) for key in ("title", "company"))
            if title or company:
                said.append(evidence.FromCandidate(
                    " at ".join(part for part in (title, company) if part)
                ))
    return tuple(said)


# ── The parts of one parameter ───────────────────────────────────────────────


def _line(
    line: grading.Line, prose_lines: Mapping[str, Any], *, support: Mapping[str, list],
    outcome: bool, contradicted: bool,
) -> dict[str, Any]:
    if line.assessed:
        finding = prose_lines[line.id]["finding"].strip()
    else:
        finding = sections.NOT_REVIEWED if line.units else sections.NO_EVIDENCE
    rows = evidence.observed_rows(line.units)
    for row in support.get(line.name, ()):
        if contradicted and row["source"] == evidence.SOURCE_RESUME and (
            line.grade == rating.GRADE_NOT
        ):
            row = row | {"status": evidence.STATUS_CONTRADICTORY}
        rows.append(row)
    if outcome:
        rows.insert(0, evidence.row(
            evidence.SOURCE_EMPLOYER, evidence.STATUS_EMPLOYER,
            "The hiring team confirmed this as an expected outcome of the role.",
        ))
    return {"name": line.name, "grade": line.grade, "finding": finding, "evidence": rows}


def _parameter(
    block: grading.Parameter, written: Mapping[str, Any] | None, *,
    support: Mapping[str, list], assumptions: Sequence[str], title: str, level: str,
) -> dict[str, Any]:
    """The contract's parameter: grades from code, words from the model where
    there was evidence to write from."""
    label, purpose = next(
        (name, why) for key, name, why in spec.REPORT_PARAMETERS if key == block.key
    )
    written = written or {}
    lines, remarks = written.get("lines") or {}, written.get("groups") or {}
    contradictions = written.get("contradictions") or []
    contradicted = {entry["line"] for entry in contradictions}
    by_id = {line.id: line for line in block.lines}
    points: dict[str, list[str]] = {standing: [] for standing in evidence.STANDINGS}
    for line in block.lines:
        if line.assessed:
            for standing in line.standings:
                points[standing].append(
                    f"{line.name}: {lines[line.id]['points'][standing].strip()}"
                )
    own_axes = [group for group in block.groups if group.key != spec.OUTCOMES_GROUP]
    if block.key != spec.JOB_REQUIREMENTS:
        chart = [(group.label, group.grade) for group in own_axes]
    elif len(block.lines) > 2:
        chart = [(line.name, line.grade) for line in block.lines[:_CHART_POINTS]]
    else:
        chart = [(group.label, group.grade) for group in block.groups]
    return {
        "key": block.key,
        "label": label,
        "purpose": purpose,
        "grade": block.grade,
        "confidence": block.confidence,
        "coverage": grading.coverage(block),
        "chart": [{"label": name, "grade": grade} for name, grade in chart],
        "groups": [
            {
                "key": group.key,
                "label": group.label,
                "grade": group.grade,
                "remarks": remarks[group.key].strip() if group.score is not None
                else f"Insufficient evidence. Nothing in the assessment could be graded under "
                     f"{group.label}, so it is open and not held against the candidate.",
                "lines": [
                    _line(line, lines, support=support, contradicted=line.id in contradicted,
                          outcome=group.key == spec.OUTCOMES_GROUP)
                    for line in group.lines
                ],
            }
            for group in block.groups
        ],
        **{key: rows[:_POINTS] for key, rows in points.items()},
        "contradictions": [
            f"{by_id[entry['line']].name}: {entry['text'].strip()}" for entry in contradictions
        ],
        "assumptions": [*assumptions, *(t.strip() for t in written.get("assumptions") or [])],
        "remarks": written["remarks"].strip() if written else sections.not_assessed_remarks(
            block.key, title=title, level=level
        ),
        "probes": [p.strip() for p in written["probes"]] if written
        else list(spec.OPEN_PROBES[block.key]),
    }


def _assumptions(source: _Source) -> list[str]:
    """What the whole analysis takes as given because nobody recorded it."""
    said = []
    if source.settings is None or not source.settings.job_grade:
        said.append(
            f"No job level was recorded for this role, so it is read at {source.level} level, "
            "the level its assessment was set for."
        )
    if not source.locked:
        said.append(
            "The V-HINT settings of this job were not locked, so no expected outcomes were "
            "confirmed and none are graded."
        )
    elif not source.given.settings_kept:
        said.append(
            "The job's inputs were not kept when this candidate was matched, so the job level, "
            "the outcomes and the joining and stay inputs are the ones the job had on the day "
            "this analysis was written."
        )
    if not source.is_paper and not source.is_interview:
        said.append(
            "This assessment was a conversation, so each skill is read from its recorded "
            "grading and not from single questions."
        )
    return said


# ── The analysis ─────────────────────────────────────────────────────────────


async def _build(
    session: AsyncSession, source: _Source, activity: ActivityStream | None = None
) -> tuple[dict[str, Any], list[str]]:
    """The finished content and the prompts it used. `activity` hears each
    milestone as it is reached; the writing is the same without it."""
    reached = activity.emit if activity is not None else (lambda kind: None)
    reached(ev.REQUIREMENTS_IDENTIFIED)
    settings, level, title = source.settings, source.level, source.job.title
    today = datetime.now(timezone.utc).date()
    outcomes = [dict(o) for o in settings.outcomes_json] if source.locked else []
    skills = _skills(source)
    must_have_failed = bool(source.report.must_have_failed)
    resume = source.profile.resume_text if source.profile is not None else None
    resume_rows = {s.name: evidence.resume_rows(resume, s.name) for s in skills}
    support_rows = {
        s.name: [
            *resume_rows[s.name], *evidence.project_rows(source.projects.of(s.name), s.name)
        ]
        for s in skills
    }
    leadership = source.contract.leadership
    context = prose.Context(
        brief=prose.Brief(
            title=title,
            level=level,
            role_summary=evidence.clean(source.contract.role_summary, _ROLE_SUMMARY_CHARS),
            leaders_need=tuple(
                text for line in (leadership.context.lines if leadership else ())
                if (text := evidence.clean(line.text))
            ),
            about_the_employer=evidence.clean(source.given.about_the_employer, _EMPLOYER_CHARS),
        ),
        support={
            s.name: prose.Support(
                resume=tuple(evidence.FromCandidate(row["text"]) for row in resume_rows[s.name]),
                projects=tuple(p.for_writer() for p in source.projects.of(s.name)),
            )
            for s in skills
        },
        history=_history(source.profile),
        projects=tuple(source.projects.for_writer()),
        # The longest first: "Project 10" is taken out before "Project 1".
        names=(title, *(s.name for s in skills), *(o["text"] for o in outcomes),
               *sorted(source.projects.ids, key=len, reverse=True)),
    )

    reached(ev.SKILLS_COMPARED)
    tags = await prose.tag(session, brief=context.brief, units=source.units, outcomes=outcomes)
    blocks = [
        grading.requirements(skills, source.units, must_have_failed=must_have_failed),
        *(grading.aligned(key, source.units, tags, skills, outcomes) for key in spec.AXES),
    ]
    compared = facts.compute(
        application=source.link.validation_json,
        profile=source.candidate.profile_form_json if source.candidate else None,
        pay_min_inr=settings.pay_min_inr if settings else None,
        pay_max_inr=settings.pay_max_inr if settings else None,
        joining_window_days=settings.joining_window_days if settings else None,
        work_mode=settings.work_mode if settings else None,
        work_location=settings.work_location if settings else None,
    )
    inputs = settings.join_stay_json if source.locked else None
    readings = likely.readings(source.join_stay_answers, inputs, compared)
    assessed = [block for block in blocks if block.assessed]
    reached(ev.GAPS_IDENTIFIED)
    predicted, *texts = await prose.together(
        prose.joining_and_stay(
            session, title=title, readings=readings, names=context.names
        ),
        *(prose.parameter(session, block, context=context) for block in assessed),
    )
    said = {
        f"{key}.{name}": text for key, reading in predicted.items()
        for name, text in (reading | dict(enumerate(reading["questions"]))).items()
        if isinstance(text, str)
    }
    reached(ev.RECOMMENDATIONS_GENERATED)
    written, said = await prose.settle(
        session, list(zip(assessed, texts)), context=context, said=said
    )
    parameters = [
        _parameter(
            block, written.get(block.key),
            support=support_rows if block.key == spec.JOB_REQUIREMENTS else {},
            assumptions=_assumptions(source) if index == 0 else (),
            title=title, level=level,
        )
        for index, block in enumerate(blocks)
    ]
    result = grading.overall(
        level, blocks, skills, must_have_failed=must_have_failed, conduct=source.conduct
    )
    opening = await prose.overall(
        session, context=context, result=result, blocks=parameters, said=said
    ) if assessed else {
        "narrative": sections.OVERALL_NOT_ASSESSED, "strengths": [], "gaps": [],
        "focus": [spec.OPEN_PROBES[spec.JOB_REQUIREMENTS][0]],
    }
    used = [prose.TAG_PROMPT] if source.units else []
    used += [prose.WRITE_PROMPT, prose.OVERALL_PROMPT] if assessed else []
    used += [prose.JOIN_STAY_PROMPT] if predicted else []
    return {
        "report_version": spec.REPORT_VERSION,
        "from_earlier_assessment": not source.is_paper and not source.is_interview,
        "header": sections.header(source.link, today=today),
        "candidate": sections.candidate_brief(source.candidate, source.link),
        "job": sections.job_brief(source.job, source.given.employer, settings, level),
        "scale": [dict(row) for row in sections.SCALE],
        "overall": {
            "grade": result.grade,
            "recommendation": result.recommendation,
            "narrative": opening["narrative"].strip(),
            "confidence": result.confidence,
            "radar": [
                {"key": p["key"], "label": p["label"], "grade": p["grade"]} for p in parameters
            ],
            **{key: [t["text"].strip() for t in opening[key]] for key in ("strengths", "gaps")},
            "focus": [t.strip() for t in opening["focus"]],
            "must_have_note": result.must_have_note,
            "conduct_note": result.conduct_note,
        },
        "parameters": parameters,
        **{r.key: likely.block(r, predicted.get(r.key)) for r in readings},
        "proctoring": source.proctoring,
        "background": dict(sections.BACKGROUND),
        # The Join and Stay answers last; a private answer shows only its topic.
        "transcript": join_stay.with_transcript(
            source.transcript, source.join_stay_answers, (inputs or {}).get("stay_horizon_years")
        ),
    }, used


async def generate(
    session: AsyncSession, link_id: uuid.UUID, activity: ActivityStream | None = None
) -> VHintAnalysis | None:
    """Write the V-HINT Analysis for one application, or return None when it
    has no graded report yet. One already written for the current settings
    version is returned as it stands. Raises `VHintGenerationFailed` when no
    draft met the rules; nothing is written then."""
    link = await session.get(JobCandidateLink, link_id)
    if link is None:
        return None
    given = await evaluation_cycles.inputs_for(session, link.id)
    version = given.settings_version
    existing = (
        await session.execute(
            select(VHintAnalysis).where(
                VHintAnalysis.job_candidate_link_id == link.id,
                VHintAnalysis.settings_version == version,
            )
        )
    ).scalars().first()
    if existing is not None:
        return existing
    report = (
        await session.execute(
            select(FunctionalSkillsReport).where(FunctionalSkillsReport.job_candidate_link_id == link.id)
        )
    ).scalars().first()
    if report is None:
        return None
    source = await _load(session, link, report, given)
    if activity is not None:
        activity.emit(ev.DOCUMENT_PARSED)
    async with cost_telemetry.record_for(session, tenant_id=link.tenant_id, job_id=link.job_id, link_id=link.id):
        content, prompts = await _build(session, source, activity)
    content = text_rules.plain_facts(content)
    text_rules.assert_writable(content)
    row = VHintAnalysis(
        tenant_id=link.tenant_id,
        job_id=link.job_id,
        job_candidate_link_id=link.id,
        source_report_id=report.id,
        report_version=spec.REPORT_VERSION,
        settings_version=version,
        overall_phrase=content["overall"]["grade"],
        recommendation=content["overall"]["recommendation"],
        content_json=content,
        project_ids_json=dict(source.projects.ids) or None,
        model_id=llm_providers.model_for(prose.TASK_TYPE) if prompts else None,
        prompt_version=";".join(registry.load(name).label for name in prompts) or None,
    )
    if activity is not None:
        activity.emit(ev.RESULTS_RECORDED)
    session.add(row)
    await session.flush()
    # The report is ready: its credits are used in the same transaction, so a
    # report that fails is never charged (final build document, section 11).
    await credits.charge_report(
        session, tenant_id=link.tenant_id, link_id=link.id, job=await session.get(Job, link.job_id)
    )
    logger.info("vhint.analysis_written link_id=%s version=%s", link.id, version)
    return row


# ── Suggestions before the lock ──────────────────────────────────────────────


#: A measure that opens with one of these names a duty, not a result (item 15).
_DUTY_OPENERS = re.compile(
    r"^\s*(manage|managing|handle|handling|coordinate|coordinating|support|supporting|"
    r"assist|assisting|oversee|overseeing|own|ensure|ensuring|work on|working on|"
    r"responsible for|be responsible|lead|leading|drive|driving|perform|performing)\b",
    re.IGNORECASE,
)
_RESULT_DETAIL_WORDS = 40


@dataclass(frozen=True)
class SuggestedResults:
    #: Five agreed results without a target: the company sets every target.
    results: list[dict[str, str]]
    #: Behaviours the sheet named, for the capabilities.
    capabilities: list[str]


async def suggest_outcomes(
    session: AsyncSession, *, job: Job, job_grade: str, kpi_text: str = ""
) -> SuggestedResults:
    """Five agreed results the job will be measured on (build document section
    3): checkable results, never duties, from the job or from the company's
    KRAs, KPIs, OKRs or appraisal sheet (already stripped of names, ratings and
    comments by `job_settings.clean_sheet_text`). The company sets the targets,
    edits and confirms them; nothing is confirmed here."""
    from app.services.vhint import job_settings

    payload: dict[str, Any] = {
        "job": {
            "title": job.title,
            "grade": job_grade,
            "description": _redact(job.jd_markdown, 6000),
        }
    }
    if kpi_text:
        payload["kpis"] = _redact(kpi_text, 8000)

    def check(value: dict) -> list[Defect]:
        rows = value.get("results")
        if not isinstance(rows, list) or len(rows) != spec.OUTCOME_COUNT:
            return [Defect("count", "results", f"return exactly {spec.OUTCOME_COUNT} results")]
        found: list[Defect] = []
        for index, row in enumerate(rows):
            where = f"results[{index}]"
            if not isinstance(row, dict):
                found.append(Defect("missing", where, "return each result as an object"))
                continue
            measure = row.get("measure")
            found += check_text(measure, location=f"{where}.measure", limit=spec.OUTCOME_MAX_WORDS)
            if isinstance(measure, str) and _DUTY_OPENERS.search(measure):
                found.append(Defect(
                    "duty", f"{where}.measure",
                    "write a result that can be checked, not a duty; do not begin with a duty word",
                ))
            for name in ("definition", "how_checked"):
                found += check_text(row.get(name), location=f"{where}.{name}", limit=_RESULT_DETAIL_WORDS)
            if row.get("result_type") not in job_settings.RESULT_TYPES:
                found.append(Defect(
                    "invalid", f"{where}.result_type",
                    f"choose one of: {', '.join(job_settings.RESULT_TYPES)}",
                ))
            if row.get("importance") not in job_settings.IMPORTANCE:
                found.append(Defect(
                    "invalid", f"{where}.importance",
                    f"choose one of: {', '.join(job_settings.IMPORTANCE)}",
                ))
        capabilities = value.get("capabilities", [])
        if not isinstance(capabilities, list):
            found.append(Defect("invalid", "capabilities", "return capabilities as a list of strings"))
        else:
            for index, text in enumerate(capabilities):
                found += check_text(text, location=f"capabilities[{index}]", limit=12)
        return found

    value = await prose.run("vhint_outcomes", OUTCOMES_PROMPT, payload, check, session)
    # Built field by field: a "target" the model wrote anyway is never kept.
    results = [
        {
            "text": str(row["measure"]).strip(),
            "definition": str(row["definition"]).strip(),
            "how_checked": str(row["how_checked"]).strip(),
            "result_type": str(row["result_type"]),
            "importance": str(row["importance"]),
        }
        for row in value["results"]
    ]
    capabilities = [str(text).strip() for text in value.get("capabilities") or []][:5]
    return SuggestedResults(results=results, capabilities=capabilities)


async def suggest_role_offer(
    session: AsyncSession, *, job: Job, job_grade: str | None
) -> dict[str, dict[str, Any]]:
    """The six Join and Stay role offers, suggested from the job title, grade
    and description (spec section 18.3). The hiring manager edits them."""
    payload = {
        "job": {
            "title": job.title,
            "grade": job_grade,
            "description": _redact(job.jd_markdown, 6000),
        }
    }

    def check(value: dict) -> list[Defect]:
        offers = value.get("role_offer")
        if not isinstance(offers, dict) or set(offers) != set(join_stay.DRIVER_KEYS):
            return [Defect(
                "missing", "role_offer",
                f"return role_offer with exactly these keys: {', '.join(join_stay.DRIVER_KEYS)}",
            )]
        try:
            join_stay.merge_inputs({}, {"role_offer": offers})
        except join_stay.JoinStayRefused as exc:
            return [Defect("invalid", "role_offer", str(exc))]
        return [
            defect
            for key, entry in offers.items()
            if entry.get("example")
            for defect in check_text(
                entry["example"], location=f"role_offer.{key}.example",
                limit=join_stay.EXAMPLE_WORD_LIMIT,
            )
        ]

    value = await prose.run("vhint_role_offer", ROLE_OFFER_PROMPT, payload, check, session)
    return join_stay.merge_inputs({}, {"role_offer": value["role_offer"]})["role_offer"]
