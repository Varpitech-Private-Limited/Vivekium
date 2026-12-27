"""The Conversation notes sentence library (build document section 5, owner
2026-12-28; docs/spec/conversation-notes.md).

FACTS, IN PLAIN WORDS
---------------------
The notes say what happened and nothing about what it means: how many times
the candidate left the screen and for how many seconds, how many times they
tried to paste, whether a second device or a second voice was noticed,
whether a whole answer appeared at once. No sentence judges the candidate,
none says a rule was broken, none was a warning to them, and none changes a
grade. `FORBIDDEN_WORDS` lists the words no sentence here may carry, and
`tests/test_proctoring_phrasing.py` and `tests/test_conversation_notes_sweep.py`
read every sentence this module can produce against it.

COUNTS AND SECONDS ARE WORDS. "three times", "forty-seven seconds". The owner
asked for the times and the seconds; they are spelled out so the notes stay
inside the V-HINT payload's no-number rule. The only digits in the notes are
the clock times in the date line and the activity log, which `report.py`
renders itself.

"Implement as a lookup, not string concatenation scattered through code."
Every template lives in a table keyed by catalog event type.
"""
from __future__ import annotations

from typing import Any

from app.models.proctoring import (
    OUTCOME_ABANDONED,
    OUTCOME_COMPLETED,
    OUTCOME_TECHNICAL_FAILURE,
    OUTCOME_TERMINATED_INTEGRITY,
    OUTCOME_TERMINATED_WARNINGS,
)
from app.services.proctoring import catalog

__all__ = [
    "number_word",
    "count_word",
    "seconds_phrase",
    "finding_sentence",
    "activity_description",
    "outcome_sentence",
    "candidate_rules",
    "is_paste",
    "NOTED",
    "TITLE",
    "NO_ISSUES",
    "CLEAR_LINES",
    "NO_EVENTS_AT_ALL",
    "CLOSING",
    "REPORT_STATE_MESSAGES",
    "FORBIDDEN_WORDS",
]

#: The heading every client shows for these notes.
TITLE = "Conversation notes"

#: Words no sentence here may carry: the build document's section 8 list, the
#: owner's 2026-12-28 words, verdict words, and the removed camera. Read by the
#: tests, never by the code.
FORBIDDEN_WORDS: tuple[str, ...] = (
    "score",
    "index",
    "prediction",
    "percentage match",
    "proctoring",
    "integrity",
    "select",
    "reject",
    "hire",
    "proceed",
    "cheat",
    "cheated",
    "cheating",
    "suspicious",
    "failed",
    "violation",
    "warning",
    "warned",
    "strike",
    "flag",
    "fraud",
    "dishonest",
    "misconduct",
    "camera",
    "face",
    "fast typing",
    "%",
    "percent",
    "millisecond",
)

NO_ISSUES = "Nothing was noted."
#: What a group without a note holds; the others are in reports stored before.
CLEAR_LINES = frozenset({NO_ISSUES, "Nothing was recorded.", "No issues detected."})
NO_EVENTS_AT_ALL = "Nothing was noted during this conversation."
#: The activity log's "what was done" cell: a note is only ever noted.
NOTED = "Noted"
CLOSING = (
    "Identity: to be checked by the employer at the first meeting. These notes "
    "are facts only. They never change a grade and never end the conversation."
)

_ONES = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_MS_PER_SECOND = 1000
_SECONDS_PER_MINUTE = 60
_HUNDRED = 100
_THOUSAND = 1000


def number_word(n: int) -> str:
    """A whole number in words, up to the thousands: "forty-seven"."""
    n = max(0, int(n))
    if n < len(_ONES):
        return _ONES[n]
    if n < _HUNDRED:
        tens, ones = divmod(n, 10)
        return _TENS[tens] + (f"-{_ONES[ones]}" if ones else "")
    if n < _THOUSAND:
        hundreds, rest = divmod(n, _HUNDRED)
        return f"{_ONES[hundreds]} hundred" + (f" and {number_word(rest)}" if rest else "")
    thousands, rest = divmod(n, _THOUSAND)
    joiner = " and " if 0 < rest < _HUNDRED else " "
    return f"{number_word(thousands)} thousand" + (f"{joiner}{number_word(rest)}" if rest else "")


def count_word(n: int) -> str:
    """'once', 'twice', 'three times'."""
    n = max(0, int(n))
    if n == 0:
        return "never"
    if n == 1:
        return "once"
    if n == 2:
        return "twice"
    return f"{number_word(n)} times"


def _unit(n: int, singular: str) -> str:
    return f"{number_word(n)} {singular}" + ("" if n == 1 else "s")


def seconds_phrase(total_ms: int | None) -> str:
    """A duration as the owner asked for it, in seconds: "forty-seven
    seconds", "two minutes and five seconds"."""
    seconds = round((total_ms or 0) / _MS_PER_SECOND)
    if seconds < 1:
        return "less than a second"
    minutes, rest = divmod(seconds, _SECONDS_PER_MINUTE)
    if not minutes:
        return _unit(rest, "second")
    if not rest:
        return _unit(minutes, "minute")
    return f"{_unit(minutes, 'minute')} and {_unit(rest, 'second')}"


