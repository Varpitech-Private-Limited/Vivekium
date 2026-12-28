"""Every sentence of the Conversation notes (owner, 2026-12-28).

Rewritten on 2026-12-28 with the change it pins: the candidate warnings, the
termination screens, the camera sentences and the fast-typing sentence are
gone, and durations are now seconds in words ("forty-seven seconds"), because
the owner asked for "times and seconds away from the screen".

THE SWEEP IS THE POINT. This file GENERATES every sentence the library can
produce, at every count and every duration, and checks all of them against
`phrasing.FORBIDDEN_WORDS`. The second half asserts the sentences say
something, because a library that returned "" would pass every prohibition.
"""
from __future__ import annotations

import re

import pytest

from app.models.proctoring import (
    OUTCOME_ABANDONED,
    OUTCOME_COMPLETED,
    OUTCOME_TECHNICAL_FAILURE,
    OUTCOME_TERMINATED_INTEGRITY,
    OUTCOME_TERMINATED_WARNINGS,
    SESSION_OUTCOMES,
)
from app.services.proctoring import catalog, phrasing

EM_DASH = chr(8212)

COUNTS = (0, 1, 2, 3, 7, 20, 41, 999, 1234)
DURATIONS = (None, 0, 400, 1_200, 47_000, 60_000, 61_000, 125_000, 7_200_000)

#: Every fact the notes can show: the catalog minus what is never shown and
#: the leaving-full-screen identifier, which folds into leaving the window.
SHOWN = tuple(sorted(
    spec.event_type for spec in catalog.CATALOG.values()
    if spec.group != catalog.GROUP_NOT_SHOWN and spec.event_type != "FULLSCREEN_EXITED"
))


def _every_sentence() -> list[tuple[str, str]]:
    produced: list[tuple[str, str]] = []
    for event_type in SHOWN:
        for times in COUNTS:
            for duration in DURATIONS:
                produced.append((
                    f"finding:{event_type}:{times}:{duration}",
                    phrasing.finding_sentence(event_type, times=times, duration_ms=duration),
                ))
        produced.append((f"activity:{event_type}", phrasing.activity_description(event_type)))
    produced.append(("activity:FULLSCREEN_EXITED", phrasing.activity_description("FULLSCREEN_EXITED")))
    for outcome in SESSION_OUTCOMES:
        produced.append((f"outcome:{outcome}", phrasing.outcome_sentence(outcome)))
    for count in COUNTS:
        produced.append((f"count:{count}", phrasing.count_word(count)))
    for duration in DURATIONS:
        produced.append((f"seconds:{duration}", phrasing.seconds_phrase(duration)))
    for name in ("TITLE", "NO_ISSUES", "NO_EVENTS_AT_ALL", "CLOSING", "NOTED"):
        produced.append((name, getattr(phrasing, name)))
    for state_name, message in sorted(phrasing.REPORT_STATE_MESSAGES.items()):
        produced.append((f"report_state:{state_name}", message))
    for index, rule in enumerate(phrasing.candidate_rules()):
        produced.append((f"rule:{index}", rule))
    return produced


ALL_SENTENCES = _every_sentence()


def test_the_sweep_actually_generated_the_library() -> None:
    """A sweep over an empty list passes forever."""
    assert len(ALL_SENTENCES) > 600, len(ALL_SENTENCES)
    assert len({s for _, s in ALL_SENTENCES}) > 60


@pytest.mark.parametrize("word", phrasing.FORBIDDEN_WORDS)
def test_no_forbidden_word_appears_in_any_sentence(word: str) -> None:
    offenders = [
        f"{where}: {sentence!r}"
        for where, sentence in ALL_SENTENCES
        if re.search(rf"(?<![a-z]){re.escape(word)}", sentence, re.IGNORECASE)
    ]
    assert not offenders, f"{word!r} reached a client sentence:\n  " + "\n  ".join(offenders[:8])


def test_no_sentence_contains_a_digit() -> None:
    offenders = [w for w, s in ALL_SENTENCES if any(c.isdigit() for c in s)]
    assert not offenders, offenders[:8]


def test_no_sentence_contains_an_em_dash() -> None:
    assert not [w for w, s in ALL_SENTENCES if EM_DASH in s]


def test_no_internal_identifier_reaches_a_sentence() -> None:
    offenders = [
        f"{where}: {sentence!r}"
        for where, sentence in ALL_SENTENCES
        for identifier in catalog.CATALOG
        if identifier in sentence
    ]
    assert not offenders, offenders[:8]


def test_every_sentence_is_a_real_sentence() -> None:
    for where, sentence in ALL_SENTENCES:
        assert sentence.strip(), where
        assert "{" not in sentence and "}" not in sentence, f"{where}: unfilled slot"


