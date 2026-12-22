"""The model calls behind a paper: write questions, then check them blind.

The writer returns options as text with its key; the letters and their order
are set here, so the right option's place is spread evenly by construction. The
checker is a separate call that is sent the question and its options and never
the key (A17). Neither call holds a transaction or a lock.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.config import llm_providers
from app.prompts import fragments, registry
from app.services import llm_router
from app.services.assessment_formats import types
from app.services.assessment_paper import blueprint as bp
from app.services.assessment_paper.inputs import PaperInputs, PersonalContext
from app.services.assessment_paper.verify import Unit, right_may_be_longest

logger = logging.getLogger(__name__)

WRITE_TASK = "assessment_paper_writing"
CHECK_TASK = "assessment_paper_check"

WRITERS = {
    bp.SECTION_CONCEPTUAL: "assessment_paper_conceptual",
    bp.SECTION_CASE: "assessment_paper_case",
    bp.SECTION_CODING: "assessment_paper_coding",
}
CHECKERS = {
    bp.SECTION_CONCEPTUAL: "assessment_paper_check_conceptual",
    bp.SECTION_CASE: "assessment_paper_check_case",
    bp.SECTION_CODING: "assessment_paper_check_coding",
}

#: The languages a coding question may be answered in (A12).
LANGUAGES = ["python", "javascript", "typescript", "java", "csharp", "cpp", "go"]

_EM_DASH, _EN_DASH = chr(8212), chr(8211)


@dataclass(frozen=True)
class Revision:
    """Why a unit has to be written again, and what was wrong with the last one.
    `previous` is None when the slot is refilled with a different question."""

    reason: str
    previous: Mapping[str, Any] | None = None


class CallFailed(RuntimeError):
    """A model call that returned nothing usable. The caller records it and the
    questions it carried stay unfilled."""


def _clean(value: Any) -> str:
    text = str(value or "").replace("\r\n", "\n").strip()
    return text.replace(f" {_EM_DASH} ", ", ").replace(_EM_DASH, ", ").replace(_EN_DASH, "-")


def _line(value: Any) -> str:
    return " ".join(_clean(value).split())


async def _call(session: Any, task: str, prompt: str, payload: dict[str, Any], seconds: float) -> dict[str, Any]:
    try:
        raw = await llm_router.invoke_llm(
            task,
            [
                {"role": "system", "content": registry.render(
                    prompt,
                    authority_text_is_data=fragments.AUTHORITY_TEXT_IS_DATA,
                    candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA,
                )},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            response_format_json=True, session=session,
            total_budget=min(seconds, llm_providers.TASK_TOTAL_BUDGET[task]),
        )
        answer = json.loads(raw)
    except (llm_router.LLMUnavailableError, ValueError) as exc:
        logger.warning("assessment_paper.call_failed prompt=%s error=%s", prompt, type(exc).__name__)
        raise CallFailed(f"{prompt}:{type(exc).__name__}") from exc
    if not isinstance(answer, dict):
        raise CallFailed(f"{prompt}:NotAnObject")
    return answer


# ── Writing ──────────────────────────────────────────────────────────────────


def _asked(slot: bp.Slot) -> dict[str, Any]:
    asked: dict[str, Any] = {"skill": slot.skill.name, "what_good_looks_like": slot.skill.evidence_line}
    if slot.section == bp.SECTION_CONCEPTUAL:
        asked["answers"] = "several correct" if slot.question_type == types.MCQ_MULTI else "one correct"
        asked["show_code"] = slot.shows_code
    if slot.section != bp.SECTION_CODING and slot.question_type != types.MCQ_MULTI:
        asked["longest_option"] = "any" if right_may_be_longest(slot) else "one that is not the right one"
    return asked


def write_request(
    units: Sequence[Unit],
    inputs: PaperInputs,
    personal: PersonalContext | None,
    *,
    revisions: Mapping[str, Revision],
    avoid: Sequence[str],
) -> dict[str, Any]:
    """Exactly what the writer is sent.

    `personal` is refused for a bankable unit: a question the company reuses is
    never written with a candidate's text in the request (A19).
    """
    section = units[0].section
    if personal is not None and not all(unit.personal for unit in units):
        raise ValueError("a question for the bank is never written from a candidate's resume or projects")
    request: dict[str, Any] = {
        "job": inputs.for_writer(),
        "focus": bp.FOCUS[inputs.level][section],
        "do_not_repeat": list(avoid),
    }
    if section == bp.SECTION_CASE:
        request["situations"] = [
            {"case": unit.slots[0].case,
             "questions": [{"part": slot.part, **_asked(slot)} for slot in unit.slots]}
            for unit in units
        ]
    else:
        request["questions"] = [
            {"number": unit.slots[0].number, **_asked(unit.slots[0])} for unit in units
        ]
    if personal is not None:
        request["background_of_the_reader"] = personal.for_writer(
            {slot.skill.id for unit in units for slot in unit.slots}
        )
    fixes = [
        {"key": unit.slots[0].case or unit.slots[0].number, "fix": revisions[unit.key].reason,
         **({"your_last_version": revisions[unit.key].previous} if revisions[unit.key].previous else
            {"instruction": "write a completely different one"})}
        for unit in units if unit.key in revisions
    ]
    if fixes:
        request["write_these_again"] = fixes
    return request


async def write(
    session: Any,
    units: Sequence[Unit],
    inputs: PaperInputs,
    personal: PersonalContext | None,
    *,
    revisions: Mapping[str, Revision],
    avoid: Sequence[str],
    seconds: float,
) -> dict[str, dict[str, Any]]:
    """{unit key: content} for every unit the writer returned in full. A unit
    it left out or malformed is absent, and the caller asks again."""
    section = units[0].section
    answer = await _call(
        session, WRITE_TASK, WRITERS[section],
        write_request(units, inputs, personal, revisions=revisions, avoid=avoid), seconds,
    )
    returned: dict[Any, dict[str, Any]] = {}
    for item in answer.get("situations" if section == bp.SECTION_CASE else "questions") or []:
        if isinstance(item, dict):
            returned[str(item.get("case" if section == bp.SECTION_CASE else "number"))] = item
    written: dict[str, dict[str, Any]] = {}
    for unit in units:
        item = returned.get(str(unit.slots[0].case or unit.slots[0].number))
        if item is None:
            continue
        try:
            written[unit.key] = _content(unit, item)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            logger.info("assessment_paper.malformed unit=%s error=%s", unit.key, type(exc).__name__)
    return written


def _content(unit: Unit, item: dict[str, Any]) -> dict[str, Any]:
    if unit.section == bp.SECTION_CASE:
        parts = sorted(item["questions"], key=lambda q: int(q["part"]))
        if [int(q["part"]) for q in parts] != [slot.part for slot in unit.slots]:
            raise ValueError("parts missing")
        return {
            "title": _line(item["title"]), "situation": _clean(item["situation"]),
            "questions": [_choice(slot, q) for slot, q in zip(unit.slots, parts)],
        }
    slot = unit.slots[0]
    question = _coding(slot, item) if unit.section == bp.SECTION_CODING else _choice(slot, item)
    return {"title": "", "situation": "", "questions": [question]}


def _choice(slot: bp.Slot, item: dict[str, Any]) -> dict[str, Any]:
    case = slot.question_type == types.CASE_SINGLE
    options = [
        {"id": "", "text": _line(option["text"]),
         **({"level": _line(option["level"]).lower(), "shows": _line(option["shows"])} if case
            else {"right": option.get("correct") is True})}
        for option in item["options"]
    ]
    payload: dict[str, Any] = {"options": options, "explanation": _line(item.get("explanation"))}
    code = item.get("code")
    if not case and isinstance(code, dict) and code.get("text"):
        payload["code"] = {
            "language": _line(code.get("language") or "text"),
            "text": str(code["text"]).replace("\r\n", "\n").strip("\n").replace(_EM_DASH, "-"),
        }
    question = {
        "skill_key": bp.skill_key(slot.skill.name), "question_type": slot.question_type,
        "prompt": _line(item["prompt"]), "payload": payload,
    }
    return arrange(question, slot.number)


def arrange(question: dict[str, Any], number: int) -> dict[str, Any]:
    """The same question with its options relettered so that the right one falls
    in a place set by its number on the paper."""
    if question["question_type"] == types.CODING:
        return question
    payload = dict(question["payload"])
    right = {payload.pop("correct_option_id", None), *payload.pop("correct_option_ids", [])}
    options = [dict(option) for option in payload["options"]]
    for option in options:
        option["right"] = option.pop("right", False) or option["id"] in right or option.get("level") == types.CASE_LEVELS[0]
    first = next((i for i, option in enumerate(options) if option["right"]), 0)
    turn = (first - number) % len(options)
    options = options[turn:] + options[:turn]
    keyed = []
    for letter, option in zip("abcdefgh", options):
        option["id"] = letter
        if option.pop("right"):
            keyed.append(letter)
    payload["options"] = options
    if question["question_type"] == types.MCQ_SINGLE:
        # Two marked options make an invalid single question, which must fail
        # its checks rather than quietly keep the first.
        payload["correct_option_id"] = keyed[0] if len(keyed) == 1 else ""
    elif question["question_type"] == types.MCQ_MULTI:
        payload.update(correct_option_ids=keyed, scoring="partial")
    return {**question, "payload": payload}


def _coding(slot: bp.Slot, item: dict[str, Any]) -> dict[str, Any]:
    examples = [{"input": _clean(e["input"]), "output": _clean(e["output"])} for e in item["examples"]]
    if not 2 <= len(examples) <= 3:
        raise ValueError("two or three examples")
    points = [_line(point) for point in item["review_points"] if _line(point)]
    if not points:
        raise ValueError("no review points")
    shown = "\n\n".join(f"Example {n}\nInput: {e['input']}\nOutput: {e['output']}" for n, e in enumerate(examples, 1))
    return {
        "skill_key": bp.skill_key(slot.skill.name), "question_type": types.CODING,
        "prompt": f"{_clean(item['statement'])}\n\n{shown}",
        "examples": examples,
        "payload": {
            "language": LANGUAGES[0], "language_options": list(LANGUAGES), "starter_code": "",
            "constraints": _clean(item.get("constraints")),
            "expected_approach": (
                _clean(item["expected_approach"]) + "\n\nReview points:\n" + "\n".join(f"- {p}" for p in points)
            ),
        },
    }


# ── The blind check ──────────────────────────────────────────────────────────


def check_request(units: Sequence[Unit], contents: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Exactly what the checker is sent. Built from named candidate-visible
    fields, so no key, level, explanation or approach can be in it."""

    def shown(slot: bp.Slot, question: Mapping[str, Any]) -> dict[str, Any]:
        payload = question["payload"]
        view: dict[str, Any] = {"question": question["prompt"]}
        if slot.question_type == types.CODING:
            # The statement without its worked examples: the reader works them.
            view["question"] = question["prompt"].split("\n\nExample 1\n")[0]
            view["constraints"] = payload["constraints"]
            view["inputs"] = [example["input"] for example in question["examples"]]
            return view
        if payload.get("code"):
            view["code"] = payload["code"]
        view["options"] = {option["id"]: option["text"] for option in payload["options"]}
        if slot.question_type != types.CASE_SINGLE:
            view["answers"] = "several correct" if slot.question_type == types.MCQ_MULTI else "one correct"
        return view

    if units[0].section == bp.SECTION_CASE:
        return {"situations": [
            {"case": unit.slots[0].case, "situation": contents[unit.key]["situation"],
             "questions": [{"part": slot.part, **shown(slot, question)}
                           for slot, question in zip(unit.slots, contents[unit.key]["questions"])]}
            for unit in units
        ]}
    return {"questions": [
        {"number": unit.slots[0].number, **shown(unit.slots[0], contents[unit.key]["questions"][0])} for unit in units
    ]}


async def check(
    session: Any, units: Sequence[Unit], contents: Mapping[str, Mapping[str, Any]], *, seconds: float
) -> dict[int, dict[str, Any]]:
    """{question number: the independent reading}. A question it skipped is absent."""
    answer = await _call(session, CHECK_TASK, CHECKERS[units[0].section], check_request(units, contents), seconds)
    by_place = {(slot.case, slot.part): slot.number for unit in units for slot in unit.slots if slot.case is not None}
    numbers = {slot.number for unit in units for slot in unit.slots}
    readings: dict[int, dict[str, Any]] = {}
    for item in answer.get("answers") or []:
        try:
            number = by_place.get((int(item["case"]), int(item["part"]))) if by_place else int(item["number"])
        except (KeyError, TypeError, ValueError):
            continue
        if number in numbers:
            readings[number] = item
    return readings
