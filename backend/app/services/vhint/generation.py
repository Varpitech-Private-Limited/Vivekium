"""Siddhi writes the V-HINT Analysis (Phase 4 plan step 3, spec sections 3 to 13).

WHAT DECIDES WHAT
-----------------
* Grades: code (`vhint.grading`), from Miti's internal item scores on the
  immutable earlier-structure report and Miti's must-have predicate. A model
  never chooses a grade (S-01).
* Facts: code (`vhint.facts`). No model receives pay (A-09).
* The five suggested outcomes (`suggest_outcomes`) and the six Join and Stay
  role offers (`suggest_role_offer`) come from the job description and grade,
  before the lock.
* Join and Stay (spec section 18): grades in code (`vhint.join_stay`); one
  more model call writes its two paragraphs and next-round questions. No pay
  amount and no buy-out limit is sent.
* The model calls go through `llm_router.invoke_llm`, all bounded loops:
  1. `_tag`: which sub-parameter each assessed item tests, and each outcome's
     status (Reached, Not clear, Not reached) from the answers.
  2. `_write`: the summaries, sub-parameter text, probing questions, outcome
     descriptions and the V-HINT remark on each answer, given the grades as
     words. Five calls side by side, one per part (the overall, then A to
     D): the detailed analysis (W-87) is too long for one reply.
  The writing parts and the Join and Stay call run together.
* Text rules (V-05, W-87): every draft is checked by `text_rules`. A draft
  over a maximum, or short of a minimum, goes back to the model with the
  exact rule it broke: regenerated, never truncated, never padded. A draft
  that breaks any other rule after the retries writes NO analysis and raises
  `VHintGenerationFailed`. A draft whose only defects are minimums still
  missed after the retries is written, and every such text is listed in the
  content's `short_sections`: the recorded, visible degradation (rule 6),
  never presented as complete.

Compensation: every free text sent is passed through
`compensation_guard.redact_text`, and the whole payload through `strip_keys`.
Registered in `tests/test_ctc_never_in_prompt.py` with a canary.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import llm_providers
from app.models.assessment import (
    AssessmentConversation,
    AssessmentMessage,
    CandidateQuestion,
    FunctionalSkillsReport,
    JobCompetency,
    ReportDimension,
)
from app.models.candidate import Candidate, JobCandidateLink
from app.models.job import Job
from app.models.project import EVIDENCE_READY_STATUSES, CandidateProject
from app.models.vhint import JobVHintSettings, JoinStayAnswers, VHintAnalysis
from app.prompts import registry
from app.services import agent_loop, compensation_guard, llm_router, rating
from app.services.vhint import facts, grading, join_stay, spec, text_rules
from app.services.vhint.text_rules import check_join_stay, check_probes, check_text

logger = logging.getLogger(__name__)

TASK_TYPE = "report_synthesis"
TAG_PROMPT = "vhint_tagging"
WRITE_PROMPT = "vhint_writing"
OUTCOMES_PROMPT = "vhint_outcomes"
ROLE_OFFER_PROMPT = "vhint_role_offer"
JOIN_STAY_PROMPT = "vhint_join_stay"

#: Bounds on what one prompt carries.
_MAX_EXCHANGES = 40
_MAX_ANSWER_CHARS = 800

#: The writing parts, one call each (W-87).
_WRITE_PARTS: tuple[str, ...] = ("overall", *spec.PARAMETER_KEYS)
#: Bounds on one detailed-prose loop. The largest reply (Parameter A: a
#: summary of 675 words and six sub-parameter texts of 200, with the remarks)
#: is about five thousand generated tokens by the loop's estimate, so three
#: attempts need more than the background budget of twelve thousand. The
#: deadline lets a slow attempt still be followed by a corrective one; the
#: prose loops run side by side, so the task stays inside the long worker's
#: limit (infra/modules/functions, worker-long).
_PROSE_TOKEN_BUDGET = 24_000
_PROSE_DEADLINE = 420.0

_CATEGORY_SUB = {"must_have": spec.MUST_HAVE_SUB, "nice_to_have": spec.NICE_TO_HAVE_SUB}


class VHintGenerationFailed(RuntimeError):
    """No draft met the rules within the loop's budget. Nothing was written."""


