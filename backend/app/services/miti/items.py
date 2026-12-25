"""Miti's ITEM EVALUATION sub-stage: every per-skill grade in the product.

    G1 (the locked contract)  ->  ITEMS (this module)  ->  five evaluators
        ->  triangulation  ->  aggregation of the SKILL grades  ->  caps  ->  G2..G4

MITI IS THE SOLE GRADING AUTHORITY (Vivekium release, WP5-B)
-------------------------------------------------------------
Until this module existed, a skill's report word came from a rubric scorer in
`functional_assessment` while its contribution to the overall came from the
five evaluators' per-competency bands. Two judges, and nothing made them agree.
This module is now the only code that grades a skill, and the aggregation reads
its output and nothing else.

THE FORMAT DECIDES WHERE A SCORE COMES FROM
--------------------------------------------
    mcq, fill-in-the-blank   `assessment_answers.auto_score`, written at
                             submission, deterministic. No row = unanswered.
    evidence-based prose     the evaluation with reasoning, against the rubric
                             written with the question; failed = not assessed.
    other prose              the STORED rubric (`candidate_questions.
                             rubric_json`), on the `answer_evaluation` task;
                             a row with no rubric uses the general standard,
                             recorded as such; failed = not assessed.
    Behavioural              one judgement across every substantive answer
                             about the skill, against `BEHAVIOURAL_STANDARD`.
    AI interview question    the main answer and its extra turn answer
                             together, against the question's own hidden
                             rubric, whatever the bucket; the word and a short
                             reason are stored on the answer row for the report.
    non-substantive answer   `answer_quality.assess`: unanswered, never a
                             model call.

A MODEL FAILURE IS "NOT ASSESSED", NEVER A SCORE
-------------------------------------------------
The hash fallback that stood in the old item scorer (45 to 94) is DELETED. A
provider outage used to produce a plausible grade: measured over 20,000 seeds,
70% of hashed inputs graded Partly Matching or better. Now a failed
evaluation is `not_assessed` with the failure's CLASS NAME recorded, the skill
carries no score, and a person is told. `unanswered` is kept strictly apart: it
is a fact about the candidate (asked, gave nothing gradeable), and an
unanswered Must-have is a FAILED Must-have (owner ruling O5-1).

RELATED PASSAGES ARE CONTEXT, NEVER A SECOND SCORE
---------------------------------------------------
For a Must-have or Behavioural skill the judge may be shown passages from the
candidate's OTHER answers that bear on the skill (the Evidence RAG,
`evidence_retrieval.transcript_passages_for_skill`, through the typed tool
layer), fenced as DATA beside the answer being graded. The reader is INJECTED
(`passages=`), exactly like the model: this module never imports retrieval, so
`tests/test_retrieval_scoring_isolation.py` holds by construction, and a
passage carries text and a locator and no relevance number. Whether the reader
was supplied, used or degraded is recorded on every skill
(`SkillGrade.retrieval`), and a degraded read never fails or moves a grade: the
answer itself is still what is graded against its rubric.

THE MODEL IS INJECTED
---------------------
`evaluate_skills` REQUIRES `invoke`. `miti/live.py` is the one module in the
package allowed to name the router, and it supplies the real call; a test
supplies a scripted one and reads the exact messages it was sent, which is how
the stored-rubric guarantee is proven rather than asserted.
"""
from __future__ import annotations

import dataclasses
import json
import logging
import re
import asyncio
import uuid
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Mapping, Protocol, Sequence

from app.services import (
    agent_loop,
    answer_quality,
    compensation_guard,
    conversation_guardrails,
    rating,
)
from app.services.assessment_contract import (
    BUCKET_BEHAVIOURAL,
    BUCKET_MUST_HAVE,
    BUCKET_NICE_TO_HAVE,
    ContractSkill,
)
from app.services.assessment_formats import types as question_types
from app.services.miti import interview
from app.services.miti.grades import (
    ANSWER_GRADED,
    ANSWER_NOT_ASSESSED,
    ANSWER_UNANSWERED,
    METHOD_BEHAVIOURAL_STANDARD,
    METHOD_EVIDENCE,
    METHOD_GENERAL_STANDARD,
    METHOD_OBJECTIVE,
    METHOD_RUBRIC,
    METHOD_UNANSWERED,
    RETRIEVAL_DEGRADED,
    REVIEW_GRADE_SPREAD,
    RETRIEVAL_NOT_REQUESTED,
    RETRIEVAL_USED,
    ItemEvaluation,
    SkillGrade,
)

logger = logging.getLogger(__name__)

__all__ = [
    "BEHAVIOURAL_STANDARD",
    "EVALUATION_TASK",
    "FAILURE_EVALUATION_DEGRADED",
    "FAILURE_NO_QUESTION",
    "ItemContext",
    "MODEL_PROMPT_FOR_METHOD",
    "MODEL_TASK_FOR_METHOD",
    "PassageReader",
    "RETRIEVED_BUCKETS",
    "SCORING_PROMPT",
    "UNANSWERED_SCORE",
    "evaluate_skill",
    "evaluate_skills",
    "CRITERIA_PROMPT",
    "POSITIONS",
    "band_score",
    "criteria_band",
    "grounded",
    "parse_marks",
    "parse_band",
    "parse_reason",
]

#: The score for an item the candidate was asked and did not answer. Grades
#: Not Matching on `services/rating`'s scale, which is the point: an
#: unanswered Must-have is a failed one (O5-1). INTERNAL, never displayed.
UNANSWERED_SCORE = 25

#: The one task type every model-backed item judgement runs under. Terra,
#: in `config/llm_providers.py`. Named here so no caller can
#: route a grading call anywhere else.
EVALUATION_TASK = "answer_evaluation"

#: The registry prompt the rubric and behavioural judgements render with
#: CRITERION_RUBRICS off: the judge writes a 0-100 score inside a band.
SCORING_PROMPT = "assessment_answer_scoring"
#: With CRITERION_RUBRICS on, a rubric without criteria is graded here: the
#: judge names a band and a position, code writes the number.
BAND_PROMPT = "assessment_answer_band"

#: The user-payload key the related passages ride under. Named once: the
#: scoring prompt tells the judge what this key holds, so the two must agree.
RELATED_KEY = "other_answers_bearing_on_this_skill"
#: The user payload key the stored rubric rides under, as DATA: a model wrote
#: it, so it is never part of the system prompt.
RUBRIC_KEY = "rubric"
#: The user payload key for an AI interview question's extra turn answer (a
#: follow-up or a redirect), graded together with the main answer.
EXTRA_KEY = "extra_turn_answer"
#: The longest reason the report shows beside one question's word.
REASON_WORDS = 40
UNANSWERED_REASON = interview.UNANSWERED_REASON
NOT_ASSESSED_REASON = interview.NOT_ASSESSED_REASON
#: The user payload key for the spans of a spoken answer the speech
#: recogniser was unsure of: data, read leniently, never rewritten.
UNCERTAIN_KEY = "uncertain_speech_spans"
#: The user payload key for answers a person graded at each band
#: (`miti.anchors`), when any exist: calibration data, never graded.
ANCHORS_KEY = "calibration_anchors"
#: The user payload key for what the company's leaders need (owner 2026-12-20,
#: W-54). It places a score inside the band the answer earned, never the band.
LEADERSHIP_KEY = "what_this_company_needs"

