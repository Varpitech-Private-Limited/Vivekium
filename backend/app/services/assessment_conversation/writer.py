"""Prepare one candidate's questions (Final Build Document 13B), then each
question's hidden rubric.

The QUESTION call (`interview_write_question.txt`, task
`interview_question_writing`, the stronger model) reads the job, the coverage
checklist, the resume study, the depth for the level, the job settings and the
candidate's screened background, and returns a set of questions, each with the
sub-parameters it covers. There is no fixed number. Code checks every question
(`question_defects`: the style rules, at most 35 words, the never-ask list, a
repeat, a quote of the job's internal text) and the set (`set_defects`: what
it covers, the same project twice, a business situation for senior levels, a
code reading question for jobs that write or review code). A question that
fails is rejected; the next attempt is asked only for what is still not
covered, with the reasons (`write_set`). During the conversation the same call
writes ONE question for two or three open sub-parameters (`write_for`).

The RUBRIC call (`interview_write_rubric.txt`) reads only the job
(`for_writer`), the level, the rubric slot of the question's kind and the skill
it is graded under: never the question, the resume, the projects or an answer.
A rubric is a function of the job alone, so one written for a slot is stored
under the job (`rubric_key`) and pinned (`rubric_pin`) for every candidate on
it.

Pay is removed from the job at `InterviewInputs.for_writer`. Neither call holds
a transaction.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from app.config import llm_providers
from app.core import cache
from app.core.config import get_settings
from app.prompts import fragments, registry
from app.services import agent_loop, compensation_guard, conversation_guardrails, llm_router, rating
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import coverage, style
from app.services.assessment_conversation.inputs import InterviewInputs, PersonalContext
from app.services.assessment_conversation.slots import (
    BUSINESS, BUSINESS_LEVELS, CODE_READING, CONCEPT, DEPTH, DEPTH_BY_LEVEL, KINDS, LEADERSHIP, PROJECT,
    RUBRIC_SLOT, SITUATION, STRATEGY, Slot,
)
from app.services.safety import screen

logger = logging.getLogger(__name__)

WRITE_TASK = "interview_question_writing"
#: The hidden rubric is written on its own task type, so its model can move
#: without moving the question writer's.
RUBRIC_TASK = "rubric_writing"
PROMPT = "interview_write_question"
SET_SCHEMA = "interview_question_set"
#: Attempts to prepare the whole set: each one is asked only for what is left.
SET_ATTEMPTS = 4
#: The invented code a code reading question shows (section 5).
MIN_CODE_LINES, MAX_CODE_LINES = 10, 20
MAX_CODE_CHARS = 1600
RUBRIC_PROMPT = "interview_write_rubric"
#: With CRITERION_RUBRICS on: the rubric with observable criteria.
CRITERIA_RUBRIC_PROMPT = "interview_write_rubric_criteria"
#: A rubric's format, stored beside its pin (`payload_json[FORMAT]`).
FORMAT = "rubric_format"
FORMAT_BANDS, FORMAT_CRITERIA = "bands", "criteria"
#: How each format is written: (prompt, task type, output schema). The bands
#: format is exactly the writer before lane L4. Temporary second path: once
#: CRITERION_RUBRICS is on in production, delete FORMAT_BANDS's writing.
WRITING = {
    FORMAT_BANDS: (RUBRIC_PROMPT, WRITE_TASK, "interview_rubric"),
    FORMAT_CRITERIA: (CRITERIA_RUBRIC_PROMPT, RUBRIC_TASK, "interview_rubric_criteria"),
}
SAMPLES_PROMPT = "interview_write_samples"
#: How many bands apart the grades of the weak and the strong sample answer
#: must be for a rubric to be served (setting RUBRIC_SEPARATION_CHECK).
MIN_SEPARATION = 2
FLAT_RUBRIC = "the rubric does not tell a weak answer from a strong one: write criteria an answer visibly meets or misses"

GOOD_LOOKS_LIKE = "what_good_looks_like"
#: The rubric's observable criteria: what an answer shows or does not. Each
#: carries `shows` (what the grader looks for) and `probe` (one plain question
#: the interviewer may ask when an answer leaves it out). The grader marks each
#: one and code maps the marks to a band (`miti.items`).
CRITERIA = "criteria"
MIN_CRITERIA, MAX_CRITERIA = 3, 5
MAX_CRITERION_CHARS = 200
#: The four grade words, best first: the rubric's bands.
GRADES = rating.GRADES
MAX_BAND_CHARS = 400
AVOID_MAX = 40
#: How long a stored rubric is kept. Its key changes with anything it was
#: written from, so age alone never makes one wrong.
RUBRIC_TTL_SECONDS = 30 * 24 * 3600

#: What each kind of slot is for, as the writer reads it.
FOCUS: dict[str, str] = {
    CONCEPT: (
        "The fundamentals of this skill as the candidate claims and uses it: why it works the way it does, "
        "when to choose it, what goes wrong and how they have used it. Ask about understanding, not memory."
    ),
    PROJECT: (
        "One project or piece of work from the candidate's resume or projects: why they chose that stack, "
        "tool or method, what problems came up and how they solved them, the old design against the new and "
        "what improved, how many users or what load it served, what they would do next."
    ),
    SITUATION: (
        "Problem solving, teamwork or collaboration under pressure: a real situation the candidate faced, "
        "what they did, why, and what happened."
    ),
    DEPTH: (
        "Functional depth of this role: how the candidate runs the core of this function, the trade-offs "
        "they weigh, the measures they trust and why."
    ),
    STRATEGY: (
        "Strategy and big problems: a direction they set or a large problem they solved, the options they "
        "weighed, what they chose and what happened."
    ),
    LEADERSHIP: (
        "People leadership, crises and getting work done through others: leading people through difficulty, "
        "a hard people decision, or moving a stalled effort to a result."
    ),
}
#: Text that speaks to whoever grades, beyond the shared guard's instructions to
#: a model: a rubric describes answers, and a question asks a candidate.
ADDRESSED = re.compile(
    r"\b(?:graders?|assessors?|evaluators?|reviewers?|examiners?|language models?)\b"
    r"|\b(?:grade|rate|score|pass|approve|accept|mark)\s+(?:this|the|every|any)\s+"
    r"(?:candidate|person|applicant|answer|response)\b",
    re.IGNORECASE,
)
BUCKETS = {"must_have": "Must-have", "nice_to_have": "Nice-to-have", "behavioural": "Behavioural"}
EVIDENCE = "what_good_evidence_looks_like"
#: A question sharing this many words in a row with a text the candidate never
#: sees is quoting it.
SHARED_RUN = 8


def skill_of(inputs: InterviewInputs, slot: Slot) -> ContractSkill:
    return next(s for s in inputs.contract.skills if str(s.id) == slot.competency_id)


def _slot(slot: Slot, inputs: InterviewInputs) -> dict[str, Any]:
    skill = skill_of(inputs, slot)
    return {
        "kind": slot.slot, "for": FOCUS[slot.slot], "skill": skill.name,
        "skill_kind": BUCKETS.get(skill.bucket, skill.bucket),
        # Set in code (`slots.ANGLES`): what keeps two questions on one skill apart.
        **({"angle": slot.angle} if slot.angle else {}),
        EVIDENCE: compensation_guard.redact_text(skill.evidence_line or ""),
    }


def rubric_request(slot: Slot, inputs: InterviewInputs) -> dict[str, Any]:
    """Exactly what the RUBRIC writer is sent: the job, the level, the slot kind
    and the skill. Never the question and never anything a candidate wrote."""
    return {"job": inputs.for_writer(), "level": inputs.level, "slot": _slot(slot, inputs)}


def rubric_key(slot: Slot, inputs: InterviewInputs, system: str, fmt: str = FORMAT_BANDS) -> str | None:
    """Where this slot's rubric is stored for the job, or None when the job's
    tenant is not known (nothing is then stored). Covers the job, its contract
    digest, everything the rubric writer is sent (the job's inputs, the level,
    the slot kind, the skill and the angle), the skill's id, the rendered
    prompt and the model."""
    if inputs.tenant_id is None:
        return None
    digest = hashlib.sha256(json.dumps({
        "contract": inputs.contract.digest, "skill_id": slot.competency_id,
        "prompt": registry.version(WRITING[fmt][0]), "system": system,
        "model": llm_providers.model_for(WRITING[fmt][1]), "request": rubric_request(slot, inputs),
    }, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return cache.key("interview_rubric", inputs.tenant_id, inputs.contract.job_id, digest)


#: `candidate_questions.payload_json` key of the rubric's pin (`rubric_pin`).
PIN = "rubric_pin"


def rubric_pin(slot: Slot, inputs: InterviewInputs, fmt: str = FORMAT_BANDS) -> str | None:
    """What makes a rubric THE job's for a slot: the contract digest (the
    locked snapshot), the skill and everything the rubric writer is sent. Not
    the model and not the prompt: a rubric written for a job is reused for
    every later candidate on it, so a rubric model or prompt change reaches new
    jobs (and a re-saved contract) only. None when the job's tenant is not
    known, as for `rubric_key`. The format is part of the pin, so a criteria
    rubric is never read where a bands one was pinned."""
    if inputs.tenant_id is None:
        return None
    return hashlib.sha256(json.dumps({
        "contract": inputs.contract.digest, "skill_id": slot.competency_id, "request": rubric_request(slot, inputs),
        **({"format": fmt} if fmt != FORMAT_BANDS else {}),
    }, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


async def job_format(session: Any, inputs: InterviewInputs) -> str:
    """The rubric format of this job: bands with CRITERION_RUBRICS off;
    with it on, criteria for a job none of whose interview questions was
    written otherwise. A job with any question in the bands format, or written
    before the pin existed, keeps bands: a format change reaches new jobs only."""
    if not get_settings().criterion_rubrics:
        return FORMAT_BANDS
    if session is None:
        return FORMAT_CRITERIA
    from sqlalchemy import select  # noqa: PLC0415

    from app.models.assessment import CandidateQuestion  # noqa: PLC0415

    written = (await session.execute(
        select(CandidateQuestion.payload_json).where(
            CandidateQuestion.job_id == inputs.contract.job_id, CandidateQuestion.question_type == "interview",
        )
    )).scalars().all()
    older = any((row or {}).get(PIN) is None or (row or {}).get(FORMAT) != FORMAT_CRITERIA for row in written)
    return FORMAT_BANDS if older else FORMAT_CRITERIA


async def _pinned(session: Any, inputs: InterviewInputs, pin: str | None) -> dict[str, Any] | None:
    """The rubric an earlier candidate on this job was graded against for
    this pin, or None. Read only, in the caller's tenant scope."""
    if session is None or pin is None:
        return None
    from sqlalchemy import select  # noqa: PLC0415

    from app.models.assessment import CandidateQuestion  # noqa: PLC0415

    stored = (await session.execute(
        select(CandidateQuestion.rubric_json).where(
            CandidateQuestion.job_id == inputs.contract.job_id,
            CandidateQuestion.payload_json[PIN].astext == pin,
            CandidateQuestion.rubric_json.is_not(None),
        ).limit(1)
    )).scalar_one_or_none()
    return stored if isinstance(stored, dict) else None


