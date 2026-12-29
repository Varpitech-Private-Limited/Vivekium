"""Agent D writes the V-HINT Analysis, version 5.0: the Version 14 report
(Final Build Document sections 4, 7, 8 and 13D).

WHAT DECIDES WHAT
-----------------
* The checklist, the floor of honesty, every check on a draft, how grades
  combine and gate 3: code (`vhint.analysis`, `vhint.grades`).
* Each sub-parameter's grade word, proof level, source and remark, and the
  words of the summary page: Agent D (`vhint.prose.analyse`), one call for
  each part, side by side, and one for the summary page.
* The header, the meaning of the grades, Conversation notes facts, Expects and
  offers, and Questions and answers: code (`vhint.sections`), from the records.
* Joining and staying: decided in code (`vhint.join_stay`, `vhint.likely`), worded by a model
  that is never told anything about pay (A-09).
* Background verification: read live when the report is opened (`reading`).

The job, its settings and the employer are read through one reader,
`evaluation_cycles.inputs_for`. An application no cycle kept settings for still
gets its report, from the locked skills contract, stored under version 0.

A run that cannot release a report raises: `VHintGenerationFailed` when no
draft met the rules, `ReportNotReleased` when gate 3 refused it. Nothing is
written then, the run is recorded failed, the report reads "Report failed" and
the hiring team may press Try again (`api.vhint`, `POST /links/{id}/retry`).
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
)
from app.models.candidate import Candidate, JobCandidateLink, Profile
from app.models.job import Job
from app.models.vhint import JoinStayAnswers, VHintAnalysis
from app.prompts import registry
from app.schemas.vhint_report_v14 import REPORT_VERSION
from app.services import (
    assessment_contract,
    compensation_guard,
    conversation_guardrails,
    cost_telemetry,
    credits,
    evaluation_cycles,
)
from app.services.activity import events as ev
from app.services.assessment_conversation import coverage
from app.services.activity.stream import ActivityStream
from app.services.agent_loop import Defect
from app.services.miti import interview, paper
from app.services.vhint import (
    analysis,
    evidence,
    facts,
    grades,
    job_settings,
    join_stay,
    likely,
    prose,
    sections,
    spec,
    text_rules,
)
from app.services.vhint.analysis import Asked
from app.services.vhint.prose import VHintGenerationFailed
from app.services.vhint.text_rules import check_text

__all__ = [
    "ReportNotReleased", "SuggestedResults", "VHintGenerationFailed", "generate", "suggest_outcomes",
    "suggest_role_offer",
]

logger = logging.getLogger(__name__)

OUTCOMES_PROMPT = "vhint_outcomes"
ROLE_OFFER_PROMPT = "vhint_role_offer"

_ROLE_SUMMARY_CHARS = 1500
_EMPLOYER_CHARS = 1200
_RESUME_CHARS = 6000
_ANSWER_CHARS = 4000

class ReportNotReleased(RuntimeError):
    """Gate 3 refused the report: an item without its grade and reason, or one
    that was asked and could not be graded. Nothing was written."""


def _redact(text: Any, limit: int | None = None) -> str:
    cleaned = compensation_guard.redact_text(str(text or ""))
    return cleaned[:limit] if limit else cleaned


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
    conversation: AssessmentConversation
    asked: tuple[Asked, ...]
    join_stay_answers: dict[str, Any]
    events: tuple[tuple[str, int | None, Mapping[str, Any]], ...]
    #: Abuse or an attempt to direct the AI, as a fact; it changes no grade.
    conduct: str | None = None
    #: The level suggested from the duties (section 2), as the job keeps it.
    suggested_level: str | None = None
    #: The coverage ledger of an AI interview that kept one; None otherwise.
    ledger: Mapping[str, Any] | None = None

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


    @property
    def flags(self) -> dict[str, Any]:
        """How the conversation ran, as the coverage ledger states it: the
        code-reading sentence and extra time (section 5)."""
        return coverage.report_flags(
            self.ledger, extra_time_minutes=getattr(self.conversation, "extra_time_minutes", None)
        )


async def _messages(session: AsyncSession, conversation_id: uuid.UUID) -> list[Any]:
    return list((
        await session.execute(
            select(AssessmentMessage)
            .where(AssessmentMessage.conversation_id == conversation_id)
            .order_by(AssessmentMessage.ordinal)
        )
    ).scalars())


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


def _screened(text: str) -> str:
    """What a model may read of a candidate's text: screened for injection,
    the one rule every engine's answers pass."""
    return conversation_guardrails.inspect_answer(text).sanitized.strip()