#: `failure` words for the non-exception reasons an item is not assessed.
FAILURE_EVALUATION_DEGRADED = "evaluation_degraded"
FAILURE_NO_QUESTION = "no_question_issued"

#: The judgement standard for a Behavioural skill. It is NOT a per-question
#: rubric and must not be mistaken for one: it describes what a credible
#: account of a behaviour looks like in general, because there is no single
#: correct answer to a behavioural question. Every Behavioural skill in the
#: product is judged against this same standard, which is what makes two
#: candidates' behavioural grades comparable.
BEHAVIOURAL_STANDARD: dict[str, str] = {
    "0_39": "No relevant situation described, or the account contradicts the competency.",
    "40_59": "A thin or generic account with little personal action or outcome.",
    "60_74": "A credible situation with clear personal action and a stated outcome.",
    "75_89": "Several strong situations with judgement, trade-offs, and measurable results.",
    "90_100": "Consistently exceptional accounts showing judgement, impact, and transferable insight.",
}

#: A skill whose answers are graded against the rubric written for each
#: question. Behavioural is judged against the standard above instead.
_RUBRIC_SCORED_BUCKETS = frozenset({BUCKET_MUST_HAVE, BUCKET_NICE_TO_HAVE})

#: The buckets whose judgement is shown related passages from the candidate's
#: other answers (PLAN-p5 3.6): a Must-have caps the whole report and a
#: Behavioural competency is demonstrated across a conversation, so both are
#: worth the read. A Nice-to-have is not: the extra call buys the least there.
RETRIEVED_BUCKETS = frozenset({BUCKET_MUST_HAVE, BUCKET_BEHAVIOURAL})

#: The registry prompt each MODEL-BACKED method renders, for the report's
#: generation provenance. A method absent from this map made no model call
#: (objective and unanswered items are settled deterministically).
MODEL_PROMPT_FOR_METHOD: dict[str, str] = {
    METHOD_RUBRIC: SCORING_PROMPT,
    METHOD_GENERAL_STANDARD: SCORING_PROMPT,
    METHOD_BEHAVIOURAL_STANDARD: SCORING_PROMPT,
    METHOD_EVIDENCE: "assessment_answer_evaluation_evidence",
}

#: The task type each model-backed method ran under, beside its prompt, so
#: the report's provenance names the model that actually wrote the judgement.
MODEL_TASK_FOR_METHOD: dict[str, str] = {
    METHOD_RUBRIC: EVALUATION_TASK,
    METHOD_GENERAL_STANDARD: EVALUATION_TASK,
    METHOD_BEHAVIOURAL_STANDARD: EVALUATION_TASK,
    METHOD_EVIDENCE: EVALUATION_TASK,
}

Invoke = Callable[..., Awaitable[str]]


class _Passages(Protocol):
    """What a passage read returns (`evidence_retrieval.Passages`)."""

    pieces: tuple[Any, ...]
    text: str
    degraded: bool
    reason: str | None


class PassageReader(Protocol):
    """The injected retrieval call, `evidence_retrieval.transcript_passages_for_skill`.

    Keyword-only after the session, the same signature as that function, so
    the orchestrator passes it unchanged. It returns passages from THIS
    application's assessment transcript with `exclude_message_ids` (the skill's
    own answers) left out, and it DEGRADES rather than raising on a retrieval
    failure. A wiring refusal (a tool the agent does not hold) raises and is
    not caught here: a caller that never retrieves is a defect, not a
    degradation.
    """

    def __call__(
        self,
        session: Any,
        *,
        tenant_id: uuid.UUID,
        link_id: uuid.UUID,
        skill: ContractSkill,
        exclude_message_ids: tuple[uuid.UUID, ...] = (),
    ) -> Awaitable[_Passages]: ...


@dataclass(frozen=True)
class ItemContext:
    """The identifiers an item evaluation files evidence under. No session."""

    tenant_id: uuid.UUID
    job_id: uuid.UUID
    link_id: uuid.UUID
    candidate_id: uuid.UUID
    #: What the company's leaders need from hires, from the CONTRACT's frozen
    #: context. Empty when none applies, and the request then carries no key.
    leadership_needs: tuple[str, ...] = ()


# ── The model-backed judgement ───────────────────────────────────────────────


#: Where inside its band an answer sits, as the judge says it in a word. Code
#: turns (band, position) into the internal number (`band_score`): the model
#: never writes one.
POSITIONS: dict[str, float] = {"low": 1 / 6, "mid": 1 / 2, "high": 5 / 6}
#: The keys of a rubric that describe the whole rubric, never a band.
_NOT_BANDS = frozenset({"what_good_looks_like", "criteria"})


def rubric_bands(rubric: Mapping[str, Any]) -> dict[str, str]:
    """The band key to band text map of any stored rubric: an AI interview
    rubric's `bands`, or a flat map of bands (the general and behavioural
    standards, a paper rubric)."""
    bands = rubric.get("bands")
    source = bands if isinstance(bands, Mapping) else rubric
    return {str(key): str(text) for key, text in source.items() if str(key) not in _NOT_BANDS}


def _band_range(band: str) -> tuple[int, int] | None:
    """The internal range of a band key: a grade word on `rating`'s cut-points,
    or a range key written as "<low>_<high>". None for any other key."""
    floors = dict(rating.GRADE_FLOORS)
    if band in rating.GRADES:
        floor = floors.get(band, 0)
        above = [f for _, f in rating.GRADE_FLOORS if f > floor]
        return floor, (min(above) - 1 if above else 100)
    low, sep, high = band.partition("_")
    if sep and low.isdigit() and high.isdigit() and int(low) <= int(high) <= 100:
        return int(low), int(high)
    return None


def band_score(band: str, position: str) -> int | None:
    """The INTERNAL number code gives an answer in `band` at `position`, or
    None when either is not usable. Never shown, never asked of a model."""
    span = _band_range(band)
    if span is None or position not in POSITIONS:
        return None
    low, high = span
    return int(low + (high - low) * POSITIONS[position] + 0.5)


def band_word(band: str) -> str | None:
    """The grade word a band key falls in."""
    span = _band_range(band)
    return None if span is None else rating.grade_for_percent(span[0])


def parse_band(raw: str, bands: Mapping[str, Any]) -> tuple[str, str] | None:
    """The judge's (band key, position), or None when the response is not
    usable: a JSON object whose `band` is one of `bands` and whose `position`
    is one of `POSITIONS`. Anything else is None, and the loop's critic turns
    None into an instruction for the next attempt: nothing here substitutes a
    value."""
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, Mapping):
        return None
    band, position = payload.get("band"), payload.get("position")
    if not isinstance(band, str) or band not in bands or not isinstance(position, str):
        return None
    if band_score(band, position) is None:
        return None
    return band, position


def parse_score(raw: str) -> int | None:
    """The judge's score with CRITERION_RUBRICS off, or None when the
    response is not usable.

    A JSON object with a numeric `score` in 0..100. Anything else is None, and
    the loop's critic turns None into an instruction for the next attempt:
    nothing here substitutes a value.
    """
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, Mapping):
        return None
    value = payload.get("score")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    score = int(round(float(value)))
    if score < 0 or score > 100:
        return None
    return score