@dataclass(frozen=True)
class Exchange:
    id: str
    question: str
    answer: str
    competency: str | None
    category: str | None


def _redact(text: Any, limit: int | None = None) -> str:
    cleaned = compensation_guard.redact_text(str(text or ""))
    return cleaned[:limit] if limit else cleaned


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


async def _invoke(prompt: str, payload: dict[str, Any], reflection: str, session: AsyncSession) -> dict:
    messages = [
        {"role": "system", "content": registry.render(prompt)},
        {"role": "user", "content": json.dumps(compensation_guard.strip_keys(payload), ensure_ascii=False)},
    ]
    if reflection:
        messages.append({"role": "user", "content": reflection})
    raw = await llm_router.invoke_llm(
        TASK_TYPE, messages, response_format_json=True, session=session
    )
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("the reply was not a JSON object")
    return parsed


async def _run(
    name: str, execute, evaluate, *, prose: bool = False, short: list[str] | None = None
) -> dict:
    """One bounded loop; `prose` gives it the detailed-prose bounds. With
    `short`, when no draft met every rule, the draft whose ONLY defects are
    missed minimums (the fewest, the latest on a tie) is returned and each
    such location is appended to `short`, the record the content carries.
    Any other failure raises."""
    best: list[tuple[dict, tuple[agent_loop.Defect, ...]]] = []

    def judged(value: dict) -> agent_loop.Critique:
        critique = evaluate(value)
        if (
            short is not None
            and not critique.ok
            and critique.defects
            and all(d.type == text_rules.TOO_SHORT for d in critique.defects)
            and (not best or len(critique.defects) <= len(best[0][1]))
        ):
            best[:] = [(value, critique.defects)]
        return critique

    result = await agent_loop.run_loop(
        name=name,
        execute=execute,
        evaluate=judged,
        fallback=None,
        max_attempts=agent_loop.BACKGROUND_ATTEMPTS,
        deadline_seconds=_PROSE_DEADLINE if prose else agent_loop.BACKGROUND_DEADLINE,
        max_generated_tokens=(
            _PROSE_TOKEN_BUDGET if prose else agent_loop.BACKGROUND_TOKEN_BUDGET
        ),
    )
    if not result.degraded and result.value is not None:
        return result.value
    if best:
        value, defects = best[0]
        short.extend(d.location for d in defects)
        logger.warning(
            "vhint.short_sections name=%s attempts=%d locations=%s",
            name, result.attempts, [d.location for d in defects],
        )
        return value
    raise VHintGenerationFailed(
        f"{name}: no draft met the rules after {result.attempts} attempt(s): "
        f"{'; '.join(result.reasons[:5]) or result.error or 'no reason recorded'}"
    )


async def _together(*calls):
    """Run the loops side by side; the first failure cancels the rest, so no
    model call keeps running for an analysis that will not be written."""
    tasks = [asyncio.ensure_future(call) for call in calls]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for running in tasks:
            running.cancel()


