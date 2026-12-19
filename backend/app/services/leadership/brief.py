"""What the leaders said about one job, put side by side. Pure, and model-free.

THE SAME ANSWERS ALWAYS GIVE THE SAME BRIEF. Each topic keeps every leader's own
words with who said them (`said`), and a `text` the company may edit. Where the
leaders add to each other, `text` carries every distinct line. Where they
DISAGREE, `text` is left EMPTY and the disagreement is listed: nobody's words
are chosen for them, and the role cannot be confirmed until a person writes
what the role will really be judged on.

WHAT COUNTS AS A DISAGREEMENT, per pair of leaders on one topic:

* two lines about the same thing that differ in a number, or where one says no
  ("cut hiring time to 30 days" against "cut hiring time to 45 days");
* on leadership expectations, judged-on results and expected results, two
  answers that share nothing at all, because then the leaders are describing
  two different jobs.

shortcut: "the same thing" is word overlap, so two leaders who say one thing in
entirely different words are shown as disagreeing; a person settles it in one
edit. Replace it with a model comparison if that proves noisy.
"""
from __future__ import annotations

import re
from itertools import combinations
from typing import Any, Mapping, Sequence

from app.services import ppi
from app.services.hiring import observable

BUSINESS_DIRECTION = "business_direction"
FUNCTION_MANDATE = "function_mandate"
LEADERSHIP_EXPECTATIONS = "leadership_expectations"
JUDGED_ON = "judged_on"
EXPECTED_RESULTS = "expected_results"
TOPICS: tuple[str, ...] = (
    BUSINESS_DIRECTION,
    FUNCTION_MANDATE,
    LEADERSHIP_EXPECTATIONS,
    JUDGED_ON,
    EXPECTED_RESULTS,
)
TOPIC_LABELS: dict[str, str] = {
    BUSINESS_DIRECTION: "Business direction",
    FUNCTION_MANDATE: "The function's mandate",
    LEADERSHIP_EXPECTATIONS: "Leadership expectations",
    JUDGED_ON: "What the role will be judged on",
    EXPECTED_RESULTS: "Expected results",
}
#: Which of the four parameters of the V-HINT Analysis a topic informs.
TOPIC_PARAMETERS: dict[str, str] = {
    BUSINESS_DIRECTION: "Business match",
    FUNCTION_MANDATE: "Functional alignment",
    LEADERSHIP_EXPECTATIONS: "Job-based requirements",
    JUDGED_ON: "Performance outcomes",
    EXPECTED_RESULTS: "Performance outcomes",
}
#: Topics a role cannot be confirmed without.
REQUIRED_TOPICS: tuple[str, ...] = (FUNCTION_MANDATE, JUDGED_ON, EXPECTED_RESULTS)
#: Topics where two answers with nothing in common are themselves a disagreement.
_MUST_OVERLAP = frozenset({LEADERSHIP_EXPECTATIONS, JUDGED_ON, EXPECTED_RESULTS})

KIND_DIFFERENT_TARGET = "different_target"
KIND_DIFFERENT_ANSWER = "different_answer"

MAX_TOPIC_CHARS = 4000
#: Bounds on what the brief may add to a model request (`context_lines`).
MAX_LINES_PER_TOPIC = 5
MAX_LINE_CHARS = 300

_STOP = frozenset(
    "the and for with that this from into our their your will have has are was were who what "
    "when which than then they them its his her all any each per can must should not never "
    "role person every team company business work".split()
)
_WORD = re.compile(r"[a-z]{3,}")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_NEGATIVE = re.compile(r"\b(?:not|never|no|without|avoid|stop)\b")


def topic_lines(text: str) -> list[str]:
    return [line for line in (" ".join(raw.split()) for raw in (text or "").splitlines()) if line]


def answer_text(answers: Mapping[str, Any], topic: str) -> str:
    """One leader's answer to one topic as lines of text."""
    value = answers.get(topic)
    if topic == EXPECTED_RESULTS:
        return "\n".join(
            f"{str(row['outcome']).strip()}: {str(row['measure']).strip()}" for row in value or []
        )
    return "\n".join(topic_lines(str(value or "")))


def _words(line: str) -> frozenset[str]:
    # The first five letters, so "reduce" and "reducing" are one word.
    return frozenset(w[:5] for w in _WORD.findall(line.casefold()) if w not in _STOP)


def _same_subject(a: str, b: str) -> bool:
    left, right = _words(a), _words(b)
    smaller = min(len(left), len(right))
    if smaller == 0:
        return a.casefold() == b.casefold()
    return len(left & right) / smaller >= 0.5


def _different_measure(a: str, b: str) -> bool:
    """Two expected results, "outcome: measure", that promise one outcome and
    measure it differently in words ("every week", "every month")."""
    (outcome_a, _, measure_a), (outcome_b, _, measure_b) = a.partition(": "), b.partition(": ")
    return _same_subject(outcome_a, outcome_b) and not _same_subject(measure_a, measure_b)


def _contradicts(a: str, b: str) -> bool:
    lowered = a.casefold(), b.casefold()
    return set(_NUMBER.findall(a)) != set(_NUMBER.findall(b)) or (
        bool(_NEGATIVE.search(lowered[0])) != bool(_NEGATIVE.search(lowered[1]))
    )


