"""The overflow retry: nothing is ever cut mid sentence (RPN-AI-UP-001 W4.4).

Cutting the assembled string hands a model half a sentence, and a model handed
half a sentence completes it from its own priors, into text a grade is written
from. Both halves are asserted: whole units go, or nothing does.
"""
from __future__ import annotations

from app.services import context_budget as cb


def _sentence(index: int, *, words: int) -> str:
    return " ".join([f"w{index}"] * words) + "."


def test_a_multi_turn_request_loses_whole_turns_and_keeps_every_system_message() -> None:
    messages = [{"role": "system", "content": "policy"}] + [
        {"role": "user", "content": _sentence(index, words=50)} for index in range(8)
    ]
    result = cb.compress_messages(messages)

    assert result.compressed
    assert result.messages[0] == {"role": "system", "content": "policy"}
    kept = [m["content"] for m in result.messages if m["role"] != "system"]
    assert cb.OMISSION_MARKER in kept
    for content in kept:
        assert content == cb.OMISSION_MARKER or content in {
            m["content"] for m in messages
        }
    assert len(kept) < len(messages)


def test_a_single_turn_keeps_its_head_and_its_tail() -> None:
    """The instruction is at the head and the question is at the tail of every
    single-turn prompt this codebase builds, so trimming from either end would
    remove the part that says what to do."""
    units = [_sentence(index, words=30) for index in range(10)]
    messages = [{"role": "user", "content": " ".join(units)}]
    result = cb.compress_messages(messages)

    assert result.compressed
    body = result.messages[-1]["content"]
    assert body.startswith(units[0])
    assert body.rstrip().endswith(units[-1])
    assert cb.OMISSION_MARKER in body
    for piece in cb.sentences(body):
        assert piece == cb.OMISSION_MARKER or piece in units


def test_nothing_removable_reports_that_rather_than_cutting() -> None:
    """The honest answer when no whole unit can go. The router reads
    `compressed` and stops, because an identical retry reproduces the same 400
    and a shortened one would be a fabrication."""
    result = cb.compress_messages([{"role": "user", "content": "One indivisible ask."}])
    assert not result.compressed
    assert result.messages == [{"role": "user", "content": "One indivisible ask."}]
    assert "sentence" in result.note


def test_compression_never_produces_a_fragment_of_a_sentence() -> None:
    """The rule stated as a sweep rather than as three separate assertions.

    Whatever survives a compression is a whole unit of what went in. Anything
    else is a slice, and a slice is what hands a model half a sentence.
    """
    units = [_sentence(index, words=40) for index in range(12)]
    for messages in (
        [{"role": "user", "content": " ".join(units)}],
        [{"role": "system", "content": "policy"}]
        + [{"role": "user", "content": unit} for unit in units],
    ):
        result = cb.compress_messages(messages)
        assert result.compressed
        for message in result.messages:
            for piece in cb.sentences(str(message["content"])):
                assert (
                    piece == cb.OMISSION_MARKER
                    or piece in units
                    or piece == "policy"
                ), piece
