"""Correctness as a word, and the transcript line.

The objective scorer, its multiple-choice partial credit and its fill-in-the-
blank equivalence model call were removed with AI-08 (no caller;
`tests/test_objective_scoring_removed.py`), and their tests with them. What is
pinned here is what stays: NO NUMBER CROSSES THE BOUNDARY. Correctness is a
word, time spent is a phrase, and the phrase is asserted to carry no digit at
all; and a stored answer renders as text a person can read.
"""
from __future__ import annotations

import pytest

from app.services.assessment_formats import rendering, scoring, types


def _single_payload() -> dict:
    return {
        "options": [
            {"id": "a", "text": "A write-ahead log"},
            {"id": "b", "text": "A read replica"},
            {"id": "c", "text": "A connection pool"},
            {"id": "d", "text": "A materialised view"},
        ],
        "correct_option_id": "a",
    }


def _multi_payload(correct: list[str] | None = None) -> dict:
    return {
        "options": [
            {"id": "a", "text": "Partition the topic"},
            {"id": "b", "text": "Increase the consumer count"},
            {"id": "c", "text": "Raise the batch size"},
            {"id": "d", "text": "Disable acknowledgements"},
        ],
        "correct_option_ids": correct or ["a", "b"],
        "scoring": "partial",
    }


def _blank_payload(case_sensitive: bool = False) -> dict:
    return {
        "template": "The ___ pattern decouples publishers from ___.",
        "blanks": [
            {"index": 0, "accepted": ["observer"], "case_sensitive": case_sensitive},
            {"index": 1, "accepted": ["subscribers", "consumers"], "case_sensitive": False},
        ],
    }


# ── Correctness, as a word ───────────────────────────────────────────────────


def test_correctness_is_a_word_and_never_a_score() -> None:
    assert scoring.correctness_word(1.0) == scoring.CORRECT
    assert scoring.correctness_word(0.5) == scoring.PARTIALLY_CORRECT
    assert scoring.correctness_word(0.0) == scoring.INCORRECT
    assert scoring.correctness_word(None) == scoring.NOT_ANSWERED
    for value in (None, 0.0, 0.25, 0.5, 0.75, 1.0):
        word = scoring.correctness_word(value)
        assert word in scoring.CORRECTNESS_WORDS
        assert not any(character.isdigit() for character in word)


# ── The transcript line ──────────────────────────────────────────────────────


def test_an_mcq_answer_renders_as_the_option_text_the_candidate_chose() -> None:
    """The scorers and the recruiter read the transcript, and an option id is
    not something a person can read."""
    line = rendering.transcript_line(types.MCQ_SINGLE, _single_payload(), {"selected_option_id": "a"})
    assert "A write-ahead log" in line
    assert "correct" not in line.casefold()


def test_a_multi_answer_renders_every_choice_and_an_empty_one_says_so() -> None:
    line = rendering.transcript_line(
        types.MCQ_MULTI, _multi_payload(), {"selected_option_ids": ["a", "b"]}
    )
    assert "Partition the topic" in line and "Increase the consumer count" in line
    assert rendering.transcript_line(types.MCQ_MULTI, _multi_payload(), {"selected_option_ids": []}) == (
        "Selected nothing."
    )


def test_a_fill_blank_answer_renders_the_sentence_with_the_entries_in_it() -> None:
    line = rendering.transcript_line(
        types.FILL_BLANK, _blank_payload(), {"values": ["observer", ""]}
    )
    assert line == "The [observer] pattern decouples publishers from [blank]."


def test_a_coding_answer_renders_its_language_and_its_code() -> None:
    line = rendering.transcript_line(
        types.CODING, {"language": "python"}, {"language": "python", "code": "def solve(): pass"}
    )
    assert "python" in line and "def solve(): pass" in line


def test_a_text_answer_renders_as_itself() -> None:
    assert rendering.transcript_line(types.SHORT_ANSWER, {}, {"text": "I owned it."}) == "I owned it."


# ── Time spent, as a phrase ──────────────────────────────────────────────────


def test_time_spent_is_a_phrase_and_carries_no_digit() -> None:
    assert rendering.time_spent_phrase(None) is None
    assert rendering.time_spent_phrase(0) == "under a minute"
    assert rendering.time_spent_phrase(20) == "under a minute"
    assert rendering.time_spent_phrase(60) == "about a minute"
    assert rendering.time_spent_phrase(125) == "about two minutes"
    assert rendering.time_spent_phrase(7 * 60) == "about seven minutes"
    assert rendering.time_spent_phrase(60 * 60) == "about an hour"
    assert rendering.time_spent_phrase(3 * 60 * 60) == "over an hour"
    for seconds in range(0, 4000, 7):
        phrase = rendering.time_spent_phrase(seconds)
        assert not any(character.isdigit() for character in phrase), (seconds, phrase)