async def _tag(
    session: AsyncSession,
    *,
    job_title: str,
    job_grade: str,
    to_tag: dict[str, ReportDimension],
    outcomes: list[dict[str, str]],
    exchanges: list[Exchange],
) -> dict:
    payload = {
        "job": {"title": job_title, "grade": job_grade},
        "sub_parameters": {key: spec.SUB_LABELS[key] for key in spec.TAGGABLE_SUBS},
        "items": [
            {
                "id": item_id,
                "name": dim.name,
                "description": _redact(dim.description),
                "remark": _redact(dim.remark),
            }
            for item_id, dim in to_tag.items()
        ],
        "outcomes": [{"id": o["id"], "text": _redact(o["text"])} for o in outcomes],
        "evidence": [
            {"question": _redact(e.question), "answer": _redact(e.answer, _MAX_ANSWER_CHARS)}
            for e in exchanges[:_MAX_EXCHANGES]
        ],
    }

    async def execute(reflection: str) -> dict:
        return await _invoke(TAG_PROMPT, payload, reflection, session)

    def evaluate(value: dict) -> agent_loop.Critique:
        defects: list[agent_loop.Defect] = []
        tags = value.get("tags") if isinstance(value.get("tags"), dict) else {}
        for item_id in to_tag:
            if tags.get(item_id) not in spec.TAGGABLE_SUBS:
                defects.append(agent_loop.Defect(
                    "tag", f"tags.{item_id}",
                    f"tag {item_id} with one key from sub_parameters",
                ))
        statuses = value.get("outcomes") if isinstance(value.get("outcomes"), dict) else {}
        for outcome in outcomes:
            if statuses.get(outcome["id"]) not in spec.OUTCOME_STATUSES:
                defects.append(agent_loop.Defect(
                    "status", f"outcomes.{outcome['id']}",
                    f"give {outcome['id']} one status: Reached, Not clear or Not reached",
                ))
        return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()

    return await _run("vhint_tagging", execute, evaluate)


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _part_defects(
    part: str, value: dict, *, outcome_ids: list[str], qa_ids: list[str]
) -> list[agent_loop.Defect]:
    """The rules for one writing part, at the locations `text_rules` names the
    finished content by (W-87 minimums; V-05 and V-07 maximums)."""
    if part == "overall":
        return check_text(
            value.get("overall_summary"), location="overall_summary",
            minimum=spec.SUMMARY_MIN_WORDS,
        ) + check_text(
            value.get("expected_at_grade"), location="expected_at_grade",
            limit=spec.EXPECTED_AT_GRADE_WORD_LIMIT,
        )
    found = check_text(
        value.get("summary"), location=f"parameters.{part}.summary", minimum=spec.SUMMARY_MIN_WORDS
    )
    found += check_probes(value.get("probes"), location=f"parameters.{part}.probes")
    if part == "D":
        texts = _as_dict(value.get("outcomes"))
        for outcome_id in outcome_ids:
            found += check_text(
                texts.get(outcome_id), location=f"parameters.D.outcomes.{outcome_id}",
                minimum=spec.DESCRIPTION_MIN_WORDS,
            )
        return found
    subs = _as_dict(value.get("sub"))
    for sub_key, _ in spec.SUB_PARAMETERS[part]:
        found += check_text(
            subs.get(sub_key), location=f"parameters.{part}.sub.{sub_key}",
            minimum=spec.SUB_MIN_WORDS,
        )
    remarks = _as_dict(value.get("qa_remarks"))
    for qa_id in qa_ids:
        found += check_text(
            remarks.get(qa_id), location=f"qa_remarks.{qa_id}", limit=spec.REMARK_WORD_LIMIT
        )
    return found


async def _write(
    session: AsyncSession,
    *,
    job_title: str,
    job_grade: str,
    grades: grading.Grades,
    items: list[tuple[ReportDimension, str]],
    outcomes: list[dict[str, str]],
    qa: dict[str, list[Exchange]],
    short: list[str] | None = None,
) -> dict:
    """The prose, in five calls side by side (W-87), returned in one shape:
    overall_summary, expected_at_grade, parameters A to D, qa_remarks.
    `short` collects the texts written short of a minimum (see `_run`); None
    makes a missed minimum a failure like any other rule."""

    def word(value: str | None) -> str:
        return value or spec.NOT_ASSESSED

    parameters = {
        key: {
            "label": spec.PARAMETER_LABELS[key],
            "grade": word(grades.parameter[key]),
            "sub_parameters": [
                {
                    "key": sub_key,
                    "label": label,
                    "grade": word(grades.sub[sub_key]),
                    "items": [
                        {"name": dim.name, "remark": _redact(dim.remark)}
                        for dim, tagged in items if tagged == sub_key
                    ],
                }
                for sub_key, label in spec.SUB_PARAMETERS[key]
            ],
        }
        for key in ("A", "B", "C")
    } | {
        "D": {
            "label": spec.PARAMETER_LABELS["D"],
            "grade": word(grades.parameter["D"]),
            "outcomes": [
                {"id": o["id"], "text": _redact(o["text"]), "status": o["status"]}
                for o in outcomes
            ],
        }
    }
    rows = {
        key: [
            {"id": e.id, "parameter": key, "question": _redact(e.question),
             "answer": _redact(e.answer, _MAX_ANSWER_CHARS)}
            for e in exchanges
        ]
        for key, exchanges in qa.items()
    }
    every_row = [row for key_rows in rows.values() for row in key_rows]
    base = {
        "job": {"title": job_title, "grade": job_grade},
        "overall": {"phrase": grades.phrase, "recommendation": grades.recommendation},
    }
    outcome_ids = [o["id"] for o in outcomes]

    async def part(name: str) -> dict:
        own = name in qa
        payload = base | {
            "part": name,
            # The overall and D read the whole analysis; A to C their own.
            "parameters": parameters if name == "overall" else {name: parameters[name]},
            "qa": rows[name] if own else every_row,
        }
        qa_ids = [row["id"] for row in rows[name]] if own else []

        async def execute(reflection: str) -> dict:
            return await _invoke(WRITE_PROMPT, payload, reflection, session)

        def evaluate(value: dict) -> agent_loop.Critique:
            defects = _part_defects(name, value, outcome_ids=outcome_ids, qa_ids=qa_ids)
            return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()

        return await _run(
            f"vhint_writing_{name.lower()}", execute, evaluate, prose=True, short=short
        )

    overall, *blocks = await _together(*(part(name) for name in _WRITE_PARTS))
    by_key = dict(zip(spec.PARAMETER_KEYS, blocks))
    return {
        "overall_summary": overall["overall_summary"],
        "expected_at_grade": overall["expected_at_grade"],
        "parameters": by_key,
        "qa_remarks": {
            row["id"]: by_key[key]["qa_remarks"][row["id"]] for key in qa for row in rows[key]
        },
    }


