"""Interview telemetry: the log line's shape and the promise that none of it can ever break the request it observes.

The privacy tests are the ones that matter most here. A telemetry module is
edited casually -- "just add the answer so we can see what they said" is a
one-line change that nobody reviews hard -- so the rule that answer and question
TEXT never reaches an ordinary log is pinned rather than merely documented.
"""
from __future__ import annotations

import logging

import pytest

from app.services import interview_telemetry as it
from app.services.interview_telemetry import (
    TurnEvent,
    record_turn,
)


def _event(**overrides) -> TurnEvent:
    base = dict(
        conversation_id="conv-1",
        turn_index=0,
        question_key="tech_kafka_1",
        domain="technical",
        answer_label="substantive",
        action="advanced",
        generated=True,
        degraded=False,
        latency_ms=100,
    )
    base.update(overrides)
    return TurnEvent(**base)


# ── The log line ─────────────────────────────────────────────────────────────

def test_record_turn_emits_one_info_line_in_key_value_shape(caplog):
    with caplog.at_level(logging.INFO, logger=it.logger.name):
        record_turn(_event(turn_index=3, action="followed_up", latency_ms=812))

    assert len(caplog.records) == 1
    line = caplog.records[0].getMessage()
    assert caplog.records[0].levelno == logging.INFO
    assert line.startswith("interview_telemetry.turn ")
    for fragment in (
        "conversation_id=conv-1",
        "turn_index=3",
        "question_key=tech_kafka_1",
        "domain=technical",
        "answer_label=substantive",
        "action=followed_up",
        "generated=True",
        "degraded=False",
        "latency_ms=812",
    ):
        assert fragment in line


def test_log_line_has_no_spaces_inside_a_value(caplog):
    """A value with a space in it silently breaks every `key=value` query
    written against this line -- the next field reads as part of this one."""
    with caplog.at_level(logging.INFO, logger=it.logger.name):
        record_turn(_event(question_key="two words here", domain="pp i"))

    line = caplog.records[0].getMessage()
    fields = line.split()[1:]  # drop the event name
    assert all("=" in field for field in fields)
    assert "question_key=two_words_here" in line


# ── Privacy ──────────────────────────────────────────────────────────────────

def test_turn_line_never_carries_answer_or_question_text(caplog):
    """TurnEvent has no field for text, and the line must not acquire one by
    some other route (a repr of the event, a stray %s of the whole object)."""
    with caplog.at_level(logging.INFO, logger=it.logger.name):
        record_turn(_event())

    line = caplog.records[0].getMessage()
    assert "TurnEvent" not in line
    for forbidden in ("answer=", "text=", "question_text=", "name=", "email=", "@"):
        assert forbidden not in line


def test_a_label_carrying_smuggled_answer_text_is_truncated(caplog):
    """Defence in depth against the caller mistake this module cannot prevent:
    passing an answer where a label belongs. It must cost 64 characters of log,
    not a paragraph of a real candidate's answer."""
    smuggled = "I led the migration off Kafka at " + ("x" * 500)
    with caplog.at_level(logging.INFO, logger=it.logger.name):
        record_turn(_event(answer_label=smuggled))

    line = caplog.records[0].getMessage()
    assert len(line) < 400
    assert "x" * 100 not in line


@pytest.mark.parametrize("bad", [None, object(), "junk", 3])
def test_record_turn_never_raises(bad):
    record_turn(bad)


def test_record_turn_survives_a_broken_logging_handler(monkeypatch):
    """The failure mode nobody anticipates: logging itself throws. A formatter
    misconfiguration must not take down a live assessment turn."""
    def explode(*args, **kwargs):
        raise RuntimeError("handler is broken")

    monkeypatch.setattr(it.logger, "info", explode)
    record_turn(_event())


def test_module_has_no_em_dash():
    """tests/test_platform_audit.py enforces this repo-wide; asserted here too
    so a local edit fails fast rather than in an unrelated audit run."""
    import inspect

    source = inspect.getsource(it)
    assert chr(8212) not in source


# ── A contained failure is not a silent one (2026-09-24) ─────────────────────


def test_a_failed_emit_is_logged_by_class_and_never_by_message(monkeypatch, caplog):
    """Each observer used to end in `except Exception: pass`, so a telemetry
    line that stopped being written looked like a conversation with no turns.
    The failure is now a WARNING naming the emitter and the exception CLASS.
    The message is never logged: an exception raised while formatting a field
    can quote that field, and the fields are what this module keeps out."""
    def explode(*args, **kwargs):
        raise RuntimeError("SMUGGLED candidate answer text")

    monkeypatch.setattr(it.logger, "info", explode)
    caplog.set_level(logging.WARNING, logger=it.logger.name)
    record_turn(_event())

    lines = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert lines == [
        "interview_telemetry.emit_failed emitter=turn err=RuntimeError",
    ]
    assert all(r.exc_info is None for r in caplog.records)
    assert not any("SMUGGLED" in line for line in lines)