def is_paste(metadata: dict[str, Any] | None) -> bool:
    """True when a refused action was a paste attempt (paste or drop)."""
    action = (metadata or {}).get("action")
    return isinstance(action, str) and action.strip().lower() in catalog.PASTE_ACTIONS


# ── The notes (`{times}` is the count, `{seconds}` the total time) ───────────

_FINDINGS: dict[str, str] = {
    "WINDOW_FOCUS_LOST": "Left the conversation screen {times}, for {seconds}{in_total}.",
    "BLOCKED_ACTION_ATTEMPTED": "Tried to paste text into an answer {times}.",
    "MULTIPLE_DISPLAYS_DETECTED": "A second screen was connected to the computer.",
    "SECOND_DEVICE_DETECTED": (
        "The conversation was open on a second device or in a second browser "
        "window at the same time."
    ),
    "SECOND_VOICE_HEARD": "Another voice was heard {times}.",
    "WHOLE_ANSWER_AT_ONCE": "A whole answer appeared at once{repeated}.",
    "MONITORING_INTERRUPTED": (
        "The page stopped reporting for {seconds}, so that stretch was not checked."
    ),
    "INTEGRITY_CHECK_WARNING": (
        "Part of the page's checks stopped responding for a while and "
        "recovered, so some of the conversation was not checked."
    ),
}


def finding_sentence(event_type: str, *, times: int, duration_ms: int | None) -> str:
    """The sentence for `times` occurrences of one noted fact totalling
    `duration_ms`. Raises on an identifier with no sentence rather than
    printing the identifier, which must never reach a client."""
    if event_type not in _FINDINGS:
        raise KeyError(f"{event_type!r} is not a noted fact")
    return _FINDINGS[event_type].format(
        times=count_word(times),
        seconds=seconds_phrase(duration_ms),
        in_total=" in total" if times > 1 else "",
        repeated=f", {count_word(times)}" if times > 1 else "",
    )


_ACTIVITY: dict[str, str] = {
    "WINDOW_FOCUS_LOST": "Left the conversation window",
    "FULLSCREEN_EXITED": "Left full screen",
    "BLOCKED_ACTION_ATTEMPTED": "Tried to paste text",
    "MULTIPLE_DISPLAYS_DETECTED": "A second screen was connected",
    "SECOND_DEVICE_DETECTED": "Open on a second device or window",
    "SECOND_VOICE_HEARD": "Another voice was heard",
    "WHOLE_ANSWER_AT_ONCE": "A whole answer appeared at once",
    "MONITORING_INTERRUPTED": "The page stopped reporting",
    "INTEGRITY_CHECK_WARNING": "The page's checks stopped and recovered",
}


def activity_description(event_type: str) -> str:
    if event_type not in _ACTIVITY:
        raise KeyError(f"{event_type!r} is not a noted fact")
    return _ACTIVITY[event_type]


# ── How the conversation ended ───────────────────────────────────────────────


def outcome_sentence(outcome: str) -> str:
    """Never a verdict. The two outcomes a note once produced
    (`terminated_integrity`, `terminated_warnings`) are no longer written; a
    session that ended that way before reads as having ended early."""
    if outcome == OUTCOME_COMPLETED:
        return "Conversation completed."
    if outcome == OUTCOME_ABANDONED:
        return (
            "The conversation was not completed. The candidate stopped "
            "answering and did not return."
        )
    if outcome == OUTCOME_TECHNICAL_FAILURE:
        return "The conversation could not be completed because of a technical problem."
    if outcome in (OUTCOME_TERMINATED_INTEGRITY, OUTCOME_TERMINATED_WARNINGS):
        return "The conversation ended early."
    return "The conversation is still in progress."


# ── For the candidate, before the conversation ───────────────────────────────


def candidate_rules() -> list[str]:
    """What the candidate is told is noted, and nothing more (owner,
    2026-12-28). Served by `GET /proctoring/config`; the consent screen
    renders it and words nothing itself."""
    return [
        "We note if you leave the screen, paste text, or if another voice is heard.",
        "Please answer on one device.",
    ]


# ── The state of the notes in the V-HINT Analysis ────────────────────────────

#: Keyed by `report.STATE_*`. Finished notes have no entry: they speak for
#: themselves. Every other state says what is true, and none says "nothing
#: happened", because absent notes are not an absence of facts.
REPORT_STATE_MESSAGES: dict[str, str] = {
    "no_session": (
        "No notes were recorded for this conversation, so nothing can be said "
        "either way about how it was taken."
    ),
    "in_progress": (
        "The conversation has not ended yet. The notes are written once it does."
    ),
    "generating": "The conversation notes are being prepared and will appear here shortly.",
    "failed": (
        "The conversation notes could not be produced yet. They are retried "
        "automatically, and nothing should be read into their absence."
    ),
    "partially_unavailable": (
        "Part of this conversation could not be checked, so the notes below "
        "describe less than the whole of it."
    ),
    "no_events": "The whole conversation was checked and nothing was noted.",
}