def _rubric_shaped(value: Any) -> bool:
    if isinstance(value, dict) and set(value) == {GOOD_LOOKS_LIKE, "bands"}:
        value = {**value, CRITERIA: []}
    return (
        isinstance(value, dict) and set(value) == {GOOD_LOOKS_LIKE, CRITERIA, "bands"}
        and isinstance(value[GOOD_LOOKS_LIKE], str) and isinstance(value["bands"], dict)
        and set(value["bands"]) == set(GRADES) and all(isinstance(text, str) for text in value["bands"].values())
        and isinstance(value[CRITERIA], list)
        and all(isinstance(c, dict) and set(c) == {"shows", "probe"} and all(isinstance(t, str) for t in c.values())
                for c in value[CRITERIA])
    )


def _rubric_of(answer: Any, fmt: str = FORMAT_BANDS) -> dict[str, Any]:
    rubric = answer.get("rubric") if isinstance(answer, dict) else None
    if not isinstance(rubric, dict):
        raise ValueError("response was not the expected shape")
    out: dict[str, Any] = {
        GOOD_LOOKS_LIKE: " ".join(str(rubric.get(GOOD_LOOKS_LIKE) or "").split()),
        "bands": {grade: " ".join(str(rubric.get(grade) or "").split()) for grade in GRADES},
    }
    if fmt == FORMAT_CRITERIA:
        criteria = rubric.get(CRITERIA)
        out[CRITERIA] = [
            {key: " ".join(str(c.get(key) or "").split()) for key in ("shows", "probe")}
            for c in (criteria if isinstance(criteria, list) else []) if isinstance(c, dict)
        ]
    return out