#: The label of a question by the first sub-parameter it covered.
_COVERED_KIND = {
    coverage.MUST_HAVE: "Must-have", coverage.NICE_TO_HAVE: "Nice-to-have",
    coverage.CAPABILITY: "Capability", coverage.AI_SKILLS: "AI skills",
    coverage.FUNCTION_AREA: "Functional", coverage.BUSINESS_AREA: "Business match",
    coverage.AGREED_RESULT: "Performance", coverage.AFTER_JOINING: "Performance",
}


def _group(item_id: str) -> str:
    """The ledger group of an item id (`coverage.build_items`)."""
    head = item_id.split(":", 1)[0]
    return {"business": coverage.BUSINESS_AREA, "functional": coverage.FUNCTION_AREA,
            "ai_skills": coverage.AI_SKILLS, "result": coverage.AGREED_RESULT,
            "join": coverage.JOIN, "stay": coverage.STAY}.get(head, "")


def split_extras(joined: str, count: int) -> list[str]:
    """The neutralised extra turns of one question, one per follow-up. The
    interview keeps them in order, a blank line apart (`turns.revised_answer`);
    when the split does not give one per follow-up (an answer that itself had a
    blank line), each follow-up reads them all rather than any being lost."""
    if count <= 1:
        return [joined] * count
    parts = joined.split("\n\n")
    return parts if len(parts) == count else [joined] * count