def criteria_on() -> bool:
    """Whether criterion rubrics and the band and position grader are on
    (setting CRITERION_RUBRICS). Off, the grader is exactly as it was before
    lane L4; the cascade, the anchors, the abstention, the uncertain spans and
    the grading record are inert. Temporary: once on in production, delete the
    off branch (`SCORING_PROMPT`, `parse_score`, the legacy payload)."""
    from app.core.config import get_settings

    return bool(get_settings().criterion_rubrics)


#: A number written as words. "one" is left out: it is a pronoun as often as a
#: count ("no one", "one of the risks"), and a tally of it is caught below.
_NUMBER_WORD = re.compile(
    r"\b(?:zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen"
    r"|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
    r"|hundred|thousand|lakhs?|crores?|million|billion|dozen)\b",
    re.IGNORECASE,
)
_TALLY_WORD = re.compile(r"\bout\s+of\b|\bper\s*cent(?:age)?\b|\bpoints?\b", re.IGNORECASE)
#: Every grade word, longest first so "Partly Matching" is read whole. A bare
#: "Matching" counts only as the grade is written, never as the ordinary word.
_GRADE_WORD = re.compile("|".join(
    rf"\b(?i:{re.escape(word)})\b" if " " in word else rf"\b{re.escape(word)}\b"
    for word in sorted((*rating.GRADES, "Not assessed"), key=len, reverse=True)
))


def parse_reason(raw: str, given: str | None = None) -> str | None:
    """The judge's short reason, or None when it may not reach a reader: empty,
    longer than `REASON_WORDS`, breaking the report's reader rules, carrying a
    number in figures or in words or a tally, or naming a grade other than
    `given`, the one code gives the answer. A reason is shown in the report,
    and no number reaches a client. None is refused by the critic, so the judge
    retries."""
    from app.services.vhint import text_rules

    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return None
    reason = payload.get("reason") if isinstance(payload, Mapping) else None
    if not isinstance(reason, str) or not reason.strip():
        return None
    reason = " ".join(reason.split())
    if len(reason.split()) > REASON_WORDS or text_rules.breaks_reader_rules(reason):
        return None
    if any(char.isdigit() for char in reason) or _NUMBER_WORD.search(reason) or _TALLY_WORD.search(reason):
        return None
    if given is None:
        # The off path: the grade is the score's.
        given = rating.grade_for_percent(parse_score(raw))
    if any(word.casefold() != (given or "").casefold() for word in _GRADE_WORD.findall(reason)):
        return None
    return reason


@dataclass(frozen=True)
class Judgement:
    """One rubric judgement. `reason` is set only when it was asked for.

    `band` is the grade word code gave, `position` where inside it; `models`
    names the model of every grade that was asked (the router's
    `model_for`, never a typed id); `dropped_quotes` counts criterion quotes
    that were not in the answer and so were not believed. INTERNAL."""

    score: int | None
    reason: str | None
    failure: str | None
    band: str | None = None
    position: str | None = None
    models: tuple[str, ...] = ()
    dropped_quotes: int = 0
    #: The registry prompt the grade was written with, for provenance.
    prompt: str | None = None


# ── Criteria: the grader marks, code decides the band ───────────────────────

#: The prompt a rubric WITH criteria is graded through.
CRITERIA_PROMPT = "assessment_answer_criteria"
#: What the grader may say of one criterion, and what code counts it as.
MARKS: dict[str, int] = {"shown": 2, "partly": 1, "not_shown": 0}
#: How a criterion is named to the grader: a letter, never a number.
CRITERION_IDS = "ABCDE"
#: The share of the criteria's marks each band needs, best first, with the
#: share where the band above starts. Code alone maps marks to a band.
CRITERIA_BANDS: tuple[tuple[str, float, float], ...] = (
    (rating.GRADE_HIGHLY, 0.85, 1.0),
    (rating.GRADE_MATCHING, 0.6, 0.85),
    (rating.GRADE_PARTLY, 0.3, 0.6),
    (rating.GRADE_NOT, 0.0, 0.3),
)
_POSITION_ORDER = ("low", "mid", "high")
FAILURE_UNGROUNDED = "quote_not_in_answer"


def criteria_of(rubric: Mapping[str, Any]) -> list[str]:
    """What each criterion of a stored rubric looks for, or [] for a rubric
    written before criteria existed (it is graded on its bands)."""
    criteria = rubric.get("criteria")
    if not isinstance(criteria, list):
        return []
    return [str(c["shows"]) for c in criteria if isinstance(c, Mapping) and str(c.get("shows") or "").strip()][
        : len(CRITERION_IDS)
    ]


def _normal(text: str) -> str:
    return " ".join(str(text or "").split())


def grounded(quote: Any, sources: Sequence[str]) -> bool:
    """Whether `quote` is an exact substring of one of `sources` after
    whitespace is normalised. Nothing else counts: a paraphrase is not a
    quote."""
    said = _normal(quote) if isinstance(quote, str) else ""
    return bool(said) and any(said in _normal(source) for source in sources)


@dataclass(frozen=True)
class Marks:
    """The grader's marks after grounding: one per criterion id."""

    marks: dict[str, str]
    dropped: int
    company_need: bool


def parse_marks(raw: str, ids: Sequence[str], sources: Sequence[str]) -> Marks | None:
    """The grader's criterion marks, or None when the response is not usable
    (a criterion missing, a mark that is not one of `MARKS`). A `shown` or
    `partly` whose quote is not in the answer is DROPPED to `not_shown` and
    counted: the grader cannot credit what the candidate did not say."""
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        return None
    given = payload.get("criteria") if isinstance(payload, Mapping) else None
    if not isinstance(given, Mapping):
        return None
    marks: dict[str, str] = {}
    dropped = 0
    for key in ids:
        entry = given.get(key)
        if not isinstance(entry, Mapping):
            return None
        mark = entry.get("mark")
        if not isinstance(mark, str) or mark not in MARKS:
            return None
        if MARKS[mark] and not grounded(entry.get("quote"), sources):
            mark, dropped = "not_shown", dropped + 1
        marks[key] = str(mark)
    return Marks(marks, dropped, grounded(payload.get("company_need_quote"), sources))


def criteria_band(marks: Mapping[str, str], *, lift: bool = False) -> tuple[str, str]:
    """(grade word, position) for a set of marks: code, never the model.
    `lift` moves the position one step up inside the band (a need of this
    company's leaders the answer itself shows), never into another band."""
    share = sum(MARKS[mark] for mark in marks.values()) / (2 * max(1, len(marks)))
    word, low, high = next(band for band in CRITERIA_BANDS if share >= band[1])
    at = (share - low) / (high - low)
    step = 0 if at < 1 / 3 else 1 if at < 2 / 3 else 2
    return word, _POSITION_ORDER[min(step + int(lift), 2)]


#: How the grader answers: a 0-100 score (CRITERION_RUBRICS off), a band and
#: a position, or criterion marks.
MODE_SCORE, MODE_BAND, MODE_CRITERIA = "score", "band", "criteria"
#: The output schema each mode names at the call (`config/output_schemas`).
SCHEMA_FOR_MODE = {MODE_SCORE: "rubric_band_score", MODE_BAND: "rubric_band_position",
                   MODE_CRITERIA: "rubric_criteria_marks"}