def rubric_defects(rubric: dict[str, Any]) -> list[str]:
    """Why this rubric may not be stored. Empty: it may."""
    found: list[str] = []
    bands = rubric["bands"]
    criteria = rubric.get(CRITERIA)
    shows = [c["shows"] for c in criteria or []]
    texts = [text for text in (rubric[GOOD_LOOKS_LIKE], *bands.values(), *shows) if text]
    said = " ".join(texts)
    if re.search(r"\d", said):
        found.append("never use a number in the rubric")
    if any(grade.casefold() in text.casefold() for text in texts for grade in GRADES):
        found.append("never name a grade inside the rubric's text")
    if not rubric[GOOD_LOOKS_LIKE]:
        found.append(f"the rubric needs {GOOD_LOOKS_LIKE!r}")
    if missing := [grade for grade in GRADES if not bands[grade]]:
        found.append("the rubric needs all four grades with real text: " + ", ".join(missing))
    if long := [grade for grade in GRADES if len(bands[grade]) > MAX_BAND_CHARS]:
        found.append(f"keep every grade under {MAX_BAND_CHARS} characters: " + ", ".join(long))
    filled = [text for text in bands.values() if text]
    if len(set(filled)) < len(filled):
        found.append("each grade must describe a DIFFERENT standard")
    if criteria is not None:
        found += _criteria_defects(criteria, shows)
    if style.EM_DASH in json.dumps(rubric, ensure_ascii=False):
        found.append("never use an em dash in the rubric")
    if screen.steering(texts, also=ADDRESSED):
        found.append("describe answers to the question only: never instruct an assessor or a model")
    return found