def asked_from(
    items: Sequence[Mapping[str, Any]], skills: Mapping[int, tuple[str | None, str | None]],
    modes: Mapping[int, str], stored: Mapping[int, tuple[str, str, bool]] | None = None,
    covers: Mapping[int, tuple[str, ...]] | None = None,
) -> list[Asked]:
    """The stored questions as the report numbers them: every main question
    and every follow-up its own line, in ask order. `skills` is the skill name
    and bucket a question was prepared for, by its transcript number. `stored`
    is an AI interview's neutralised (main, extra, held) answers by number:
    what Agent D reads in place of the words shown. `covers` is the coverage
    ledger's sub-parameter ids each question covered, by number: with it, a
    question is labelled by what it covered, not by the competency it was filed
    under."""
    out: list[Asked] = []
    kinds = {bucket: kind for bucket, _, _, kind in analysis.REQUIREMENT_GROUPS}
    for item in items:
        number = item["number"]
        skill, bucket = skills.get(number, (None, None))
        covered = tuple((covers or {}).get(number, ()))
        answer = "" if item.get("answer") == evidence.NO_RESPONSE else str(item.get("answer") or "")
        follow_ups = list(item.get("follow_ups") or [])
        if not follow_ups and item.get("extra_question"):
            follow_ups = [{"question": item["extra_question"], "answer": item.get("extra_answer")}]
        shown = ["" if f.get("answer") == evidence.NO_RESPONSE else str(f.get("answer") or "")
                 for f in follow_ups]
        if number in (stored or {}):
            main_said, joined, held = (stored or {})[number]
            extras_said = split_extras(joined, len(follow_ups))
        else:
            main_said, held = _screened(answer), False
            extras_said = [_screened(text) for text in shown]
        ref = f"Q{len(out) + 1}"
        mode = modes.get(number, "Typed")
        kind = _COVERED_KIND.get(_group(covered[0]), "Question") if covered else kinds.get(bucket or "", "Question")
        out.append(Asked(ref, None if covers else skill, str(item["question"]), answer.strip(), mode,
                         kind, said=main_said, held=held, covers=covered))
        for follow_up, text, said in zip(follow_ups, shown, extras_said):
            out.append(Asked(f"Q{len(out) + 1}", None if covers else skill, str(follow_up["question"]),
                             text.strip(), mode, "Follow-up", parent=ref, said=said, held=held,
                             covers=covered))
    return out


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
    skills: dict[Any, tuple[str | None, str | None]] = {s.id: (s.name, s.bucket) for s in contract.skills}
    by_name = {s.name: s.bucket for s in contract.skills}
    modes: dict[int, str] = {}
    neutral: dict[int, tuple[str, str, bool]] = {}
    covers: dict[int, tuple[str, ...]] | None = None
    ledger = conversation.coverage_json or None
    conduct = None
    if interview.is_interview(conversation):
        conduct = (await interview.conduct(session, conversation.id)).note()
        questions = interview.issued(conversation, await _questions(session, link.id))
        answers = await _answers(session, conversation.id)
        transcript = sections.interview_transcript(questions, answers, await _messages(session, conversation.id))
        numbered = {q.ordinal: skills.get(q.competency_id, (None, None)) for q in questions}
        for q in questions:
            record = answers.get(str(q.id))
            stored_json = getattr(record, "answer_json", None) or {}
            modes[q.ordinal] = "Voice" if stored_json.get("input") in ("voice", "mixed") else "Typed"
            main, extra = interview.answer_text(record)
            neutral[q.ordinal] = (
                main, extra, stored_json.get(interview.NEEDS_REVIEW) == interview.REVIEW_NOT_ASSESSED,
            )
        if ledger is not None:
            # What each question covered, as the ledger recorded it (section 4).
            covers = {
                q.ordinal: tuple(
                    item["id"] for item in coverage.items(ledger) if str(q.id) in item.get("question_ids", [])
                )
                for q in questions
            }
    elif paper.is_paper(conversation):
        questions = await _questions(session, link.id)
        answers = await _answers(session, conversation.id)
        transcript = sections.paper_transcript(questions, answers, await evidence.cases(session, link.id))
        numbered = {n: skills.get(q.competency_id, (None, None)) for n, q in enumerate(questions, 1)}
    else:
        exchanges = await _exchanges(session, link.id)
        transcript = sections.earlier_transcript([(e.question, e.answer) for e in exchanges])
        numbered = {n: (e.competency, by_name.get(e.competency or "")) for n, e in enumerate(exchanges, 1)}
    items = [item for section in transcript["sections"] for item in section["items"]]
    return _Source(
        link=link,
        given=given,
        candidate=await session.get(Candidate, link.candidate_id),
        profile=await session.get(Profile, link.profile_id) if link.profile_id else None,
        report=report,
        contract=contract,
        conversation=conversation,
        asked=tuple(asked_from(items, numbered, modes, neutral, covers)),
        ledger=ledger if covers is not None else None,
        join_stay_answers=(
            await session.execute(
                select(JoinStayAnswers.answers_json).where(
                    JoinStayAnswers.job_candidate_link_id == link.id
                )
            )
        ).scalar() or {},
        events=tuple(await sections.recorded_events(session, link.id)),
        conduct=conduct,
        suggested_level=(await job_settings.level_record(session, link.job_id))["suggested_level"],
    )


@dataclass(frozen=True)
class Exchange:
    question: str
    answer: str
    competency: str | None


async def _exchanges(session: AsyncSession, link_id: uuid.UUID) -> list[Exchange]:
    """The base question-and-answer pairs of an earlier conversation, in ask
    order. A follow-up reuses its parent's question key and is skipped."""
    conversation = (
        await session.execute(
            select(AssessmentConversation).where(AssessmentConversation.job_candidate_link_id == link_id)
        )
    ).scalars().first()
    if conversation is None:
        return []
    competencies = {
        str(question_id): name
        for question_id, name in (
            await session.execute(
                select(CandidateQuestion.id, JobCompetency.name)
                .join(JobCompetency, JobCompetency.id == CandidateQuestion.competency_id)
                .where(CandidateQuestion.job_candidate_link_id == link_id)
            )
        ).all()
    }
    out: list[Exchange] = []
    seen: set[str] = set()
    pending: Any = None
    for message in await _messages(session, conversation.id):
        if join_stay.is_join_stay_message(message.question_key):
            # Join and Stay turns are not evidence; a private answer is never quoted.
            continue
        if message.speaker == "agent":
            pending = message
            continue
        if pending is None:
            continue
        key = pending.question_key or ""
        if key and key not in seen:
            seen.add(key)
            out.append(Exchange(pending.content, message.content, competencies.get(key)))
        pending = None
    return out


