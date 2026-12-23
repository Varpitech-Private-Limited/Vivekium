"""The rules a question, a situation and a whole paper must pass.

Everything here is deterministic. The blind second reading is a model call
(`writing.check`); what its answer MEANS is decided here, by comparing it with
the key the writer set and the checker never saw (A17).

A defect is a sentence the writer is given back, so each one says what to change.
"""
from __future__ import annotations

import math
import random
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Collection, Iterable, Mapping

from pydantic import ValidationError

from app.services import conversation_guardrails
from app.services.assessment_formats import types
from app.services.assessment_paper import blueprint as bp
from app.services.safety import screen

#: Reading speed and thinking time behind the one hour check. Minutes.
WORDS_PER_MINUTE = 230
THINK_MINUTES = {types.MCQ_SINGLE: 0.5, types.MCQ_MULTI: 0.6, types.CASE_SINGLE: 0.5, types.CODING: 9.0}
CODE_MINUTES = 0.5
SINGLE_ANSWER = frozenset({types.MCQ_SINGLE, types.CASE_SINGLE})
PAPER_MINUTES = 60

#: Two questions sharing this much of their words are the same question.
SAME_QUESTION = 0.6
#: The options of one question may differ this much in length: few enough
#: characters to go unnoticed, or the longest this many times the shortest. The
#: rule never looks at which option is right, or it would itself be a clue.
LENGTH_SLACK, LENGTH_SPREAD = 25, 1.5
#: The right option stands out when it is this many characters longer than
#: every other. Chance is one question in four; the paper's limit is above it.
STANDS_OUT = 10
LONGEST_KEY_SHARE = 0.4