async def suggest_outcomes(
    session: AsyncSession, *, job: Job, job_grade: str, kpi_text: str = ""
) -> list[str]:
    """Five outcomes the job will be judged on (spec section 6, steps 1 and 2):
    from the job, or condensed from the attached KPIs or KRAs. The hiring
    manager edits and confirms them; nothing is locked here."""
    payload: dict[str, Any] = {
        "job": {
            "title": job.title,
            "grade": job_grade,
            "description": _redact(job.jd_markdown, 6000),
        }
    }
    if kpi_text:
        payload["kpis"] = _redact(kpi_text, 8000)

    async def execute(reflection: str) -> dict:
        return await _invoke(OUTCOMES_PROMPT, payload, reflection, session)

    def evaluate(value: dict) -> agent_loop.Critique:
        rows = value.get("outcomes")
        if not isinstance(rows, list) or len(rows) != spec.OUTCOME_COUNT:
            return agent_loop.reject_defects(agent_loop.Defect(
                "count", "outcomes", f"return exactly {spec.OUTCOME_COUNT} outcomes"
            ))
        defects = [
            defect
            for index, text in enumerate(rows)
            for defect in check_text(text, location=f"outcomes[{index}]", limit=spec.OUTCOME_MAX_WORDS)
        ]
        return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()

    return [str(t).strip() for t in (await _run("vhint_outcomes", execute, evaluate))["outcomes"]]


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

    async def execute(reflection: str) -> dict:
        return await _invoke(ROLE_OFFER_PROMPT, payload, reflection, session)

    def evaluate(value: dict) -> agent_loop.Critique:
        offers = value.get("role_offer")
        if not isinstance(offers, dict) or set(offers) != set(join_stay.DRIVER_KEYS):
            return agent_loop.reject_defects(agent_loop.Defect(
                "missing", "role_offer",
                f"return role_offer with exactly these keys: {', '.join(join_stay.DRIVER_KEYS)}",
            ))
        try:
            join_stay.merge_inputs({}, {"role_offer": offers})
        except join_stay.JoinStayRefused as exc:
            return agent_loop.reject_defects(agent_loop.Defect("invalid", "role_offer", str(exc)))
        defects = [
            defect
            for key, entry in offers.items()
            if entry.get("example")
            for defect in check_text(
                entry["example"], location=f"role_offer.{key}.example",
                limit=join_stay.EXAMPLE_WORD_LIMIT,
            )
        ]
        return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()

    value = await _run("vhint_role_offer", execute, evaluate)
    return join_stay.merge_inputs({}, {"role_offer": value["role_offer"]})["role_offer"]