def _pair_conflict(topic: str, a: Mapping[str, Any], b: Mapping[str, Any]) -> dict | None:
    lines_a, lines_b = topic_lines(a["text"]), topic_lines(b["text"])
    related = [(x, y) for x in lines_a for y in lines_b if _same_subject(x, y)]
    # A line both leaders wrote is agreed, whatever else resembles it.
    agreed = {x.casefold() for x in lines_a} & {y.casefold() for y in lines_b}
    for x, y in related:
        if x.casefold() in agreed or y.casefold() in agreed:
            continue
        if _contradicts(x, y) or (topic == EXPECTED_RESULTS and _different_measure(x, y)):
            return _conflict(topic, KIND_DIFFERENT_TARGET, a, x, b, y)
    if not related and topic in _MUST_OVERLAP:
        return _conflict(topic, KIND_DIFFERENT_ANSWER, a, a["text"], b, b["text"])
    return None


def _conflict(topic: str, kind: str, a: Mapping, text_a: str, b: Mapping, text_b: str) -> dict:
    return {
        "topic": topic,
        "kind": kind,
        "statements": [
            {"name": who["name"], "leader_type": who["leader_type"], "text": text}
            for who, text in ((a, text_a), (b, text_b))
        ],
    }


def consolidate(
    inputs: Sequence[Mapping[str, Any]], previous: Mapping[str, Any] | None = None
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(brief, conflicts) from each leader's latest answers.

    `inputs`: {invite_id, name, leader_type, answers}, in a stable order.
    `previous` is the brief in force: a topic the company edited keeps its text
    while the leaders' words on it are unchanged. When a leader changes their
    answer, the edit is kept beside the new words only if they do not disagree;
    otherwise the topic is open again.
    """
    brief: dict[str, Any] = {}
    conflicts: list[dict[str, Any]] = []
    for topic in TOPICS:
        said = [
            {
                "invite_id": str(entry["invite_id"]),
                "name": entry["name"],
                "leader_type": entry["leader_type"],
                "text": text,
            }
            for entry in inputs
            if (text := answer_text(entry["answers"], topic))
        ]
        before = (previous or {}).get(topic) or {}
        if before.get("edited") and before.get("said") == said:
            brief[topic] = dict(before)
            continue
        found = [c for a, b in combinations(said, 2) if (c := _pair_conflict(topic, a, b))]
        conflicts.extend(found)
        if found:
            text, edited = "", False
        elif before.get("edited"):
            text, edited = str(before.get("text") or ""), True
        else:
            lines = {line.casefold(): line for s in reversed(said) for line in topic_lines(s["text"])}
            ordered = dict.fromkeys(
                lines[line.casefold()] for s in said for line in topic_lines(s["text"])
            )
            text, edited = "\n".join(ordered), False
        brief[topic] = {"text": text, "edited": edited, "said": said}
    return brief, conflicts


def apply_edits(
    brief: Mapping[str, Any], conflicts: Sequence[Mapping[str, Any]], edits: Mapping[str, str]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The company's own words on one or more topics. Writing a topic settles
    its disagreement; emptying it does not."""
    out = {t: dict(brief.get(t) or {"text": "", "edited": False, "said": []}) for t in TOPICS}
    settled = set()
    for topic, text in edits.items():
        clean = "\n".join(topic_lines(text))
        if clean:
            settled.add(topic)
        if clean != out[topic]["text"]:
            out[topic].update(text=clean, edited=True)
    return out, [dict(c) for c in conflicts if c["topic"] not in settled]


def missing_for_confirm(
    brief: Mapping[str, Any], conflicts: Sequence[Mapping[str, Any]]
) -> list[str]:
    """What still stands between the company and Confirm the role, in words."""
    disputed = list(dict.fromkeys(str(c["topic"]) for c in conflicts))
    out = [f"settle the disagreement on: {TOPIC_LABELS[topic]}" for topic in disputed]
    out += [
        f"write: {TOPIC_LABELS[topic]}"
        for topic in REQUIRED_TOPICS
        if topic not in disputed and not ((brief.get(topic) or {}).get("text") or "").strip()
    ]
    return out


# ── What the assessment may read ─────────────────────────────────────────────

REASON_PROTECTED = "protected_attribute"
REASON_CULTURE_FIT = "culture_fit"
REASON_TOO_LONG = "too_long"
REASON_OVER_LIMIT = "over_limit"


def _claims(text: str) -> list[str]:
    out: list[str] = []
    for line in topic_lines(text):
        # A long paragraph is read sentence by sentence; "2.5" is not a stop.
        out.extend([line] if len(line) <= MAX_LINE_CHARS else re.split(r"(?<=[.!?])\s+", line))
    return out


def context_lines(
    brief: Mapping[str, Any],
) -> tuple[list[tuple[str, str]], list[dict[str, str]]]:
    """((topic, line) kept, lines left out with the reason WORD).

    The same refusals the leaders' standing input meets
    (`leadership/compiler`): a protected attribute or culture fit never reaches
    an assessment. The results come first, so a bound cuts background before it
    cuts what the role is judged on.
    """
    kept: list[tuple[str, str]] = []
    left_out: list[dict[str, str]] = []
    for topic in reversed(TOPICS):
        count = 0
        for claim in _claims((brief.get(topic) or {}).get("text") or ""):
            if observable.prohibited_in(claim):
                reason = REASON_PROTECTED
            elif ppi.is_forbidden_competency(claim):
                reason = REASON_CULTURE_FIT
            elif len(claim) > MAX_LINE_CHARS:
                reason = REASON_TOO_LONG
            elif count >= MAX_LINES_PER_TOPIC:
                reason = REASON_OVER_LIMIT
            else:
                count += 1
                kept.append((topic, claim))
                continue
            left_out.append({"topic": topic, "text": claim[:MAX_LINE_CHARS], "reason": reason})
    return kept, left_out