def _critic(want_reason: bool, *, mode: str = MODE_SCORE) -> Callable[[Any], agent_loop.Critique]:
    reason = f', "reason": "<one or two plain sentences, at most {REASON_WORDS} words, no figures>"'
    if mode == MODE_SCORE:
        shape = '{"score": <integer 0-100>, "band": "<band key>"' + (reason if want_reason else "") + "}"
        asked = "with the score inside the band you chose"
    elif mode == MODE_CRITERIA:
        shape = ('{"criteria": {"<criterion id>": {"mark": "shown" | "partly" | "not_shown", '
                 '"quote": "<the answer\'s own words>"}}, "company_need_quote": "<the answer\'s own words or empty>"'
                 + (reason if want_reason else "") + "}")
        asked = "with every criterion id marked"
    else:
        shape = '{"band": "<band key>", "position": "low" | "mid" | "high"' + (reason if want_reason else "") + "}"
        asked = "with a band key from the rubric's bands"

    def critique(value: Any) -> agent_loop.Critique:
        if value is None or (want_reason and value.reason is None):
            # The off path's text is exactly the pre-L4 one: no comma.
            joined = " " if mode == MODE_SCORE else ", "
            return agent_loop.reject(f"return one JSON object {shape}{joined}{asked}")
        return agent_loop.ok()

    return critique