async def _join_stay_section(
    session: AsyncSession,
    *,
    answers: dict[str, Any],
    job_title: str,
    inputs: dict[str, Any],
    pay_fit: str | None,
    short: list[str] | None = None,
) -> dict[str, Any]:
    """The Join and Stay section (spec section 18.5). Grades from code; the
    paragraphs and questions from one model call, checked and regenerated.
    `short` as in `_write`."""
    join = join_stay.grade_join(
        answers, inputs, pay_fit=pay_fit, today=datetime.now(timezone.utc).date()
    )
    stay = join_stay.grade_stay(answers, inputs)
    stay_line = join_stay.stay_line(inputs["stay_horizon_years"])
    own_words = join_stay.own_words(answers)

    def words(key: str) -> str | None:
        text = (join_stay.answered(answers, key) or {}).get("text")
        return _redact(text) if text else None

    # Words only: no pay amount, no buy-out limit (A-09).
    payload = {
        "job": {"title": job_title},
        "join": {
            "line": join_stay.JOIN_LINE,
            "grade": join.grade,
            "facts": [fact.word for fact in join.facts],
            "reason_looking_now": words("reason_looking_now"),
            "interest_in_role": words("interest_in_role"),
        },
        "stay": {
            "line": stay_line,
            "grade": stay.grade,
            "facts": [fact.word for fact in stay.facts],
            "drivers": [{"label": d["label"], "fit": d["fit"]} for d in stay.drivers],
            "own_words": _redact(own_words) if own_words else None,
            "want_next_3_years": words("want_next_3_years"),
            "leave_in_first_year": words("leave_in_first_year"),
            "past_jobs": [
                {"employer": _redact(row["employer"]), "from": row["from"], "to": row["to"],
                 "reason": _redact(row["reason"])}
                for row in join_stay.tenure_rows(answers)
            ],
            "manager_notes": [
                _redact(inputs[key]) for key in ("past_leavers_note", "retention_note")
                if inputs.get(key)
            ],
        },
    }

    async def execute(reflection: str) -> dict:
        return await _invoke(JOIN_STAY_PROMPT, payload, reflection, session)

    def evaluate(value: dict) -> agent_loop.Critique:
        defects = check_join_stay(
            value.get("join_paragraph"), value.get("stay_paragraph"),
            value.get("next_round_questions"), location="",
        )
        return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()

    prose = await _run("vhint_join_stay", execute, evaluate, prose=True, short=short)
    return {
        "title": join_stay.TITLE,
        "footnote": join_stay.FOOTNOTE,
        "join": {
            "line": join_stay.JOIN_LINE,
            "grade": join.grade,
            "paragraph": prose["join_paragraph"].strip(),
        },
        "stay": {
            "line": stay_line,
            "grade": stay.grade,
            "paragraph": prose["stay_paragraph"].strip(),
            "own_words": own_words,
            "drivers": list(stay.drivers),
            "tenure": join_stay.tenure_rows(answers),
            "next_round_questions": [q.strip() for q in prose["next_round_questions"]],
        },
    }


def _first_questions(grades: grading.Grades, probes: dict[str, list[str]]) -> list[str]:
    """Three questions from the weakest parameters first (spec section 7)."""

    def rank(key: str) -> int:
        grade = grades.parameter[key]
        return -1 if grade is None else -rating.PARAMETER_GRADES.index(grade)

    ordered = sorted(spec.PARAMETER_KEYS, key=rank)
    return [probes[key][0] for key in ordered if probes[key]][:3]


def _requirements(settings: JobVHintSettings) -> dict[str, str]:
    def rupees(amount: int | None) -> str | None:
        return None if amount is None else f"Rs. {amount:,}"

    low, high = rupees(settings.pay_min_inr), rupees(settings.pay_max_inr)
    pay = f"{low} to {high}" if low and high else (low or high or facts.NOT_SET)
    window = (
        facts.NOT_SET if settings.joining_window_days is None
        else f"Within {settings.joining_window_days} days"
    )
    mode = settings.work_mode or facts.NOT_SET
    if settings.work_mode and settings.work_location:
        mode = f"{settings.work_mode}, {settings.work_location}"
    return {"pay_range": pay, "joining_window": window, "work_mode_location": mode}