# ── The sentences say the facts ──────────────────────────────────────────────


def test_away_from_the_screen_says_how_many_times_and_how_many_seconds() -> None:
    assert phrasing.finding_sentence("WINDOW_FOCUS_LOST", times=3, duration_ms=47_000) == (
        "Left the conversation screen three times, for forty-seven seconds in total."
    )
    assert phrasing.finding_sentence("WINDOW_FOCUS_LOST", times=1, duration_ms=5_000) == (
        "Left the conversation screen once, for five seconds."
    )


def test_paste_attempts_are_counted() -> None:
    assert phrasing.finding_sentence("BLOCKED_ACTION_ATTEMPTED", times=2, duration_ms=None) == (
        "Tried to paste text into an answer twice."
    )


def test_another_voice_is_counted() -> None:
    assert phrasing.finding_sentence("SECOND_VOICE_HEARD", times=3, duration_ms=None) == (
        "Another voice was heard three times."
    )


def test_a_whole_answer_appearing_at_once_is_said_plainly() -> None:
    assert phrasing.finding_sentence("WHOLE_ANSWER_AT_ONCE", times=1, duration_ms=None) == (
        "A whole answer appeared at once."
    )
    assert phrasing.finding_sentence("WHOLE_ANSWER_AT_ONCE", times=2, duration_ms=None) == (
        "A whole answer appeared at once, twice."
    )


def test_a_second_device_is_named() -> None:
    assert "second device" in phrasing.finding_sentence(
        "SECOND_DEVICE_DETECTED", times=1, duration_ms=None
    )
    assert "second screen" in phrasing.finding_sentence(
        "MULTIPLE_DISPLAYS_DETECTED", times=1, duration_ms=None
    )


def test_an_unknown_or_unshown_identifier_raises_rather_than_printing_its_key() -> None:
    for identifier in ("NOT_AN_EVENT", "ABUSIVE_INPUT", "FAST_TEXT_ENTRY", "FACE_ABSENT_BRIEF"):
        with pytest.raises(KeyError):
            phrasing.finding_sentence(identifier, times=1, duration_ms=None)
        with pytest.raises(KeyError):
            phrasing.activity_description(identifier)


@pytest.mark.parametrize(
    "count,expected",
    [(0, "never"), (1, "once"), (2, "twice"), (3, "three times"), (47, "forty-seven times"),
     (105, "one hundred and five times"), (2003, "two thousand and three times")],
)
def test_counts_are_spelled_the_way_english_spells_them(count: int, expected: str) -> None:
    assert phrasing.count_word(count) == expected


@pytest.mark.parametrize(
    "ms,expected",
    [(None, "less than a second"), (1_000, "one second"), (47_000, "forty-seven seconds"),
     (60_000, "one minute"), (125_000, "two minutes and five seconds")],
)
def test_seconds_are_said_in_words(ms: int | None, expected: str) -> None:
    assert phrasing.seconds_phrase(ms) == expected


def test_a_paste_attempt_is_a_paste_or_a_drop() -> None:
    assert phrasing.is_paste({"action": "paste"}) and phrasing.is_paste({"action": " Drop "})
    assert not phrasing.is_paste({"action": "copy"}) and not phrasing.is_paste(None)


@pytest.mark.parametrize(
    "outcome,expected",
    [
        (OUTCOME_COMPLETED, "Conversation completed."),
        (OUTCOME_TERMINATED_INTEGRITY, "The conversation ended early."),
        (OUTCOME_TERMINATED_WARNINGS, "The conversation ended early."),
    ],
)
def test_an_outcome_is_never_a_verdict(outcome: str, expected: str) -> None:
    assert phrasing.outcome_sentence(outcome) == expected


def test_a_technical_failure_and_an_abandonment_say_what_happened() -> None:
    assert "technical problem" in phrasing.outcome_sentence(OUTCOME_TECHNICAL_FAILURE)
    assert "did not return" in phrasing.outcome_sentence(OUTCOME_ABANDONED)


def test_the_closing_line_states_identity_and_no_effect_on_a_grade() -> None:
    assert phrasing.CLOSING.startswith(
        "Identity: to be checked by the employer at the first meeting."
    )
    assert "never change a grade" in phrasing.CLOSING


def test_the_candidate_is_told_only_what_is_noted() -> None:
    """Owner, 2026-12-28: we note if you leave the screen, paste text, or if
    another voice is heard; answer on one device. Nothing about warnings, a
    camera or the interview ending."""
    assert phrasing.candidate_rules() == [
        "We note if you leave the screen, paste text, or if another voice is heard.",
        "Please answer on one device.",
    ]


def test_the_heading_is_conversation_notes() -> None:
    assert phrasing.TITLE == "Conversation notes"