def _history(profile: Profile | None) -> list[evidence.FromCandidate]:
    """Past roles as the resume states them. No pay."""
    rows = ((profile.parsed_fields_json if profile else None) or {}).get("employment_history") or []
    said = []
    for row in rows[:8]:
        if isinstance(row, Mapping):
            title, company = (evidence.clean(row.get(key), 120) for key in ("title", "company"))
            if title or company:
                said.append(evidence.FromCandidate(" at ".join(p for p in (title, company) if p)))
    return said


# ── Agent D ──────────────────────────────────────────────────────────────────


def _brief(source: _Source) -> dict[str, Any]:
    leadership = source.contract.leadership
    return prose.Brief(
        title=source.job.title,
        level=source.level,
        role_summary=evidence.clean(source.contract.role_summary, _ROLE_SUMMARY_CHARS),
        leaders_need=tuple(
            text for line in (leadership.context.lines if leadership else ())
            if (text := evidence.clean(line.text))
        ),
        about_the_employer=evidence.clean(source.given.about_the_employer, _EMPLOYER_CHARS),
    ).payload()


HELD_ANSWER = "This answer was held and is not graded."
NO_ANSWER = "No answer was given."


def _for_model(question: Asked) -> str:
    """The answer as Agent D reads it: neutralised, never a held one."""
    if question.held:
        return HELD_ANSWER
    if not question.said:
        return NO_ANSWER
    return evidence.FromCandidate(evidence.clean(question.said, _ANSWER_CHARS))