async def _proof(
    session: AsyncSession, candidate_id: uuid.UUID, assessed_at: datetime
) -> dict[str, Any]:
    """Proofs (spec section 7, V-19): a GitHub repository or ZIP file the
    candidate attached (S-30), read before the assessment ended, so the
    questions Vaada asked were written from it. Never read by grading: an
    attached proof adds the note and nothing else; none shows nothing."""
    attached = await session.scalar(
        select(
            exists().where(
                CandidateProject.candidate_id == candidate_id,
                CandidateProject.status.in_(sorted(EVIDENCE_READY_STATUSES)),
                CandidateProject.processed_at <= assessed_at,
            )
        )
    )
    return {"attached": True, "note": spec.PROOF_NOTE} if attached else {"attached": False, "note": None}


async def generate(session: AsyncSession, link_id: uuid.UUID) -> VHintAnalysis | None:
    """Write the V-HINT Analysis for one application, or return None when it
    is not due (no locked settings, no source report) or already written for
    the current settings version. Raises `VHintGenerationFailed` when no draft
    met the rules; nothing is written then."""
    link = await session.get(JobCandidateLink, link_id)
    if link is None:
        return None
    settings = (
        await session.execute(select(JobVHintSettings).where(JobVHintSettings.job_id == link.job_id))
    ).scalars().first()
    if settings is None or settings.locked_at is None:
        return None
    existing = (
        await session.execute(
            select(VHintAnalysis).where(
                VHintAnalysis.job_candidate_link_id == link.id,
                VHintAnalysis.settings_version == settings.version,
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
    job = await session.get(Job, link.job_id)
    candidate = await session.get(Candidate, link.candidate_id)
    dims = list(
        (
            await session.execute(
                select(ReportDimension)
                .where(ReportDimension.report_id == report.id)
                .order_by(ReportDimension.category, ReportDimension.ordinal)
            )
        ).scalars().all()
    )
    exchanges = await _exchanges(session, link.id)
    outcomes = [dict(o) for o in settings.outcomes_json]

    ids = {f"i{index + 1}": dim for index, dim in enumerate(dims)}
    to_tag = {item_id: dim for item_id, dim in ids.items() if dim.category not in _CATEGORY_SUB}
    tagged = await _tag(
        session, job_title=job.title, job_grade=settings.job_grade,
        to_tag=to_tag, outcomes=outcomes, exchanges=exchanges,
    )
    item_subs = [
        (dim, _CATEGORY_SUB.get(dim.category) or tagged["tags"][item_id])
        for item_id, dim in ids.items()
    ]
    for outcome in outcomes:
        outcome["status"] = tagged["outcomes"][outcome["id"]]

    grades = grading.compute(
        job_grade=settings.job_grade,
        items=[
            grading.Item(dim.name, sub, None if dim.score is None else float(dim.score))
            for dim, sub in item_subs
        ],
        outcome_statuses=[o["status"] for o in outcomes],
        must_have_failed=bool(report.must_have_failed),
    )

    sub_by_name = {dim.name: sub for dim, sub in item_subs}
    qa: dict[str, list[Exchange]] = {key: [] for key in ("A", "B", "C")}
    for exchange in exchanges:
        sub = _CATEGORY_SUB.get(exchange.category or "") or sub_by_name.get(exchange.competency or "")
        if sub is not None:
            qa[spec.SUB_PARENT[sub]].append(exchange)

    fact_block = facts.compute(
        application=link.validation_json,
        profile=candidate.profile_form_json if candidate else None,
        pay_min_inr=settings.pay_min_inr,
        pay_max_inr=settings.pay_max_inr,
        joining_window_days=settings.joining_window_days,
        work_mode=settings.work_mode,
        work_location=settings.work_location,
    ) | {"requirements": _requirements(settings)}
    proof = await _proof(session, link.candidate_id, report.synthesized_at)
    prompts = [TAG_PROMPT, WRITE_PROMPT]
    #: Every text written short of its minimum (W-87), recorded in the content.
    short: list[str] = []

    def writing():
        return _write(
            session, job_title=job.title, job_grade=settings.job_grade, grades=grades,
            items=item_subs, outcomes=outcomes, qa=qa, short=short,
        )

    # A job locked before Join and Stay has no inputs: no section (build
    # decision 4).
    if join_stay.is_complete(settings.join_stay_json):
        answers = (
            await session.execute(
                select(JoinStayAnswers.answers_json).where(
                    JoinStayAnswers.job_candidate_link_id == link.id
                )
            )
        ).scalar() or {}
        prose, section = await _together(
            writing(),
            _join_stay_section(
                session, answers=answers, job_title=job.title, inputs=settings.join_stay_json,
                pay_fit=fact_block["expected_pay"]["vs_requirement"], short=short,
            ),
        )
        prompts.append(JOIN_STAY_PROMPT)
    else:
        prose, section = await writing(), None

    def word(value: str | None) -> str:
        return value or spec.NOT_ASSESSED

    parameters: dict[str, Any] = {}
    for key in ("A", "B", "C"):
        block = prose["parameters"][key]
        parameters[key] = {
            "label": spec.PARAMETER_LABELS[key],
            "grade": word(grades.parameter[key]),
            "emphasis": grades.emphasis[key],
            "summary": block["summary"],
            "sub": [
                {
                    "key": sub_key,
                    "label": label,
                    "grade": word(grades.sub[sub_key]),
                    "text": block["sub"][sub_key],
                    **({"evidence": grades.evidence[sub_key]} if sub_key in spec.PIE_SUBS else {}),
                }
                for sub_key, label in spec.SUB_PARAMETERS[key]
            ],
            "probes": block["probes"],
        }
    parameters["A"]["expected_at_grade"] = prose["expected_at_grade"]
    d_block = prose["parameters"]["D"]
    parameters["D"] = {
        "label": spec.PARAMETER_LABELS["D"],
        "grade": word(grades.parameter["D"]),
        "emphasis": grades.emphasis["D"],
        "summary": d_block["summary"],
        "outcomes": [
            {
                "id": o["id"], "text": o["text"], "source": o.get("source", "edited"),
                "status": o["status"], "description": d_block["outcomes"][o["id"]],
            }
            for o in outcomes
        ],
        "probes": d_block["probes"],
    }
    probes = {key: parameters[key]["probes"] for key in spec.PARAMETER_KEYS}
    content = {
        "report_version": spec.REPORT_VERSION,
        "report_type": spec.REPORT_TYPE,
        "job": {
            "title": job.title,
            "grade": settings.job_grade,
            "emphasis": grades.emphasis,
            "locked_at": settings.locked_at.isoformat(),
        },
        "candidate": {"name": candidate.full_name if candidate else None},
        "overall": {
            "phrase": grades.phrase,
            "recommendation": grades.recommendation,
            "summary": prose["overall_summary"],
            "focus": grades.focus,
            "first_questions": _first_questions(grades, probes),
            "must_have_cap_applied": grades.must_have_cap_applied,
        },
        "parameters": parameters,
        "proof": proof,
        "facts": fact_block,
        "qa": {
            key: [
                {"question": e.question, "answer": e.answer,
                 "v_hint_remark": prose["qa_remarks"][e.id]}
                for e in rows
            ]
            for key, rows in qa.items()
        },
    }
    if section is not None:
        content[join_stay.SECTION_KEY] = section
    # Empty when every text met its minimum. The screen and the PDF read it to
    # mark a text as shorter than the detailed analysis requires.
    content[text_rules.SHORT_SECTIONS] = sorted(short)
    text_rules.assert_writable(content)
    row = VHintAnalysis(
        tenant_id=link.tenant_id,
        job_id=link.job_id,
        job_candidate_link_id=link.id,
        source_report_id=report.id,
        report_version=spec.REPORT_VERSION,
        settings_version=settings.version,
        overall_phrase=grades.phrase,
        recommendation=grades.recommendation,
        content_json=content,
        model_id=llm_providers.model_for(TASK_TYPE),
        prompt_version=";".join(registry.load(name).label for name in prompts),
    )
    session.add(row)
    await session.flush()
    logger.info("vhint.analysis_written link_id=%s version=%s", link.id, settings.version)
    return row