async def _judge_once(
    session: Any,
    *,
    framing: str,
    rubric: Mapping[str, Any],
    answer: str,
    invoke: Invoke,
    related: str = "",
    leadership_needs: Sequence[str] = (),
    extra: str = "",
    want_reason: bool = False,
    task: str = EVALUATION_TASK,
    uncertain: Sequence[str] = (),
) -> Judgement:
    """ONE grade against `rubric` on `task`, and its reason when `want_reason`.

    A rubric with criteria (`criteria_of`) is graded criterion by criterion
    (`CRITERIA_PROMPT`): the grader marks each one shown, partly or not shown
    with a verbatim quote, an ungrounded quote is dropped and counted, and
    code maps the marks to a band and a position (`criteria_band`). Any other
    rubric is graded on its bands (`SCORING_PROMPT`): the grader names a band
    and a position. Either way code writes the number (`band_score`).

    Runs inside `agent_loop.run_loop` with a deterministic critic and
    `fallback=None`, so a response that is not usable is fed back as an
    instruction and, after the background attempts, becomes `None` with the
    failure recorded. There is no default score on any path.

    `related` is the retrieved block of the candidate's OTHER answers bearing
    on the skill. It rides in the user payload under its own key, never merged
    into the answer, so the judge can tell the answer being graded from the
    context it was shown; when nothing was retrieved the key is absent. It is
    neutralised like an answer: it is the candidate's own words.

    `extra` is an AI interview question's extra turn answer, graded together
    with the main answer under its own key.
    """
    from app.config import llm_providers
    from app.prompts import fragments, registry

    on = criteria_on()
    criteria = criteria_of(rubric) if on else []
    ids = CRITERION_IDS[: len(criteria)]
    mode = MODE_CRITERIA if criteria else MODE_BAND if on else MODE_SCORE
    prompt = {MODE_CRITERIA: CRITERIA_PROMPT, MODE_BAND: BAND_PROMPT, MODE_SCORE: SCORING_PROMPT}[mode]
    system = registry.render(prompt, candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA)
    bands = rubric_bands(rubric)
    shown: dict[str, Any]
    if mode == MODE_SCORE:
        # Exactly the request before lane L4.
        shown = {str(band): str(text) for band, text in rubric.items()}
    else:
        shown = {"criteria": dict(zip(ids, criteria))} if criteria else {"bands": bands}
        if isinstance(good := rubric.get("what_good_looks_like"), str) and good:
            shown = {"what_good_looks_like": good, **shown}
    sources = [compensation_guard.redact_answer(framing, answer)]
    payload: dict[str, Any] = {"question": framing, RUBRIC_KEY: shown, "answer": sources[0]}
    if extra.strip():
        payload[EXTRA_KEY] = compensation_guard.redact_answer(framing, extra)
        sources.append(payload[EXTRA_KEY])
    related = conversation_guardrails.inspect_answer(related).sanitized if related else ""
    if (related := compensation_guard.redact_answer("", related)).strip():
        payload[RELATED_KEY] = related
    if leadership_needs:
        payload[LEADERSHIP_KEY] = list(leadership_needs)
    if on and uncertain:
        payload[UNCERTAIN_KEY] = list(uncertain)
    if on and (calibration := _anchors()):
        payload[ANCHORS_KEY] = {word: list(texts) for word, texts in calibration.items()}
    base = [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
    # The off path calls exactly as before; on, every call names its schema.
    named = {"schema": SCHEMA_FOR_MODE[mode]} if on else {}

    def judged_of(raw: str) -> tuple[str, str | None, int] | None:
        """(band key, position, dropped quotes), or None when unusable."""
        if mode == MODE_CRITERIA:
            marked = parse_marks(raw, ids, sources)
            if marked is None:
                return None
            word, position = criteria_band(marked.marks, lift=bool(leadership_needs) and marked.company_need)
            return word, position, marked.dropped
        picked = parse_band(raw, bands)
        return None if picked is None else (*picked, 0)

    async def execute(reflection: str) -> Judgement | None:
        messages = list(base)
        if reflection:
            messages.append({"role": "user", "content": reflection})
        raw = await invoke(task, messages, response_format_json=True, session=session, **named)
        if mode == MODE_SCORE:
            score = parse_score(raw)
            if score is None:
                return None
            word = rating.grade_for_percent(score)
            return Judgement(score, parse_reason(raw, word) if want_reason else None, None, word, prompt=prompt)
        judged = judged_of(raw)
        score = None if judged is None else band_score(judged[0], judged[1] or "")
        if judged is None or score is None:
            return None
        word = band_word(judged[0])
        return Judgement(
            score, parse_reason(raw, word) if want_reason else None, None, word, judged[1],
            dropped_quotes=judged[2], prompt=prompt,
        )

    result = await agent_loop.run_loop(
        name="miti_item_evaluation",
        execute=execute,
        evaluate=_critic(want_reason, mode=mode),
        fallback=None,
        max_attempts=agent_loop.BACKGROUND_ATTEMPTS,
        deadline_seconds=agent_loop.BACKGROUND_DEADLINE,
        max_generated_tokens=agent_loop.BACKGROUND_TOKEN_BUDGET,
    )
    model = (llm_providers.model_for(task),)
    if result.degraded or result.value is None:
        return Judgement(None, None, result.error or FAILURE_EVALUATION_DEGRADED, models=model)
    if result.value.dropped_quotes:
        # Recorded, never silent: a mark the answer did not bear out.
        logger.info("miti.quote_dropped count=%d", result.value.dropped_quotes)
    judged: Judgement = result.value
    return dataclasses.replace(judged, models=model)


def _anchors() -> Mapping[str, Sequence[str]]:
    """Human-graded anchor answers per band, with GRADING_CALIBRATION_ANCHORS
    on; empty until a person has labelled any (`miti.anchors`)."""
    from app.core.config import get_settings
    from app.services.miti import anchors

    return anchors.load() if get_settings().grading_calibration_anchors else {}


# ── The grading cascade (setting GRADING_CASCADE) ───────────────────────────

#: The task the third grade runs on when the first two disagree.
ADJUDICATION_TASK = "answer_adjudication"


def on_band_edge(judged: Judgement) -> bool:
    """A grade next to another band: low in any band but the lowest, or high
    in any band but the highest."""
    if judged.band is None:
        return False
    return (judged.position == "low" and judged.band != rating.GRADES[-1]) or (
        judged.position == "high" and judged.band != rating.GRADES[0]
    )


def spread_of(grades: Sequence[Judgement]) -> int:
    """How many bands apart the grades of one answer are."""
    places = [rating.GRADES.index(g.band) for g in grades if g.band in rating.GRADES]
    return max(places) - min(places) if places else 0


def settle(grades: Sequence[Judgement]) -> Judgement:
    """The median band wins; of two, the worse one, so a third grade that
    failed never moves an answer up. The first grade in that band gives the
    position and the reason. Code picks, the same way for every candidate."""
    places = sorted(rating.GRADES.index(g.band) for g in grades if g.band in rating.GRADES)
    median = rating.GRADES[places[len(places) // 2]]
    return next(g for g in grades if g.band == median)


@dataclass(frozen=True)
class Graded:
    """The settled grade of one answer and how it was reached. INTERNAL."""

    judged: Judgement
    models: tuple[str, ...]
    spread: int
    #: Two bands or more between the grades of a Must-have answer: a person
    #: reads the report (`aggregation`).
    doubt: str | None = None


async def _rubric_judgement(
    session: Any, *, must_have: bool = False, **asked: Any,
) -> Graded:
    """The grade of one answer. One grade (`EVALUATION_TASK`) by default.

    With `GRADING_CASCADE` on: a second grade on the same task when the skill
    is a Must-have or the first grade sits on a band edge (`on_band_edge`); a
    third on `ADJUDICATION_TASK` when the two disagree; the median band wins
    (`settle`). The spread and every grading model are kept. Two bands of
    spread on a Must-have answer routes the report to a person. The rule reads
    the bucket and the grades, never a model's confidence. A grade that fails
    is recorded and the others stand; the answer is not assessed only when
    every grade failed."""
    from app.core.config import get_settings

    first = await _judge_once(session, **asked)
    grades, models = [first], list(first.models)
    cascade = get_settings().grading_cascade and criteria_on()
    if cascade and first.score is not None and (must_have or on_band_edge(first)):
        second = await _judge_once(session, **asked)
        models += second.models
        if second.score is None:
            logger.warning("miti.cascade_degraded grade=second reason=%s", second.failure)
        else:
            grades.append(second)
            if second.band != first.band:
                third = await _judge_once(session, task=ADJUDICATION_TASK, **asked)
                models += third.models
                if third.score is None:
                    logger.warning("miti.cascade_degraded grade=third reason=%s", third.failure)
                else:
                    grades.append(third)
    if first.score is None:
        return Graded(first, tuple(models), 0)
    spread = spread_of(grades)
    # Two grades that disagree with no third to settle them: a person reads it.
    unsettled = len(grades) == 2 and grades[0].band != grades[1].band
    doubt = REVIEW_GRADE_SPREAD if unsettled or (must_have and spread >= 2) else None
    if doubt is None and cascade and get_settings().grading_abstention:
        from app.services.miti import abstention

        # Inactive until human labels calibrate it (`abstention.current`).
        doubt = abstention.ABSTAINED if abstention.current().doubtful(spread) else None
    return Graded(settle(grades), tuple(models), spread, doubt)


async def _interview_item(
    session: Any,
    *,
    context: ItemContext,
    skill: ContractSkill,
    question: Any,
    record: Any,
    answers: Sequence[str],
    invoke: Invoke,
    related: Callable[[], Awaitable[str]],
    record_evidence: Callable[[], Awaitable[None]],
) -> tuple[ItemEvaluation, str | None]:
    """One AI interview question: its main answer and its extra turn answer
    together, against its own hidden rubric. Returns (item, the answer text the
    grade read, or None when nothing gradeable was given).

    The word and the reason are written to the answer row
    (`ai_evaluation_json`) for the report; the score stays internal. Content
    only: the prompt says accent, grammar and voice versus typing are never
    graded. Unanswered and not assessed follow the rules every item follows.
    """
    weight = _question_weight(question)
    main, extra = (list(answers) + ["", ""])[:2]
    said = " ".join(text for text in (main, extra) if text)
    review = (getattr(record, "answer_json", None) or {}).get(interview.NEEDS_REVIEW)
    if review == interview.REVIEW_NOT_ASSESSED:
        # Held: no model reads it, it keeps its weight at the lowest grade, and
        # a person reads the report (`aggregation`).
        _store_word(record, rating.GRADE_NOT, interview.HELD_REASON)
        return ItemEvaluation(
            question.id, ANSWER_GRADED, UNANSWERED_SCORE, weight, METHOD_UNANSWERED, review=review
        ), None
    if not answer_quality.assess(said).substantive:
        _store_word(record, rating.GRADE_NOT, UNANSWERED_REASON)
        return ItemEvaluation(
            question.id, ANSWER_UNANSWERED, UNANSWERED_SCORE, weight, METHOD_UNANSWERED, review=review
        ), None
    # Evidence is filed before the grade is asked for, as for every item.
    await record_evidence()
    rubric, method = question.rubric_json, METHOD_RUBRIC
    if not rubric:
        from app.services.ppi_interview import DEFAULT_RUBRIC

        rubric, method = DEFAULT_RUBRIC, METHOD_GENERAL_STANDARD
    graded = await _rubric_judgement(
        session, must_have=skill.bucket == BUCKET_MUST_HAVE, framing=question.prompt, rubric=rubric,
        answer=main, extra=extra, invoke=invoke, related=await related(),
        leadership_needs=context.leadership_needs, want_reason=True, uncertain=_uncertain_spans(record),
    )
    judged = graded.judged
    if judged.score is None:
        failure = judged.failure or FAILURE_EVALUATION_DEGRADED
        _log_not_assessed(context, skill, question.id, failure)
        _store_word(record, None, NOT_ASSESSED_REASON, grading=_grading(graded))
        return ItemEvaluation(question.id, ANSWER_NOT_ASSESSED, None, weight, method, failure, review), said
    _store_word(record, rating.grade_for_percent(judged.score), judged.reason, grading=_grading(graded))
    return ItemEvaluation(
        question.id, ANSWER_GRADED, judged.score, weight, method, review=review, doubt=graded.doubt,
        prompt=judged.prompt if criteria_on() else None,
    ), said


#: `ai_evaluation_json` key of what graded the answer. INTERNAL: the report
#: reads `grade_word` and `reason` only (`miti.interview.report_word`).
GRADING_KEY = "grading"


def _grading(graded: Graded) -> dict[str, Any] | None:
    """Which model graded the answer, every grade's, how far apart the grades
    were and how many quotes were dropped. None with CRITERION_RUBRICS off,
    so the stored record is exactly as it was."""
    if not criteria_on():
        return None
    return {"models": list(graded.models), "spread": graded.spread,
            "dropped_quotes": graded.judged.dropped_quotes}


def _uncertain_spans(record: Any) -> tuple[str, ...]:
    """The spoken spans the recogniser was unsure of, main turn then extra
    (`assessment_conversation.turns.UNCERTAIN_KEYS`)."""
    stored = getattr(record, "answer_json", None) or {}
    return tuple(
        str(span) for key in ("uncertain_spans", "extra_uncertain_spans")
        for span in (stored.get(key) or []) if isinstance(span, str) and span.strip()
    )


def _store_word(
    record: Any, word: str | None, reason: str | None, *, grading: Mapping[str, Any] | None = None,
) -> None:
    """The report's word and reason for one interview question. Words only:
    None is "Not assessed". `grading` (which model graded it, quotes dropped)
    rides beside them for the record and is never shown."""
    if record is not None:
        record.ai_evaluation_json = {
            "grade_word": word, "reason": reason, **({GRADING_KEY: dict(grading)} if grading else {}),
        }


async def _format_evaluation(
    session: Any,
    *,
    skill: ContractSkill,
    question: Any,
    answer: str,
    record: Any,
) -> tuple[int | None, str | None]:
    """The evaluation with reasoning for an evidence or coding answer.

    The reasoning is persisted on the answer row, because it is what the
    recruiter's Q&A view shows; a degraded evaluation stores nothing, since a
    record with no reasoning would read as an evaluation that found nothing to
    say. Returns (score, failure).
    """
    from app.services.assessment_formats import evaluation as format_evaluation

    question_type = _question_type(question)
    submitted = dict(getattr(record, "answer_json", None) or {})
    result = await format_evaluation.evaluate(
        session,
        question_type=question_type,
        prompt=question.prompt,
        answer_text=answer,
        item_name=skill.name,
        resume_anchor=getattr(question, "resume_anchor", None),
        question_rubric=(
            question.rubric_json
            if question_type == question_types.EVIDENCE_BASED
            else None
        ),
        payload=dict(getattr(question, "payload_json", None) or {}),
        language=submitted.get("language"),
    )
    if result.degraded or result.value is None:
        return None, result.error or FAILURE_EVALUATION_DEGRADED
    if record is not None:
        record.ai_evaluation_json = result.value
    return int(result.value["score"]), None


# ── Helpers ──────────────────────────────────────────────────────────────────


def _question_type(question: Any) -> str:
    return str(getattr(question, "question_type", None) or question_types.SHORT_ANSWER)


def _question_weight(question: Any) -> float:
    """The stored weight; a row written before weights existed counts fully."""
    return float(getattr(question, "weight", None) or 1.0)


def weighted_mean(items: Sequence[ItemEvaluation]) -> int:
    """The weighted mean of the SCORED items (graded and unanswered)."""
    scored = [(item.score, item.weight) for item in items if item.score is not None]
    total = sum(max(0.0, weight) for _, weight in scored)
    if total <= 0:
        return int(round(sum(score for score, _ in scored) / len(scored)))
    return int(
        round(
            sum(float(score) * max(0.0, weight) for score, weight in scored)
            / total
        )
    )


def _log_not_assessed(
    context: ItemContext, skill: ContractSkill, question_id: Any, failure: str
) -> None:
    logger.warning(
        "miti.item_not_assessed link_id=%s skill_id=%s question_id=%s reason=%s",
        context.link_id, skill.id, question_id, failure,
    )


async def _record_evidence(
    session: Any,
    context: ItemContext,
    skill: ContractSkill,
    question: Any,
    records: Sequence[Any],
) -> None:
    """File the answers through THE ledger writer before the grade is asked for.

    Evidence is what was read; a grade is what was concluded from it, so the
    trail is written whether or not the grade succeeds. The writer is
    idempotent, so an answer already filed during the conversation is a no-op.
    """
    from app.services.assessment_pipeline import evidence as answer_evidence

    if (deferred := _DEFERRED.get()) is not None:
        # Skills graded concurrently: the write waits for its skill's turn, in
        # contract order, after every model call (`evaluate_skills`).
        deferred.append(lambda: _record_evidence(session, context, skill, question, records))
        return
    await answer_evidence.backfill_answer_evidence(
        session,
        tenant_id=context.tenant_id,
        job_id=context.job_id,
        link_id=context.link_id,
        candidate_id=context.candidate_id,
        skill_id=skill.id,
        skill_name=skill.name,
        skill_bucket=skill.bucket,
        question_id=getattr(question, "id", None),
        records=records,
    )


def _own_message_ids(questions: Sequence[Any], locators: Mapping[str, Sequence[Any]]) -> tuple[uuid.UUID, ...]:
    """The skill's own answers, which a passage read leaves out."""
    own: list[uuid.UUID] = []
    for question in questions:
        for record in locators.get(str(question.id), ()):
            message_id = getattr(record, "message_id", None)
            if message_id is not None and message_id not in own:
                own.append(message_id)
    return tuple(own)


#: Set while skills are graded concurrently: the ledger writes of one skill,
#: kept to run after every model call, in contract order.
_DEFERRED: ContextVar[list[Callable[[], Awaitable[None]]] | None] = ContextVar("miti_deferred_writes", default=None)


@dataclass(frozen=True)
class _Retrieval:
    """What the passage read produced for one skill. In-process only."""

    status: str = RETRIEVAL_NOT_REQUESTED
    reason: str | None = None
    pieces: tuple[Any, ...] = ()
    text: str = ""


_NOT_REQUESTED = _Retrieval()


async def _read_passages(
    session: Any,
    *,
    context: ItemContext,
    skill: ContractSkill,
    questions: Sequence[Any],
    locators: Mapping[str, Sequence[Any]],
    passages: PassageReader | None,
) -> _Retrieval:
    """Ask the injected reader for related passages, once per skill.

    Asked only for a bucket in `RETRIEVED_BUCKETS` and only when a reader was
    supplied; otherwise the skill records `not_requested`. The skill's OWN
    answers are excluded by message id, so the judge is never shown the answer
    it is grading a second time dressed up as corroboration.
    """
    if passages is None or skill.bucket not in RETRIEVED_BUCKETS:
        return _NOT_REQUESTED
    read = await passages(
        session,
        tenant_id=context.tenant_id,
        link_id=context.link_id,
        skill=skill,
        exclude_message_ids=_own_message_ids(questions, locators),
    )
    if read.degraded:
        # Recorded, never silent, never fatal. The reader has already logged
        # `evidence_retrieval.degraded`; this names the skill it cost.
        logger.warning(
            "miti.passages_degraded link_id=%s skill_id=%s reason=%s",
            context.link_id, skill.id, read.reason,
        )
        return _Retrieval(
            status=RETRIEVAL_DEGRADED,
            reason=read.reason,
            pieces=tuple(read.pieces),
            text=read.text if read.pieces else "",
        )
    return _Retrieval(status=RETRIEVAL_USED, pieces=tuple(read.pieces), text=read.text)


def _grade_skill(
    skill: ContractSkill,
    items: Sequence[ItemEvaluation],
    used: Sequence[str],
    retrieval: _Retrieval = _NOT_REQUESTED,
) -> SkillGrade:
    """Fold a skill's items into ONE grade. Never invents a score.

    * no item at all, or every SUBSTANTIVE item failed evaluation: not assessed;
    * nothing substantive was given: unanswered, `UNANSWERED_SCORE`;
    * otherwise graded on the scored items, flagged partially assessed when
      some substantive item could not be evaluated.
    """
    failed = [item for item in items if item.status == ANSWER_NOT_ASSESSED]
    graded = [item for item in items if item.status == ANSWER_GRADED]
    if not items or (failed and not graded):
        return SkillGrade(
            skill_id=skill.id,
            name=skill.name,
            bucket=skill.bucket,
            priority=skill.priority,
            status=ANSWER_NOT_ASSESSED,
            score=None,
            grade=None,
            items=tuple(items),
            used_answers=tuple(used),
            passages=retrieval.pieces,
            retrieval=retrieval.status,
            retrieval_reason=retrieval.reason,
        )
    if not graded:
        return SkillGrade(
            skill_id=skill.id,
            name=skill.name,
            bucket=skill.bucket,
            priority=skill.priority,
            status=ANSWER_UNANSWERED,
            score=UNANSWERED_SCORE,
            grade=rating.grade_for_percent(UNANSWERED_SCORE) or rating.GRADE_NOT,
            items=tuple(items),
            used_answers=(),
            passages=retrieval.pieces,
            retrieval=retrieval.status,
            retrieval_reason=retrieval.reason,
        )
    score = weighted_mean(items)
    return SkillGrade(
        skill_id=skill.id,
        name=skill.name,
        bucket=skill.bucket,
        priority=skill.priority,
        status=ANSWER_GRADED,
        score=score,
        grade=rating.grade_for_percent(score) or rating.GRADE_NOT,
        partially_assessed=bool(failed),
        items=tuple(items),
        used_answers=tuple(used),
        passages=retrieval.pieces,
        retrieval=retrieval.status,
        retrieval_reason=retrieval.reason,
    )


# ── The two methods ──────────────────────────────────────────────────────────


async def _rubric_scored(
    session: Any,
    *,
    context: ItemContext,
    skill: ContractSkill,
    questions: Sequence[Any],
    answers: Mapping[str, Sequence[str]],
    locators: Mapping[str, Sequence[Any]],
    structured: Mapping[str, Any],
    invoke: Invoke,
    passages: PassageReader | None = None,
) -> SkillGrade:
    """Must-have and Nice-to-have: each answer against ITS OWN question's rubric.

    Related passages are read ONCE, lazily, before the first rubric judgement,
    so a skill with nothing substantive to judge costs no retrieval.
    """
    from app.services.assessment_formats import rendering as format_rendering
    from app.services.assessment_formats import scoring as format_scoring

    items: list[ItemEvaluation] = []
    used: list[str] = []
    retrieval: _Retrieval | None = None
    for question in questions:
        key = str(question.id)
        answer = " ".join(answers.get(key, []))
        question_type = _question_type(question)
        weight = _question_weight(question)
        record = structured.get(key)

        if question_type in question_types.OBJECTIVE_TYPES:
            if record is not None and record.auto_score is None and (
                format_scoring.RESULT_NOT_ASSESSED
                in ((getattr(record, "ai_evaluation_json", None) or {}).get("blank_results") or [])
            ):
                # The answer was given and a model could not judge a synonym:
                # not assessed, never unanswered and never marked wrong.
                _log_not_assessed(context, skill, question.id, FAILURE_EVALUATION_DEGRADED)
                items.append(
                    ItemEvaluation(
                        question.id, ANSWER_NOT_ASSESSED, None, weight, METHOD_OBJECTIVE,
                        FAILURE_EVALUATION_DEGRADED,
                    )
                )
                continue
            if record is None or record.auto_score is None:
                items.append(ItemEvaluation(question.id, ANSWER_UNANSWERED, UNANSWERED_SCORE, weight, METHOD_UNANSWERED))
                continue
            used.append(
                compensation_guard.redact_answer(question.prompt, answer)
                or format_rendering.transcript_line(
                    question_type,
                    dict(getattr(question, "payload_json", None) or {}),
                    dict(record.answer_json or {}),
                )
            )
            items.append(
                ItemEvaluation(
                    question.id, ANSWER_GRADED, int(round(float(record.auto_score) * 100)), weight, METHOD_OBJECTIVE
                )
            )
            continue

        if question_type == question_types.CODING:
            # Only a paper asks one, and its answer is reviewed, not read here.
            raise ValueError(f"question {key} is a coding question, which this stage does not grade")

        if question_type == interview.QUESTION_TYPE:

            async def related() -> str:
                nonlocal retrieval
                if retrieval is None:
                    retrieval = await _read_passages(
                        session, context=context, skill=skill, questions=questions,
                        locators=locators,
                        passages=passages,
                    )
                return retrieval.text

            def record_evidence(question: Any = question, key: str = key) -> Awaitable[None]:
                return _record_evidence(session, context, skill, question, locators.get(key, ()))

            item, said = await _interview_item(
                session, question=question, record=record, answers=answers.get(key, []),
                context=context, skill=skill, invoke=invoke, related=related,
                record_evidence=record_evidence,
            )
            if said is not None:
                used.append(compensation_guard.redact_answer(question.prompt, said))
            items.append(item)
            continue

        # Prose. A non-answer never reaches a scoring prompt: empty, gibberish
        # and single-token answers are settled deterministically, which is the
        # only reason a model outage cannot turn keyboard mash into a grade.
        verdict = answer_quality.assess(answer)
        if not verdict.substantive:
            if answer:
                logger.info(
                    "miti.insufficient_answer link_id=%s question_id=%s reason=%s",
                    context.link_id, question.id, verdict.reason,
                )
            items.append(ItemEvaluation(question.id, ANSWER_UNANSWERED, UNANSWERED_SCORE, weight, METHOD_UNANSWERED))
            continue
        used.append(compensation_guard.redact_answer(question.prompt, answer))
        await _record_evidence(session, context, skill, question, locators.get(key, ()))
        doubt: str | None = None
        prompt: str | None = None
        if question_type == question_types.EVIDENCE_BASED:
            score, prose_failure = await _format_evaluation(
                session, skill=skill, question=question, answer=answer, record=record
            )
            method = METHOD_EVIDENCE
        else:
            rubric = question.rubric_json
            method = METHOD_RUBRIC
            if not rubric:
                # A rubric-scored row with no stored rubric: the general
                # standard the question writer itself falls back to, and the
                # method says so rather than presenting it as the row's rubric.
                from app.services.ppi_interview import DEFAULT_RUBRIC

                rubric = DEFAULT_RUBRIC
                method = METHOD_GENERAL_STANDARD
            if retrieval is None:
                retrieval = await _read_passages(
                    session,
                    context=context,
                    skill=skill,
                    questions=questions,
                    locators=locators,
                    passages=passages,
                )
            graded = await _rubric_judgement(
                session,
                must_have=skill.bucket == BUCKET_MUST_HAVE,
                framing=question.prompt,
                rubric=rubric,
                answer=answer,
                invoke=invoke,
                related=retrieval.text,
                leadership_needs=context.leadership_needs,
            )
            score, prose_failure, doubt = graded.judged.score, graded.judged.failure, graded.doubt
            prompt = graded.judged.prompt if criteria_on() else None
        if score is None:
            _log_not_assessed(context, skill, question.id, prose_failure or FAILURE_EVALUATION_DEGRADED)
            items.append(ItemEvaluation(question.id, ANSWER_NOT_ASSESSED, None, weight, method, prose_failure))
        else:
            items.append(ItemEvaluation(question.id, ANSWER_GRADED, score, weight, method, doubt=doubt, prompt=prompt))
    return _grade_skill(skill, items, used, retrieval or _NOT_REQUESTED)


async def _behavioural(
    session: Any,
    *,
    context: ItemContext,
    skill: ContractSkill,
    questions: Sequence[Any],
    answers: Mapping[str, Sequence[str]],
    locators: Mapping[str, Sequence[Any]],
    invoke: Invoke,
    passages: PassageReader | None = None,
) -> SkillGrade:
    """Behavioural: ONE judgement across everything said about the skill.

    Splitting it per question would be worse, not better: a competency is
    demonstrated across a conversation, and three judgements of three fragments
    average out exactly the pattern the skill exists to see.
    """
    collected: list[str] = []
    for question in questions:
        key = str(question.id)
        answered = [
            answer for answer in answers.get(key, []) if answer_quality.is_substantive(answer)
        ]
        if not answered:
            continue
        collected.extend(answered)
        await _record_evidence(session, context, skill, question, locators.get(key, ()))
    if not collected:
        return _grade_skill(
            skill,
            [ItemEvaluation(None, ANSWER_UNANSWERED, UNANSWERED_SCORE, 1.0, METHOD_UNANSWERED)],
            (),
        )
    retrieval = await _read_passages(
        session,
        context=context,
        skill=skill,
        questions=questions,
        locators=locators,
        passages=passages,
    )
    framing = (
        f"Behavioural skill '{skill.name}'. "
        f"The candidate answered {len(collected)} question(s) probing it."
    )
    graded = await _rubric_judgement(
        session,
        framing=framing,
        rubric=BEHAVIOURAL_STANDARD,
        answer="\n".join(f"- {item}" for item in collected),
        invoke=invoke,
        related=retrieval.text,
        leadership_needs=context.leadership_needs,
    )
    score, failure = graded.judged.score, graded.judged.failure
    if score is None:
        _log_not_assessed(context, skill, None, failure or FAILURE_EVALUATION_DEGRADED)
        item = ItemEvaluation(None, ANSWER_NOT_ASSESSED, None, 1.0, METHOD_BEHAVIOURAL_STANDARD, failure)
    else:
        item = ItemEvaluation(
            None, ANSWER_GRADED, score, 1.0, METHOD_BEHAVIOURAL_STANDARD,
            prompt=graded.judged.prompt if criteria_on() else None,
        )
    return _grade_skill(skill, [item], collected, retrieval)


# ── The entry points ─────────────────────────────────────────────────────────


async def evaluate_skill(
    session: Any,
    *,
    context: ItemContext,
    skill: ContractSkill,
    questions: Sequence[Any],
    answers: Mapping[str, Sequence[str]],
    locators: Mapping[str, Sequence[Any]],
    structured: Mapping[str, Any],
    invoke: Invoke,
    passages: PassageReader | None = None,
) -> SkillGrade:
    """Grade ONE contract skill from the questions the candidate was asked on it.

    `questions` are this candidate's `candidate_questions` rows for the skill,
    each carrying the prompt and the rubric written with it. A skill with no
    question issued is NOT ASSESSED rather than unanswered: the candidate was
    never asked, so nothing about them has been learned, and grading it Not
    Matching would fail an essential skill over a platform defect.
    """
    if not questions:
        _log_not_assessed(context, skill, None, FAILURE_NO_QUESTION)
        return _grade_skill(
            skill,
            [ItemEvaluation(None, ANSWER_NOT_ASSESSED, None, 1.0, METHOD_UNANSWERED, FAILURE_NO_QUESTION)],
            (),
        )
    interviewed = all(_question_type(q) == interview.QUESTION_TYPE for q in questions)
    if skill.bucket == BUCKET_BEHAVIOURAL and not interviewed:
        return await _behavioural(
            session,
            context=context,
            skill=skill,
            questions=questions,
            answers=answers,
            locators=locators,
            invoke=invoke,
            passages=passages,
        )
    if skill.bucket not in _RUBRIC_SCORED_BUCKETS and not interviewed:
        raise ValueError(f"unknown skill bucket {skill.bucket!r}")
    return await _rubric_scored(
        session,
        context=context,
        skill=skill,
        questions=questions,
        answers=answers,
        locators=locators,
        structured=structured,
        invoke=invoke,
        passages=passages,
    )


async def evaluate_skills(
    session: Any,
    *,
    context: ItemContext,
    skills: Sequence[ContractSkill],
    questions: Sequence[Any],
    answers: Mapping[str, Sequence[str]],
    locators: Mapping[str, Sequence[Any]],
    structured: Mapping[str, Any],
    invoke: Invoke,
    passages: PassageReader | None = None,
) -> tuple[SkillGrade, ...]:
    """Every skill in the contract, in contract order.

    `passages` is the injected Evidence RAG reader (`PassageReader`). None is
    an explicit choice by the caller, recorded as `not_requested` on every
    skill; it is never read as "retrieval found nothing".

    `GRADING_CONCURRENCY` above one grades that many skills at once. One
    `AsyncSession` is not safe to share across concurrent tasks, so nothing
    touches the session while the model calls run: the passage reads come
    first, one skill at a time in contract order; the model calls run
    concurrently; then every skill's ledger writes run, one skill at a time,
    in contract order. The grades are the same either way. One (the default)
    grades one skill at a time, as before.
    """
    from app.core.config import get_settings

    by_skill: dict[uuid.UUID, list[Any]] = {}
    for question in questions:
        skill_id = getattr(question, "competency_id", None)
        if skill_id is None:
            continue
        by_skill.setdefault(skill_id, []).append(question)

    def one(skill: ContractSkill, reader: PassageReader | None) -> Awaitable[SkillGrade]:
        return evaluate_skill(
            session, context=context, skill=skill, questions=by_skill.get(skill.id, []), answers=answers,
            locators=locators, structured=structured, invoke=invoke, passages=reader,
        )

    limit = max(1, int(get_settings().grading_concurrency))
    if limit == 1:
        return tuple([await one(skill, passages) for skill in skills])

    read: dict[uuid.UUID, Any] = {}
    if passages is not None:
        for skill in skills:
            if skill.bucket in RETRIEVED_BUCKETS and by_skill.get(skill.id):
                read[skill.id] = await passages(
                    session, tenant_id=context.tenant_id, link_id=context.link_id, skill=skill,
                    exclude_message_ids=_own_message_ids(by_skill[skill.id], locators),
                )

    async def replay(session: Any, *, skill: ContractSkill, **_: Any) -> Any:
        return read[skill.id]

    gate = asyncio.Semaphore(limit)

    async def graded(skill: ContractSkill) -> tuple[SkillGrade, list[Callable[[], Awaitable[None]]]]:
        writes: list[Callable[[], Awaitable[None]]] = []
        async with gate:
            # Each task runs in its own copy of the context.
            _DEFERRED.set(writes)
            grade = await one(skill, replay if passages is not None else None)
        return grade, writes

    done = await asyncio.gather(*(graded(skill) for skill in skills))
    for _grade, writes in done:
        for write in writes:
            await write()
    return tuple(grade for grade, _ in done)