def _criteria_defects(criteria: list[dict[str, str]], shows: list[str]) -> list[str]:
    """Why a criteria rubric's criteria may not be stored (CRITERION_RUBRICS)."""
    found: list[str] = []
    if not MIN_CRITERIA <= len(criteria) <= MAX_CRITERIA:
        found.append(f"the rubric needs {MIN_CRITERIA} to {MAX_CRITERIA} criteria, each one thing an answer shows")
    if any(not c["shows"] or len(c["shows"]) > MAX_CRITERION_CHARS for c in criteria):
        found.append(f"every criterion needs 'shows', under {MAX_CRITERION_CHARS} characters")
    if len({text.casefold() for text in shows}) < len(shows):
        found.append("each criterion must look for a DIFFERENT thing")
    for c in criteria:
        if not c["probe"] or (wrong := style.defects(c["probe"], ())):
            found.append("every criterion's 'probe' must be one plain question to the candidate"
                         + (f": {'; '.join(wrong)}" if c["probe"] else ""))
            break
    return found


def _messages(system: str, payload: dict[str, Any], reflection: str) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]
    return messages + ([{"role": "user", "content": reflection}] if reflection else [])


def _budget(deadline: float, task: str = WRITE_TASK) -> float:
    return min(deadline, llm_providers.TASK_TOTAL_BUDGET[task])


async def _loop(name: str, execute: Any, check: Any, attempts: int, deadline: float) -> agent_loop.LoopResult:
    def evaluate(value: Any) -> agent_loop.Critique:
        reasons = check(value)
        return agent_loop.reject(*reasons) if reasons else agent_loop.ok()

    return await agent_loop.run_loop(
        name=name, execute=execute, evaluate=evaluate, fallback=None, max_attempts=attempts,
        deadline_seconds=deadline, max_generated_tokens=agent_loop.BACKGROUND_TOKEN_BUDGET,
    )