def base_payload(source: _Source, outcomes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What every call of Agent D is told. Candidate text is marked as such,
    so it is screened and never read as an instruction."""
    resume = source.profile.resume_text if source.profile is not None else None
    return {
        "job": _brief(source),
        "agreed_results": [{"key": f"result_{n}", "text": o["text"]} for n, o in enumerate(outcomes, 1)],
        "resume_study": {
            "history": _history(source.profile),
            "resume": evidence.FromCandidate(evidence.clean(resume, _RESUME_CHARS)),
        },
        "questions": [
            {"ref": q.ref, "kind": q.kind, "follows": q.parent, "mode": q.mode,
             "question": q.question, "answer": _for_model(q)}
            for q in source.asked
        ],
    }


async def write_part(
    session: AsyncSession, base: Mapping[str, Any], key: str, specs: Sequence[analysis.Spec],
    known: Mapping[str, Asked], *, said: Mapping[str, str] | None = None,
    leave: Sequence[str] = (), deadline: float = prose.PART_DEADLINE,
) -> analysis.Kept:
    label, purpose = next((lbl, why) for k, lbl, why in analysis.PARTS if k == key)
    answers = [q.answer for q in known.values() if q.answer]
    kept = analysis.Kept(specs=specs, part=key, known=known, answers=answers, said=dict(said or {}))
    if not specs:
        return kept
    payload = {
        "task": "part",
        **base,
        "part": {
            "key": key, "label": label, "purpose": purpose,
            "items": [
                {"key": s.key, "name": s.name, "kind": s.kind, "linked": list(s.linked),
                 **({"meaning": s.meaning} if s.meaning else {})}
                for s in specs
            ],
        },
    }
    if leave:
        payload["already_written"] = list(leave)
    await prose.analyse(session, f"vhint_analysis_{key}", payload, kept.take, deadline=deadline)
    return kept


def _block(key: str, kept: analysis.Kept, after_asked: bool = True) -> dict[str, Any]:
    """One part as the report shows it, its grades combined in code."""
    label, purpose = next((lbl, why) for k, lbl, why in analysis.PARTS if k == key)
    items = [analysis.settle_item(s, kept.items[s.key], kept.known) for s in kept.specs]
    missing: tuple[str, ...] = ()
    if key == analysis.JOB_REQUIREMENTS:
        groups, result = analysis.requirement_groups(items)
        grade, missing = result.grade, result.missing
    else:
        groups = analysis.area_groups(key, items)
        grade = grades.part([i["grade"] for i in items])
    fields = kept.fields
    after = None
    if key == analysis.PERFORMANCE_OUTCOMES and items:
        written = fields.get("after_joining") or {}
        # The ledger may say no question reached it: then it is not graded.
        allowed = grades.after_joining(str(written.get("grade")), grade) if after_asked else grades.NOT_ENOUGH
        graded = allowed != grades.NOT_ENOUGH
        reason = "Not enough to read it from" if after_asked else grades.NOT_ASKED
        refs, _ = analysis.cited(written.get("source"), kept.known)
        after = {
            "grade": allowed,
            "proof": written.get("proof") if graded else None,
            "source": ", ".join(refs) if graded else "",
            "remark": str(written.get("remark") or "").strip() if graded
            else analysis.not_graded_line("Performance after joining", reason),
            "reason": None if graded else reason,
        }
    quote = fields.get("quote")
    return {
        "key": key,
        "label": label,
        "purpose": purpose,
        "grade": grade,
        "groups": groups,
        "remark": str(fields.get("remark") or "").strip() if kept.specs else analysis.NO_RESULTS,
        "quote": quote.strip() if isinstance(quote, str) and quote.strip() else None,
        "note": (analysis.RESULTS_NOTE if items else analysis.NO_RESULTS)
        if key == analysis.PERFORMANCE_OUTCOMES else None,
        "items": items,
        "resume_claims": [
            {name: str(claim[name]).strip() for name in ("claim", "answers", "result")}
            for claim in fields.get("resume_claims") or []
        ] if key == analysis.JOB_REQUIREMENTS else [],
        "after_joining": after,
        "questions": [str(q).strip() for q in fields.get("questions") or []],
        "proof": grades.proof_middle([i["proof"] for i in items]) if grade != grades.NOT_ENOUGH else None,
        "_missing": missing,
    }


def _ledger_rows(
    parts: Sequence[Mapping[str, Any]], specs: Mapping[str, Sequence[analysis.Spec]],
    readings: Sequence[likely.Reading], written: Mapping[str, Any],
) -> dict[str, dict[str, Any]]:
    """What the report wrote for every ledger sub-parameter, for gate 3
    (`coverage.coverage_complete_for_report`)."""
    rows: dict[str, dict[str, Any]] = {}
    for part in parts:
        ids = {s.key: s.ledger_id for s in specs[part["key"]]}
        for item in part["items"]:
            rows[ids[item["key"]]] = {
                "grade": item["grade"], "reason": item["reason"], "proof_level": item["proof"],
                "source": item["source"], "remark": item["remark"],
            }
        if part["after_joining"] is not None:
            after = part["after_joining"]
            rows[analysis.AFTER_JOINING_ID] = {
                "grade": after["grade"], "reason": after["reason"], "proof_level": after["proof"],
                "source": after["source"], "remark": after["remark"],
            }
    # No agreed results, so no Performance after joining to read.
    rows.setdefault(analysis.AFTER_JOINING_ID, {"grade": grades.NOT_ENOUGH, "reason": analysis.NO_RESULTS})
    for reading in readings:
        side = "join" if reading.key == likely.JOINING else "stay"
        for check in likely.block(reading, written.get(reading.key))["checks"]:
            rows[f"{side}:{check['key']}"] = {
                "grade": check["grade"], "reason": check["reason"], "proof_level": grades.ONLY_STATED,
                "source": "Join and Stay answers", "remark": check["reason"],
            }
    return rows


def _missing_note(names: Sequence[str]) -> str | None:
    if not names:
        return None
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    if len(names) == 1:
        return (f"{listed} has no grade, so Job requirements cannot be above High until it is "
                "asked in the interview.")
    return (f"{listed} have no grade, so Job requirements reads Not enough information until "
            "they are asked in the interview.")


async def _summary(
    session: AsyncSession, base: Mapping[str, Any], parts: Sequence[Mapping[str, Any]],
    notes: Sequence[Mapping[str, str]], offers: Sequence[Mapping[str, str]], said: Mapping[str, str],
    answers: Sequence[str],
) -> dict[str, Any]:
    kept: dict[str, Any] = {}

    def take(draft: Any) -> list[Defect]:
        defects = analysis.summary_defects(draft, answers=answers, said=said)
        if not defects:
            kept.update(draft)
        return defects

    payload = {
        "task": "summary",
        **base,
        "parts": [
            {"label": p["label"], "grade": p["grade"], "remark": p["remark"],
             "items": [{"name": i["name"], "grade": i["grade"], "proof": i["proof"]} for i in p["items"]]}
            for p in parts
        ],
        "conversation_facts": list(notes),
        # Pay is left out: code writes that row, and no amount reaches a model
        # (A-09). What the candidate stated is marked as theirs and screened.
        "expects_and_offers": [
            {"point": row["point"], "offers": row["offers"], "result": row["result"],
             "expects": evidence.FromCandidate(evidence.clean(row["expects"]))}
            for row in offers if row["point"] != "Pay"
        ],
    }
    await prose.analyse(session, "vhint_analysis_summary", payload, take, deadline=prose.SUMMARY_DEADLINE)
    return kept


def _join_stay(readings: Sequence[likely.Reading], written: Mapping[str, Any]) -> dict[str, Any]:
    """The Join and Stay block: grades and the fourteen checks decided in code
    (`join_stay.grade`), the remarks and questions worded by a model that is
    never told pay or a private answer (`likely`)."""
    blocks = [likely.block(r, written.get(r.key)) for r in readings]

    def one(block: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "label": block["title"], "grade": block["grade"], "remark": block["remark"],
            "checks": [{"label": c["label"], "grade": c["grade"], "reason": c["reason"]}
                       for c in block["checks"]],
            "survey": block["survey"],
            "proof": grades.ONLY_STATED if block["grade"] in grades.GRADES else None,
        }

    join, stay = blocks
    questions = list(dict.fromkeys([*join["questions"], *stay["questions"]]))
    return {"note": join_stay.FOOTNOTE, "join": one(join), "stay": one(stay),
            "questions": questions[: spec.PROBE_MAX]}


async def _build(
    session: AsyncSession, source: _Source, activity: ActivityStream | None = None
) -> tuple[dict[str, Any], list[str]]:
    """The finished content and the prompts it used. `activity` hears each
    milestone as it is reached; the writing is the same without it."""
    reached = activity.emit if activity is not None else (lambda kind: None)
    settings, level, title = source.settings, source.level, source.job.title
    today = datetime.now(timezone.utc).date()
    outcomes = [dict(o) for o in settings.outcomes_json] if source.locked else []
    skills = [analysis.Skill(s.name, s.bucket, str(s.id)) for s in source.contract.skills]
    specs = analysis.checklist(skills, outcomes, source.asked, source.ledger)
    known = {q.ref: q for q in source.asked}
    answers = [q.answer for q in source.asked if q.answer]
    reached(ev.REQUIREMENTS_IDENTIFIED)

    compared = facts.compute(
        application=source.link.validation_json,
        profile=source.candidate.profile_form_json if source.candidate else None,
        pay_min_inr=settings.pay_min_inr if settings else None,
        pay_max_inr=settings.pay_max_inr if settings else None,
        joining_window_days=settings.joining_window_days if settings else None,
        work_mode=settings.work_mode if settings else None,
        work_location=settings.work_location if settings else None,
        parsed_fields=source.profile.parsed_fields_json if source.profile else None,
    )
    inputs = settings.join_stay_json if source.locked else None
    years = (inputs or {}).get("stay_horizon_years")
    readings = likely.readings(source.join_stay_answers, inputs, compared)
    base = base_payload(source, outcomes)
    names = (title, *(s.name for s in skills), *(o["text"] for o in outcomes))
    reached(ev.SKILLS_COMPARED)
    written_js, *kepts = await prose.together(
        prose.joining_and_stay(session, title=title, readings=readings, names=names),
        *(write_part(session, base, key, specs[key], known) for key in analysis.PART_KEYS),
    )
    # Written side by side, so none knew what the others say: a part that
    # repeats an earlier one is written once more with that text to stay off.
    said: dict[str, str] = {
        f"join_stay.{key}.remark": str(entry.get("remark") or "") for key, entry in written_js.items()
    }
    for index, kept in enumerate(kepts):
        clashes = text_rules.said_twice(kept.texts(), said)
        if clashes:
            logger.info("vhint.part_rewritten key=%s clashes=%d", kept.part, len(clashes))
            kepts[index] = kept = await write_part(
                session, base, kept.part, kept.specs, known, said=said,
                leave=tuple(dict.fromkeys(kept.texts()[d.location] for d in clashes
                                          if d.location in kept.texts())),
                deadline=prose.REWRITE_DEADLINE,
            )
        said |= kept.texts()
    after_item = coverage.by_id(source.ledger or {}).get(analysis.AFTER_JOINING_ID)
    after_asked = after_item is None or after_item.get("mark") != coverage.NOT_ASKED
    parts = [_block(key, kept, after_asked) for key, kept in zip(analysis.PART_KEYS, kepts)]
    reached(ev.GAPS_IDENTIFIED)

    job_line = sections.job(source.job, source.given.employer, settings, level, source.suggested_level)
    offers = sections.expects_offers(compared, job_line)
    started, finished = source.conversation.started_at, source.conversation.completed_at
    minutes = round((finished - started).total_seconds() / 60) if started and finished else None
    notes = sections.notes(
        source.events, [q.mode for q in source.asked if q.parent is None], minutes, source.conduct,
        source.flags["extra_time_sentence"],
    )
    summary = await _summary(session, base, parts, notes, offers, said, answers)

    reached(ev.RECOMMENDATIONS_GENERATED)
    blocked = analysis.gate_three(parts)
    if source.ledger is not None:
        blocked += coverage.coverage_complete_for_report(
            source.ledger, _ledger_rows(parts, specs, readings, written_js)
        )
    if blocked:
        raise ReportNotReleased("; ".join(blocked[:10]))
    requirements = parts[0]
    overall = grades.overall([p["grade"] for p in parts], requirements["grade"])
    missing = requirements.pop("_missing")
    for part in parts:
        part.pop("_missing", None)
        for item in part["items"]:
            item.pop("_asked", None)
    content = {
        "report_version": REPORT_VERSION,
        "earlier_format": False,
        "header": sections.header(source.link, today=today),
        "candidate": sections.candidate(source.candidate, title=title, level=level),
        "job": job_line,
        "scale": sections.scale(),
        "summary": {
            "overall": overall,
            "parts": [{"key": p["key"], "label": p["label"], "grade": p["grade"]} for p in parts],
            "remark": summary["remark"].strip(),
            "strengths": [str(t).strip() for t in summary["strengths"]],
            "confirm": [str(t).strip() for t in summary["confirm"]],
            "missing_note": _missing_note(missing),
            "coverage_note": source.flags["code_reading_sentence"],
        },
        "parts": parts,
        "join_stay": _join_stay(readings, written_js),
        "expects_offers": offers,
        "first_90_days": [
            {name: str(row[name]).strip() for name in ("period", "support", "agree")}
            for row in summary["first_90_days"]
        ],
        # Read live when the report is opened (`reading.background_section`).
        "background": {"status": "", "employers": [], "remark": "", "note": ""},
        "conversation_notes": {
            "note": sections.NOTES_NOTE, "facts": notes,
            "remark": summary["conversation_remark"].strip(), "identity": sections.IDENTITY,
            "conduct": source.conduct,
        },
        "clarity": {
            "grade": summary["clarity"]["grade"], "remark": summary["clarity"]["remark"].strip(),
            "proof": grades.SHOWN if summary["clarity"]["grade"] in grades.GRADES else None,
        },
        # The Join and Stay answers last, J-numbered; a private one shows only its topic.
        "questions_answers": {"note": sections.QA_NOTE, "items": [
            *sections.answers(source.asked),
            *sections.join_stay_answers(join_stay.employer_items(source.join_stay_answers, years)),
        ]},
    }
    used = [prose.ANALYSIS_PROMPT] + ([prose.JOIN_STAY_PROMPT] if written_js else [])
    return content, used


async def generate(
    session: AsyncSession, link_id: uuid.UUID, activity: ActivityStream | None = None
) -> VHintAnalysis | None:
    """Write the V-HINT Analysis for one application, or return None when it
    has no graded report yet. One already written for the current settings
    version is returned as it stands. Raises `VHintGenerationFailed` or
    `ReportNotReleased` when no report may be released; nothing is written."""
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
    text_rules.assert_writable(content)
    row = VHintAnalysis(
        tenant_id=link.tenant_id,
        job_id=link.job_id,
        job_candidate_link_id=link.id,
        source_report_id=report.id,
        report_version=REPORT_VERSION,
        settings_version=version,
        overall_phrase=content["summary"]["overall"],
        recommendation=spec.NO_RECOMMENDATION,
        content_json=content,
        project_ids_json=None,
        model_id=llm_providers.model_for(prose.TASK_TYPE),
        prompt_version=";".join(registry.load(name).label for name in prompts),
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
