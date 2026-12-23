"""The model that writes and checks an assessment paper, scripted.

Every answer is built from the request, never from the world. The checker is
sent no key, so it reads the options the way a real one does: here each option
opens with a verb that says how good it is, and `VERBS` is the only thing the
two halves share. Questions differ by the marker words in them, so no two are
the same question to the product's own duplicate check.
"""
from __future__ import annotations

import itertools
import random
from typing import Any, Mapping

WRITE_TASK = "assessment_paper_writing"
CHECK_TASK = "assessment_paper_check"

#: Best to worst for a situation. The first is right in a conceptual question,
#: the last three are wrong. The same length, but for the longest one asked for.
VERBS = {"strongest": "Confirm", "acceptable": "Discuss", "weak": "Forward", "harmful": "Dismiss"}
RIGHT, WRONG = VERBS["strongest"], tuple(VERBS.values())[1:]

_serial = itertools.count(1)


def _marks(count: int = 24) -> str:
    n = next(_serial)
    return " ".join(f"topic{n}x{i}" for i in range(count))


def _option(verb: str, n: int) -> str:
    return f"{verb} the ledger entry number{n} with the owner first"


def _lengthen(asked: Mapping[str, Any], options: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Make the option the request names the longest. The right one is first."""
    if "longest_option" in asked:
        chosen = options[0] if asked["longest_option"] == "the right one" else random.choice(options[1:])
        chosen["text"] += " and then note it"
    return options


def _choice(asked: Mapping[str, Any]) -> dict[str, Any]:
    rights = 2 if asked.get("answers") == "several correct" else 1
    verbs = [RIGHT] * rights + list(WRONG[: 4 - rights])
    question: dict[str, Any] = {
        "prompt": f"Which step fits {_marks()} in this work?",
        "options": _lengthen(asked, [
            {"text": _option(verb, n), "correct": verb == RIGHT} for n, verb in enumerate(verbs, start=1)
        ]),
        "explanation": "Confirming with the owner removes the doubt before anything moves.",
    }
    if asked.get("show_code"):
        question["code"] = {"language": "python", "text": f"total = {next(_serial)}\nprint(total + 1)"}
    return question


def _situation(asked: Mapping[str, Any], level: str) -> dict[str, Any]:
    return {
        "case": asked["case"],
        "title": f"A break before the close {next(_serial)}",
        "situation": f"The team finds a difference before the monthly close. The facts are {_marks(50)}. It is {level} work.",
        "questions": [
            {
                "part": part["part"],
                "prompt": f"What do you do first about {_marks()} here?",
                "options": _lengthen(part, [
                    {"text": _option(verb, n), "level": level, "shows": f"Whether the owner is asked, {level}."}
                    for n, (level, verb) in enumerate(VERBS.items(), start=1)
                ]),
                "explanation": "Asking the owner settles the difference before the close.",
            }
            for part in asked["questions"]
        ],
    }


def _coding(asked: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "number": asked["number"],
        "statement": f"Read a line of words and print how many there are. Context: {_marks()}.",
        "constraints": "At most one thousand words.",
        "examples": [{"input": "a b c", "output": "3"}, {"input": "one", "output": "1"}],
        "expected_approach": "Split the line and count the parts.",
        "review_points": ["Handles repeated spaces", "Reads clearly"],
    }


def write(request: Mapping[str, Any]) -> dict[str, Any]:
    """What a well-behaved writer returns for `writing.write_request`."""
    if "situations" in request:
        return {"situations": [_situation(asked, request["job"]["level"]) for asked in request["situations"]]}
    return {
        "questions": [
            {"number": asked["number"], **(_choice(asked) if "answers" in asked else _coding(asked))}
            for asked in request["questions"]
        ]
    }


def check(request: Mapping[str, Any]) -> dict[str, Any]:
    """What a careful reader answers to `writing.check_request`."""
    clear = {"ambiguous": False, "giveaway": False, "problem": ""}
    if "situations" in request:
        order = list(VERBS.values())
        return {"answers": [
            {"case": case["case"], "part": question["part"], **clear,
             "level": case["situation"].rsplit(" It is ", 1)[1].split(" work.")[0],
             "ranking": sorted(question["options"], key=lambda o: order.index(question["options"][o].split()[0]))}
            for case in request["situations"] for question in case["questions"]
        ]}
    return {"answers": [
        {"number": q["number"], **clear,
         **({"outputs": [str(len(given.split())) for given in q["inputs"]], "too_hard": False} if "inputs" in q
            else {"correct": [o for o, text in q["options"].items() if text.startswith(RIGHT)]})}
        for q in request["questions"]
    ]}


ANSWERS = {WRITE_TASK: write, CHECK_TASK: check}