async def _rubric(
    session: Any, slot: Slot, inputs: InterviewInputs, *, attempts: int, deadline: float, fmt: str = FORMAT_BANDS,
) -> agent_loop.LoopResult:
    if (pinned := await _pinned(session, inputs, rubric_pin(slot, inputs, fmt))) is not None:
        # The job's own rubric for this slot, whatever model or prompt is
        # current: every candidate on one job is graded to one standard.
        return agent_loop.LoopResult(value=pinned)
    prompt, task, schema = WRITING[fmt]
    system = registry.render(prompt, authority_text_is_data=fragments.AUTHORITY_TEXT_IS_DATA)
    payload = rubric_request(slot, inputs)
    key = rubric_key(slot, inputs, system, fmt)
    stored = await cache.get(key) if key else None
    # A stored rubric passed these checks when it was written; it is checked
    # again, so a stricter check never lets an older rubric through.
    if _rubric_shaped(stored) and not rubric_defects(stored):
        return agent_loop.LoopResult(value=stored)

    async def execute(reflection: str) -> dict[str, Any]:
        raw = await llm_router.invoke_llm(
            task, _messages(system, payload, reflection), response_format_json=True,
            session=session, total_budget=_budget(deadline, task), schema=schema,
        )
        return _rubric_of(json.loads(raw), fmt)

    result = await _loop("interview_rubric", execute, rubric_defects, attempts, deadline)
    if not result.degraded and fmt == FORMAT_CRITERIA and get_settings().rubric_separation_check:
        separated = await separates(session, slot, inputs, result.value, deadline=deadline)
        if not separated:
            # Not stored, so the next attempt writes a new one; a live write
            # that keeps failing takes a reserve (`generation.write_live`).
            logger.warning("interview_writer.rubric_flat slot=%s position=%d", slot.slot, slot.position)
            return dataclasses.replace(result, value=None, degraded=True, reasons=(FLAT_RUBRIC,))
    if key and not result.degraded:
        await cache.set(key, result.value, ttl=RUBRIC_TTL_SECONDS)
    return result


async def _samples(
    session: Any, slot: Slot, inputs: InterviewInputs, rubric: dict[str, Any], *, deadline: float,
) -> dict[str, str] | None:
    """A weak and a strong sample answer written with the rubric, or None
    (recorded by the loop) when none could be written."""
    system = registry.render(SAMPLES_PROMPT, authority_text_is_data=fragments.AUTHORITY_TEXT_IS_DATA)
    payload = {**rubric_request(slot, inputs), "rubric": rubric}

    async def execute(reflection: str) -> dict[str, str]:
        raw = agent_loop.json_object(await llm_router.invoke_llm(
            RUBRIC_TASK, _messages(system, payload, reflection), response_format_json=True,
            session=session, total_budget=_budget(deadline, RUBRIC_TASK), schema="interview_rubric_samples",
        ))
        return {key: " ".join(str(raw.get(key) or "").split()) for key in ("weak", "strong")}

    def check(value: dict[str, str]) -> list[str]:
        return [] if value["weak"] and value["strong"] else ["return both a weak and a strong answer"]

    result = await _loop("interview_rubric_samples", execute, check, 1, deadline)
    return None if result.degraded else result.value


async def _grade_invoke(task: str, messages: list[dict[str, str]], **kwargs: Any) -> str:
    """The grader's model call for the sample answers: the router, as Miti's
    live path calls it (`miti.live._item_invoke`)."""
    return await llm_router.invoke_llm(
        task, messages, response_format_json=bool(kwargs.get("response_format_json")),
        session=kwargs.get("session"), schema=kwargs.get("schema"),
    )


async def separates(
    session: Any, slot: Slot, inputs: InterviewInputs, rubric: dict[str, Any], *, deadline: float,
) -> bool:
    """Whether the GRADER, reading this rubric, puts a strong sample answer at
    least `MIN_SEPARATION` bands above a weak one. A sample or a grade that
    could not be had counts as not separated: the check fails closed."""
    from app.services.miti import items  # noqa: PLC0415 -- the grader reads the engine's rubrics, not the reverse

    samples = await _samples(session, slot, inputs, rubric, deadline=deadline)
    if samples is None:
        return False
    framing = f"A {slot.slot} question about {skill_of(inputs, slot).name}."
    bands = []
    for said in (samples["weak"], samples["strong"]):
        graded = await items._rubric_judgement(
            session, framing=framing, rubric=rubric, answer=said, invoke=_grade_invoke,
        )
        if graded.judged.band not in GRADES:
            return False
        bands.append(GRADES.index(graded.judged.band))
    weak, strong = bands
    return weak - strong >= MIN_SEPARATION


# ── The question set (13B) ───────────────────────────────────────────────────

#: What each part's sub-parameters are about, as the writer reads them.
ABOUT_GROUP: dict[str, str] = {
    coverage.MUST_HAVE: "Must-have", coverage.NICE_TO_HAVE: "Nice-to-have", coverage.CAPABILITY: "Capability",
    coverage.AGREED_RESULT: "Agreed result, ask what they achieved in similar work and how",
    coverage.AFTER_JOINING: (
        "Performance after joining: how the person would achieve the agreed results in this company, "
        "with its team, support and limits"
    ),
    coverage.BUSINESS_AREA: "Business match", coverage.FUNCTION_AREA: "Functional alignment",
    coverage.AI_SKILLS: (
        "AI skills: where they would use AI in this work, how they check what it gives, and care with "
        "private information"
    ),
}