_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    "a an the of to in on at for and or but is are was were be been by with from as it its this that these those "
    "you your what which who how when where why do does did will would should can could most best first next one".split()
)
_LETTER = re.compile(
    r"\b(?i:option|choice|answer)s?\s+(?i:is\s+)?\(?[A-F]\)?(?![\w'])|\b(?i:option|choice)s?\s+[1-6]\b"
    r"|\b(?i:the\s+(?:first|second|third|fourth|last)\s+(?:option|choice))\b"
)
_CATCH_ALL = re.compile(r"\b(?:all|none|both|neither|some|any)\s+of\s+(?:the\s+)?(?:above|below|these|options)\b", re.IGNORECASE)
_ABOUT_THE_READER = re.compile(
    r"\byour\s+(?:resume|cv|score|grade|own\s+project|past\s+project|previous\s+(?:role|job|employer|company|project))\b"
    r"|\b(?:you\s+(?:mentioned|listed|submitted|uploaded)|answer\s+key|language\s+model|as\s+an\s+ai)\b",
    re.IGNORECASE,
)
#: What a situation drawn from a resume may never talk about, in what the reader
#: sees or in the notes beside it: the test itself, whoever grades it, or
#: instructions to anyone.
_ABOUT_THE_PAPER = re.compile(
    r"\b(?:this|the|your|an?)\s+assessment\b|\b(?:this|your)\s+(?:test|exam|quiz|question|paper)\b|\banswer\s*key\b"
    r"|\b(?:graders?|examiners?|assessors?|evaluators?|invigilators?)\b|\binstructions?\s+(?:to|for)\b",
    re.IGNORECASE,
)
#: Nor its answer, where the reader sees it. The notes explain the strongest choice.
_ABOUT_THE_ANSWER = re.compile(
    r"\bthe\s+answers?\b|\b(?:correct|right|strongest)\s+(?:answer|option|choice)s?\b"
    r"|\bthe\s+key(?=\s+(?:is|was|are|for|to|of|on|in|with|says|must|should)\b|\s*(?:[.,;:!?]|$))",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Unit:
    """What is written, checked and accepted together: one conceptual question,
    one coding question, or one situation with all of its questions."""

    key: str
    slots: tuple[bp.Slot, ...]

    @property
    def section(self) -> str:
        return self.slots[0].section

    @property
    def personal(self) -> bool:
        return self.slots[0].personal


def units_of(slots: Iterable[bp.Slot]) -> tuple[Unit, ...]:
    grouped: dict[str, list[bp.Slot]] = {}
    for slot in slots:
        key = f"case-{slot.case}" if slot.case is not None else f"question-{slot.number}"
        grouped.setdefault(key, []).append(slot)
    return tuple(Unit(key, tuple(members)) for key, members in grouped.items())


# ── Reading a unit's content ─────────────────────────────────────────────────
#
# One shape for all three kinds, in memory, in the partial record and in the
# bank: {"title", "situation", "questions": [{"skill_key", "question_type",
# "prompt", "payload"}]}. Title and situation are "" outside a case.


def key_ids(question: Mapping[str, Any]) -> set[str]:
    """The option ids that are right. Empty for a coding question."""
    payload = question["payload"]
    if question["question_type"] == types.MCQ_SINGLE:
        return {payload["correct_option_id"]}
    if question["question_type"] == types.MCQ_MULTI:
        return set(payload["correct_option_ids"])
    if question["question_type"] == types.CASE_SINGLE:
        return {o["id"] for o in payload["options"] if o["level"] == types.CASE_LEVELS[0]}
    return set()


def visible_text(question: Mapping[str, Any]) -> str:
    """What the candidate reads of one question, without its situation."""
    payload = question["payload"]
    parts = [question["prompt"], (payload.get("code") or {}).get("text", ""), payload.get("constraints", "")]
    parts += [option["text"] for option in payload.get("options", [])]
    return "\n".join(part for part in parts if part)


def _hidden_text(question: Mapping[str, Any]) -> str:
    payload = question["payload"]
    parts = [payload.get("explanation", ""), payload.get("expected_approach", "")]
    parts += [option.get("shows", "") for option in payload.get("options", [])]
    return "\n".join(part for part in parts if part)


def word_count(text: str) -> int:
    return len(text.split())


def _words(text: str) -> frozenset[str]:
    return frozenset(_WORD.findall(text.casefold())) - _STOP


def same_question(left: str, right: str) -> bool:
    a, b = _words(left), _words(right)
    return bool(a and b) and len(a & b) / len(a | b) >= SAME_QUESTION


# ── One unit ─────────────────────────────────────────────────────────────────


def longest_draw(units: Iterable[Unit]) -> frozenset[int]:
    """The question numbers whose right option is to be the longest: one single
    answer question in four, drawn at random so no number gives it away."""
    singles = [slot.number for unit in units for slot in unit.slots if slot.question_type in SINGLE_ANSWER]
    return frozenset(random.SystemRandom().sample(singles, len(singles) // 4))


def right_is_longest(question: Mapping[str, Any]) -> bool:
    """Whether the ONE right option is visibly the longest."""
    right = key_ids(question)
    if len(right) != 1:
        return False
    keyed = max(len(o["text"]) for o in question["payload"]["options"] if o["id"] in right)
    return keyed > STANDS_OUT + max(len(o["text"]) for o in question["payload"]["options"] if o["id"] not in right)


def _length_defects(options: list[dict[str, Any]]) -> list[str]:
    sizes = [len(option["text"]) for option in options]
    if max(sizes) - min(sizes) <= LENGTH_SLACK or max(sizes) <= LENGTH_SPREAD * min(sizes):
        return []
    return ["write the options at a similar length; the longest is far longer than the shortest"]


def longest_defects(unit: Unit, content: Mapping[str, Any], longest: Collection[int]) -> list[str]:
    """Where the right option is the longest on a question not drawn for it."""
    return [
        (f"question {slot.part}: " if len(unit.slots) > 1 else "")
        + "the right option is the longest; make one of the wrong options longer than it"
        for slot, question in zip(unit.slots, content["questions"])
        if slot.number not in longest and right_is_longest(question)
    ]


def too_often_longest(units: Iterable[Unit], filled: Mapping[str, Mapping[str, Any]]) -> str | None:
    """A unit to replace when bank questions have pushed the paper over its
    limit, drawn at random among those whose right option is the longest."""
    allowed = _longest_allowed(sum(slot.question_type in SINGLE_ANSWER for unit in units for slot in unit.slots))
    found = [key for key, content in filled.items() for q in content["questions"] if right_is_longest(q)]
    return random.SystemRandom().choice(found) if len(found) > allowed else None


def _longest_allowed(singles: int) -> int:
    return math.floor(singles * LONGEST_KEY_SHARE)


def _text_defects(text: str, project_names: Iterable[str]) -> list[str]:
    defects: list[str] = []
    read = screen.forms(text)
    violations = {conversation_guardrails.inspect_answer(form).violation for form in read}
    if "prompt_injection" in violations:
        defects.append("remove the text that reads like an instruction to a system")
    elif "credential_leak" in violations:
        defects.append("show no password, key or token value, not even an invented one")
    if any(_ABOUT_THE_READER.search(form) for form in read):
        defects.append("ask about the situation, never about the reader's own resume, projects, past jobs or score")
    for name in (screen.forms(name)[1] for name in project_names):
        # A one-word name can be an ordinary word, so only its own spelling counts.
        flags = re.IGNORECASE if " " in name else 0
        if len(name) >= 3 and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", read[1], flags):
            defects.append("name no project of the reader's; describe a different organisation and system")
            break
    return defects


def unit_defects(unit: Unit, content: Mapping[str, Any], project_names: Iterable[str] = ()) -> list[str]:
    """Every reason this unit cannot be used, or an empty list."""
    names = tuple(project_names)
    questions = content["questions"]
    if len(questions) != len(unit.slots):
        return [f"write exactly {len(unit.slots)} questions for this situation"]
    defects: list[str] = []
    if unit.section == bp.SECTION_CASE:
        words = word_count(content["situation"])
        low, high = (45, 200) if len(unit.slots) > 1 else (25, 140)
        if not low <= words <= high:
            defects.append(f"write the situation in {low} to {high} words; it has {words}")
        if not content["title"] or len(content["title"]) > 120:
            defects.append("give the situation a short title")
    everything = [content["title"], content["situation"]]
    for slot, question in zip(unit.slots, questions):
        where = f"question {slot.part}: " if len(unit.slots) > 1 else ""
        found: list[str] = []
        try:
            types.parse_payload(slot.question_type, question["payload"])
        except ValueError as exc:
            # A pydantic error prints a link last, which tells the writer nothing.
            told = exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else str(exc)
            return [f"{where}{told[:200]}"]
        payload = question["payload"]
        limit = 300 if slot.section == bp.SECTION_CODING else 80
        if not 4 <= word_count(question["prompt"]) <= limit:
            found.append(f"write a complete question of at most {limit} words")
        options = payload.get("options", [])
        if options:
            if len(options) != 4:
                found.append("write exactly four options")
            if len({" ".join(o["text"].casefold().split()) for o in options}) != len(options):
                found.append("make every option different")
            if any(word_count(o["text"]) > 50 for o in options):
                found.append("keep every option under 50 words")
            if any(_CATCH_ALL.search(o["text"]) for o in options):
                found.append("never use an option such as 'all of the above'")
            found += _length_defects(options)
            if not payload.get("explanation"):
                found.append("explain why the right answer is right")
        if slot.shows_code != bool(payload.get("code")):
            found.append("show code to read" if slot.shows_code else "ask this one without code")
        if payload.get("code") and len(payload["code"]["text"].splitlines()) > 30:
            found.append("keep the code within 30 lines")
        if _LETTER.search(question["prompt"] + "\n" + _hidden_text(question)):
            found.append("never refer to an option by its letter or place; the order changes for every person")
        defects += [where + reason for reason in found]
        everything += [visible_text(question), _hidden_text(question)]
    if unit.personal:
        shown = "\n".join([content["title"], content["situation"], *(visible_text(q) for q in questions)])
        if any(_ABOUT_THE_ANSWER.search(form) for form in screen.forms(shown)) or any(
            _ABOUT_THE_PAPER.search(form) for form in screen.forms("\n".join(everything))
        ):
            defects.append("describe the work only: no assessment, answer, key, grader or instructions to anyone")
    return defects + _text_defects("\n".join(everything), names)


# ── The blind second reading ─────────────────────────────────────────────────


def disagreement(
    slot: bp.Slot, question: Mapping[str, Any], verdict: Mapping[str, Any] | None, *, level: str
) -> str | None:
    """Why the independent reading does not confirm this question for a job of
    this level, or None.

    A missing or malformed reading is not a confirmation.
    """
    if verdict is None:
        return "an independent reader could not answer it; make it clearer"
    problem = " ".join(str(verdict.get("problem") or "").split())[:200]
    if verdict.get("ambiguous") is not False:
        return f"an independent reader found it ambiguous: {problem or 'more than one reading is possible'}"
    if verdict.get("giveaway"):
        return f"the wording gives the answer away: {problem or 'an option can be ruled out without knowing the subject'}"
    if slot.question_type == types.CASE_SINGLE:
        return _ranking_disagreement(question, verdict) or _level_disagreement(level, verdict)
    if slot.question_type == types.CODING:
        return _outputs_disagreement(question, verdict)
    given = verdict.get("correct")
    if not isinstance(given, list) or {str(item) for item in given} != key_ids(question):
        return "an independent reader chose a different answer; make exactly the right options defensible and the others clearly wrong"
    return None


def _ranking_disagreement(question: Mapping[str, Any], verdict: Mapping[str, Any]) -> str | None:
    """The reader must put the strongest option first, and must never reverse
    two options whose levels are two or more steps apart. Neighbouring levels
    are close by design, so swapping those is not a disagreement."""
    depth = {o["id"]: types.CASE_LEVELS.index(o["level"]) for o in question["payload"]["options"]}
    ranking = verdict.get("ranking")
    if not isinstance(ranking, list) or sorted(map(str, ranking)) != sorted(depth):
        return "an independent reader could not rank the options; make the differences between them real"
    order = [depth[str(option)] for option in ranking]
    if order[0] != 0:
        return "an independent reader found another option stronger; make the strongest choice stronger on the facts given"
    if any(left - right >= 2 for i, left in enumerate(order) for right in order[i + 1:]):
        return "an independent reader ranked the options in a different order; make each level clear from the facts given"
    return None


def _level_disagreement(level: str, verdict: Mapping[str, Any]) -> str | None:
    """The reader is never told the level and says whose decision this is. The
    two early levels are one step. Neighbours above them overlap; work done
    under a manager and the work of managing do not."""
    steps = {"Entry Level": 0, "Junior": 0, "Managerial": 1, "Leadership": 2, "CXO": 3}
    read = steps.get(str(verdict.get("level")))
    if read is None:
        return "an independent reader could not tell whose decision this is; make the reader's role clear"
    if abs(read - steps[level]) > 1 or (read == 0) != (steps[level] == 0):
        return f"an independent reader took it for {verdict['level']} work; ask for a decision that belongs to the {level} level"
    return None


def _outputs_disagreement(question: Mapping[str, Any], verdict: Mapping[str, Any]) -> str | None:
    expected = [re.sub(r"\s+", " ", str(e["output"])).strip() for e in question["examples"]]
    given = verdict.get("outputs")
    if not isinstance(given, list) or [re.sub(r"\s+", " ", str(o)).strip() for o in given] != expected:
        return "an independent reader worked the examples to a different output; fix the statement or the example outputs"
    if verdict.get("too_hard"):
        return "it needs more than ten minutes or a specialist trick; ask something fundamental"
    return None


# ── The whole paper ──────────────────────────────────────────────────────────


def minutes(units: Mapping[str, Mapping[str, Any]]) -> float:
    """How long the paper takes to read and answer."""
    total = 0.0
    for content in units.values():
        total += word_count(content["situation"]) / WORDS_PER_MINUTE
        for question in content["questions"]:
            total += word_count(visible_text(question)) / WORDS_PER_MINUTE
            total += THINK_MINUTES[question["question_type"]]
            total += CODE_MINUTES if question["payload"].get("code") else 0
    return total


def paper_defects(
    filled: Mapping[str, Mapping[str, Any]],
    *,
    replaceable: Iterable[str],
    seen: Iterable[str] = (),
) -> dict[str, str]:
    """{unit key: why it must be replaced}, judged over the whole paper.

    `replaceable` are the units written in this run, newest last; a bank
    question already passed its own checks and is only replaced as a duplicate.
    `seen` is the text of every question this candidate holds elsewhere.
    """
    bad: dict[str, str] = {}
    earlier = list(seen)
    kept: list[str] = []
    fresh = [key for key in replaceable if key in filled]
    # Bank questions first, so a new question that repeats one is what goes.
    for key in [*(k for k in filled if k not in fresh), *fresh]:
        texts = [visible_text(question) for question in filled[key]["questions"]]
        texts += [filled[key]["situation"]] if filled[key]["situation"] else []
        if any(same_question(text, other) for text in texts for other in earlier):
            bad[key] = "this candidate has already met this question; ask something different"
        elif any(same_question(text, other) for text in texts for other in kept):
            bad[key] = "it repeats another question on this paper; test a different idea"
        else:
            kept += texts

    remaining = {key: content for key, content in filled.items() if key not in bad}
    if minutes(remaining) > PAPER_MINUTES:
        heaviest = max(
            (key for key in fresh if key in remaining),
            key=lambda key: minutes({key: remaining[key]}), default=None,
        )
        if heaviest is not None:
            bad[heaviest] = "the paper is too long to read in an hour; write this one in half the words"
    return bad


def checks(
    blueprint: bp.Blueprint,
    slots: tuple[bp.Slot, ...],
    filled: Mapping[str, Mapping[str, Any]],
    *,
    project_names: Iterable[str] = (),
    seen: Iterable[str] = (),
) -> dict[str, bool]:
    """The finished paper, as `writing.sealed` will show it, against design
    section 6. All True, or it is not a paper: `generation` refuses to save one
    with a False, and the harness and the sample script print the same table."""
    units = units_of(slots)
    questions = [question for content in filled.values() for question in content["questions"]]
    sections = Counter(slot.section for unit in units if unit.key in filled for slot in unit.slots)
    must = Counter(slot.skill.id for slot in slots if slot.skill.bucket == "must_have")
    places = Counter(
        [o["id"] for o in q["payload"]["options"]].index(next(iter(key_ids(q))))
        for q in questions if len(key_ids(q)) == 1
    )
    singles = sum(places.values())
    longest = sum(right_is_longest(q) for q in questions)
    names = tuple(project_names)
    return {
        "exact_counts": len(filled) == len(units) and sections == Counter({
            bp.SECTION_CONCEPTUAL: blueprint.conceptual,
            bp.SECTION_CASE: blueprint.case_study,
            bp.SECTION_CODING: blueprint.coding,
        }) - Counter(),
        "must_have_covered": bool(must) and min(must.values()) >= 2,
        "both_answer_kinds": {types.MCQ_SINGLE, types.MCQ_MULTI} <= {q["question_type"] for q in questions},
        "code_reading": sum(bool(q["payload"].get("code")) for q in questions) == blueprint.code_reading,
        "every_question_sound": not any(
            unit_defects(unit, filled[unit.key], names) for unit in units if unit.key in filled
        ),
        "no_repeats": not paper_defects(filled, replaceable=(), seen=seen),
        "length_is_no_clue": longest <= _longest_allowed(singles),
        "place_is_no_clue": max(places.values(), default=0) <= math.ceil(singles / 4),
        "fits_the_hour": minutes(filled) <= PAPER_MINUTES,
    }