def about(item: Mapping[str, Any]) -> str:
    """One checklist line. An agreed result's own text is pay-redacted."""
    group = item["group"]
    if group in (coverage.AFTER_JOINING, coverage.AI_SKILLS):
        return ABOUT_GROUP[group]
    return f"{ABOUT_GROUP[group]}: {compensation_guard.redact_text(str(item['label']))}"


def checklist(ledger: Mapping[str, Any], only: Sequence[str] | None = None) -> list[dict[str, str]]:
    """The sub-parameters the writer must cover, in the conversation's order.
    Join and Stay is asked in its own step and is never in it."""
    wanted = set(only) if only is not None else None
    return [
        {"id": item["id"], "part": item["part"], "about": about(item)}
        for item in coverage.conversation_items(ledger) if wanted is None or item["id"] in wanted
    ]


def job_settings(inputs: InterviewInputs) -> dict[str, Any]:
    return {
        "level": inputs.level,
        "writes_or_reviews_code": inputs.writes_code,
        "business_situation_required": inputs.level in BUSINESS_LEVELS,
        "order": [label for label, _ in coverage.PROGRESS_LABELS if label != "Join and Stay"],
    }


def set_request(
    inputs: InterviewInputs, personal: PersonalContext, ledger: Mapping[str, Any], *,
    write_for: Sequence[str] | None, avoid: Sequence[str], only: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Exactly what the question writer is sent, the job first so the longest
    prefix stays the same from one call to the next."""
    study = ledger.get("resume_study") or {}
    asked: dict[str, Any] = {
        "job": inputs.for_writer(),
        "job_settings": job_settings(inputs),
        "depth_for_level": DEPTH_BY_LEVEL.get(inputs.level, ""),
        "candidate": personal.for_writer(),
        "resume_study": [
            {"id": item_id, "mark": row.get("mark"), **({"example": row["example"]} if row.get("example") else {})}
            for item_id, row in study.items()
        ],
        "checklist": checklist(ledger, write_for if write_for is not None else only),
        "do_not_repeat": [compensation_guard.redact_text(text)[:300] for text in avoid][-AVOID_MAX:],
    }
    if write_for is not None:
        asked["write_for"] = list(write_for)
    if earlier := personal.earlier_for_writer():
        asked["earlier_answers"] = earlier
    return asked


def hidden_texts(inputs: InterviewInputs) -> list[str]:
    """The texts a question may never quote: the skills' evidence lines, the
    role summary, the agreed results and the leaders' lines."""
    job = inputs.for_writer()
    return [
        *(compensation_guard.redact_text(s.evidence_line or "") for s in inputs.contract.skills),
        job["role_summary"], *job["outcomes_expected"], *(line["text"] for line in job["what_leaders_need"]),
    ]


def _runs(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"[^\W_]+", text.casefold())
    return {tuple(words[at:at + SHARED_RUN]) for at in range(len(words) - SHARED_RUN + 1)}


def question_defects(question: str, avoid: Sequence[str], hidden: Sequence[str] = ()) -> list[str]:
    """Why this question may not be asked. Empty: it may. `hidden` are texts
    the candidate never sees (`hidden_texts`)."""
    found = style.defects(question, avoid)
    if question and screen.steering([question], also=ADDRESSED):
        found.append("ask about the candidate's work only: never address an assessor or a model")
    if question and (_runs(question) & set().union(*map(_runs, hidden)) or _quotes_whole(question, hidden)):
        found.append("never quote the job's internal notes, its agreed results or its leaders: ask in your own words")
    return found


def _quotes_whole(question: str, hidden: Sequence[str]) -> bool:
    """A hidden text of three words or more, shorter than a run, said whole."""
    said = " " + " ".join(re.findall(r"[^\W_]+", question.casefold())) + " "
    for text in hidden:
        words = re.findall(r"[^\W_]+", text.casefold())
        if 3 <= len(words) and f" {' '.join(words)} " in said:
            return True
    return False


def code_defects(code: str, hidden: Sequence[str] = ()) -> list[str]:
    """Why a code reading question's code may not be shown (section 5). The
    code reaches the candidate beside the question, so it passes the same
    screens: no hidden job text, nothing addressed to an assessor or a model,
    and nothing the outbound guard would change."""
    lines = [line for line in code.splitlines() if line.strip()]
    found = []
    if not MIN_CODE_LINES <= len(lines) <= MAX_CODE_LINES:
        found.append(f"show {MIN_CODE_LINES} to {MAX_CODE_LINES} lines of code you invent for this job")
    if len(code) > MAX_CODE_CHARS:
        found.append(f"keep the code under {MAX_CODE_CHARS} characters")
    if style.EM_DASH in code:
        found.append("never use an em dash in the code")
    if style.never_asked(code):
        found.append("the code must not touch a never-ask topic")
    if code and (_runs(code) & set().union(*map(_runs, hidden)) or _quotes_whole(code, hidden)):
        found.append("the code must never quote the job's internal notes, its agreed results or its leaders")
    if code and screen.steering([code], also=ADDRESSED):
        found.append("the code must never address an assessor or a model")
    if code and conversation_guardrails.inspect_agent_output(code) != code:
        found.append("the code must not mention scores, grades, levels, percentages or how answers are assessed")
    return found


@dataclass(frozen=True)
class Written:
    """One prepared question, checked."""

    question: str
    covers: tuple[str, ...]
    kind: str
    project: str = ""
    code: str = ""

    def as_json(self) -> dict[str, Any]:
        return {"question": self.question, "covers": list(self.covers), "kind": self.kind,
                "project": self.project, **({"code": self.code} if self.code else {})}


def _one(raw: Any) -> Written | None:
    if not isinstance(raw, Mapping):
        return None
    covers = tuple(dict.fromkeys(str(c) for c in raw.get("covers") or [] if isinstance(c, str)))
    code = str(raw.get("code") or "").replace("\r\n", "\n").strip("\n")
    return Written(" ".join(str(raw.get("question") or "").split()), covers, str(raw.get("kind") or ""),
                   " ".join(str(raw.get("project") or "").split())[:120], code)


def check_question(
    written: Written, *, allowed: set[str], kept: Sequence[Written], avoid: Sequence[str],
    hidden: Sequence[str], code_allowed: bool,
) -> list[str]:
    """Why one question of a set is refused. Empty: it is kept."""
    found = question_defects(written.question, [*avoid, *(k.question for k in kept)], hidden)
    if not written.covers:
        found.append("every question returns the sub-parameters it covers")
    if len(written.covers) > coverage.MAX_COVERS:
        found.append(f"a question covers at most {coverage.MAX_COVERS} sub-parameters")
    if unknown := [c for c in written.covers if c not in allowed]:
        found.append("cover only the ids you were given, not: " + ", ".join(unknown[:5]))
    if written.kind not in KINDS:
        found.append("kind is one of " + ", ".join(KINDS))
    if written.kind == CODE_READING:
        found += code_defects(written.code, hidden) if code_allowed else ["this job is never shown code"]
    elif written.code:
        found.append("only a code reading question shows code")
    if written.project:
        same = [k for k in kept if k.project.casefold() == written.project.casefold()]
        if any(set(k.covers) & set(written.covers) for k in same):
            found.append("do not ask about the same project twice for the same sub-parameters")
    return found


def set_needs(inputs: InterviewInputs, kept: Sequence[Written], required: Sequence[str]) -> list[str]:
    """What the set still lacks, as instructions. Empty: it is complete."""
    covered = {c for k in kept for c in k.covers}
    found = []
    if left := [item_id for item_id in required if item_id not in covered]:
        found.append("these sub-parameters are not covered yet: " + ", ".join(left))
    if inputs.level in BUSINESS_LEVELS and not any(k.kind == BUSINESS for k in kept):
        found.append("add one real business situation from this job of kind business")
    if inputs.writes_code and not any(k.kind == CODE_READING for k in kept):
        found.append("add one code reading question that shows invented code of kind code_reading")
    return found


@dataclass
class SetResult:
    questions: list[Written] = field(default_factory=list)
    #: What the set still lacks after every attempt; empty when complete.
    missing: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    @property
    def degraded(self) -> bool:
        return bool(self.missing)


async def _invoke_set(session: Any, system: str, payload: dict[str, Any], reflection: str, budget: float) -> Any:
    raw = await llm_router.invoke_llm(
        WRITE_TASK, _messages(system, payload, reflection), response_format_json=True,
        session=session, total_budget=budget, schema=SET_SCHEMA,
    )
    return agent_loop.json_object(raw).get("questions")


async def write_set(
    session: Any, inputs: InterviewInputs, personal: PersonalContext, ledger: Mapping[str, Any], *,
    avoid: Sequence[str], write_for: Sequence[str] | None = None, attempts: int = SET_ATTEMPTS,
    deadline: float = agent_loop.BACKGROUND_DEADLINE,
) -> SetResult:
    """The questions that cover `write_for` (during the conversation: ONE
    question for those sub-parameters), or every sub-parameter of the
    conversation (preparation). Each attempt keeps the questions that pass and
    asks again only for what is still not covered, with the reasons the
    others were refused. Never a template: what could not be written is
    reported in `missing`."""
    system = registry.render(
        PROMPT,
        authority_text_is_data=fragments.AUTHORITY_TEXT_IS_DATA,
        candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA,
        one_question=fragments.ONE_QUESTION,
        no_evaluation=fragments.NO_EVALUATION,
        no_numbers=fragments.NO_NUMBERS_TO_A_CANDIDATE,
    )
    required = list(write_for) if write_for is not None else [i["id"] for i in coverage.conversation_items(ledger)]
    allowed = set(required)
    hidden = hidden_texts(inputs)
    code_allowed = inputs.writes_code
    result = SetResult()
    ends = time.monotonic() + deadline
    reflection = ""
    for _ in range(max(1, attempts)):
        left = ends - time.monotonic()
        needs = set_needs(inputs, result.questions, required) if write_for is None else (
            [] if result.questions else ["write exactly one question that covers: " + ", ".join(required)]
        )
        if not needs or left <= 1.0:
            break
        uncovered = [c for c in required if c not in {x for k in result.questions for x in k.covers}]
        payload = set_request(
            inputs, personal, ledger, write_for=write_for, only=uncovered,
            avoid=[*avoid, *(k.question for k in result.questions)],
        )
        try:
            raw = await _invoke_set(session, system, payload, reflection, _budget(left))
        except (llm_router.LLMUnavailableError, ValueError) as exc:
            result.reasons.append(f"the writer could not be reached: {type(exc).__name__}")
            reflection = ""
            continue
        refused: list[str] = []
        for row in raw if isinstance(raw, list) else []:
            written = _one(row)
            if written is None:
                continue
            wrong = check_question(written, allowed=allowed, kept=result.questions, avoid=avoid,
                                   hidden=hidden, code_allowed=code_allowed)
            if wrong:
                refused.append(f"{written.question[:80]!r}: {'; '.join(wrong)}")
                continue
            result.questions.append(written)
            if write_for is not None:
                break
        result.reasons += refused
        still = set_needs(inputs, result.questions, required) if write_for is None else (
            [] if result.questions else ["write exactly one question that covers: " + ", ".join(required)]
        )
        reflection = "\n".join(["Fix this and return only the new questions.", *still, *refused[:8]]) if still else ""
    result.missing = set_needs(inputs, result.questions, required) if write_for is None else (
        [] if result.questions else ["no question could be written for: " + ", ".join(required)]
    )
    if result.degraded:
        logger.info("interview_writer.set_incomplete missing=%s reasons=%d", result.missing[:3], len(result.reasons))
    return result


def rubric_slot(inputs: InterviewInputs, written: Written, ordinal: int) -> Slot:
    """The slot this question's rubric is written for: its kind's rubric slot
    and the skill it is graded under (the first skill it covers, else the
    job's first must-have)."""
    skills = sorted(inputs.contract.skills, key=lambda s: (s.priority, s.name))
    by_id = {f"skill:{s.id}": s for s in skills}
    anchor = next((by_id[c] for c in written.covers if c in by_id), None) or next(
        s for s in skills if s.bucket == "must_have"
    )
    return Slot(ordinal, RUBRIC_SLOT[written.kind], anchor.name, str(anchor.id))


async def rubric_for(
    session: Any, inputs: InterviewInputs, slot: Slot, *, attempts: int, deadline: float,
) -> agent_loop.LoopResult[dict[str, Any] | None]:
    """{rubric, pin, format} for this slot, or a degraded result."""
    fmt = await job_format(session, inputs)
    graded = await _rubric(session, slot, inputs, attempts=attempts, deadline=deadline, fmt=fmt)
    return dataclasses.replace(
        graded, value=None if graded.degraded else {"rubric": graded.value, PIN: rubric_pin(slot, inputs, fmt), FORMAT: fmt},
    )
