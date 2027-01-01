"""The Conversation notes' content (build document sections 5 and 8).

Rewritten on 2026-12-28 with the change it pins: no warning and no ending is
recorded any more, the camera group and the fast-typing note are gone, and the
notes show only the facts the owner listed. The composer is pure, so every
property is asserted directly:

  * the number ban, run with `siddhi.numbers.scan`, the walker the delivered
    V-HINT payload goes through;
  * only the listed facts are shown, and rows of sessions before are read
    safely (skipped or mapped, never an error);
  * gaps are stated rather than hidden.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.proctoring import (
    OUTCOME_ABANDONED,
    OUTCOME_COMPLETED,
    OUTCOME_TECHNICAL_FAILURE,
    OUTCOME_TERMINATED_INTEGRITY,
    OUTCOME_TERMINATED_WARNINGS,
)
from app.schemas.proctoring import ProctoringReportOut
from app.services.proctoring import catalog, ingestion, phrasing
from app.services.proctoring import report as proctoring_report
from app.services.siddhi import numbers

START = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)
EM_DASH = chr(8212)


class _Session:
    """The fields `compose` reads."""

    def __init__(self, *, outcome: str = OUTCOME_COMPLETED, ended: bool = True) -> None:
        self.id = uuid.uuid4()
        self.consented_at = START
        self.started_at = START
        self.ended_at = START + timedelta(minutes=42) if ended else None
        self.outcome = outcome


def _event(
    event_type: str, *, minute: int = 1, duration_ms: int | None = None,
    metadata: dict | None = None, path: str = catalog.PATH_NOTED,
) -> proctoring_report.EventView:
    return proctoring_report.EventView(
        event_type=event_type,
        occurred_at=START + timedelta(minutes=minute),
        duration_ms=duration_ms,
        path=path,
        warning_issued=False,
        warning_number=None,
        metadata=metadata or {},
    )


def _compose(session: _Session, events: list) -> dict:
    return proctoring_report.compose(
        candidate_name="Priya Raman",
        assessment_name="Tatva Assessment for Platform Engineer",
        ps=session,
        events=events,
    )


def _out(content: dict) -> ProctoringReportOut:
    return ProctoringReportOut(**content, generated_at=START)


#: Rows a session before 2026-12-28 could hold. Skipped, never an error.
LEGACY_SKIPPED = (
    "FAST_TEXT_ENTRY", "UNIFORM_TEXT_ENTRY", "MOUSE_BEHAVIOR_DEVIATION", "AI_TEXT_SIGNAL",
    "DEVICE_DETECTED_PHONE", "SECOND_PERSON_DETECTED", "FACE_ABSENT_BRIEF",
    "CAMERA_OBSTRUCTED", "CAMERA_PERMISSION_LOST", "IDENTITY_MISMATCH", "LOW_LIGHT",
    "INTEGRITY_CHECK_FAILED", "DEVICE_PAUSE_LIMIT_EXCEEDED", "DEVICE_RECOVERED",
    "SESSION_QUALITY_DEGRADED", "TYPING_TIMINGS_MISSING", "KEYBOARD_SHORTCUT_BLOCKED",
    "SPEECH_DURING_NON_AUDIO_QUESTION", "RECRUITER_STOPPED", "SOMETHING_NEVER_KNOWN",
    # The second-voice check, dropped by register W-129.
    "SECOND_VOICE_HEARD", "SECOND_VOICE_DETECTED",
    # A whole answer at once, dropped on 2027-01-01, under its three names.
    "WHOLE_ANSWER_AT_ONCE", "QUICK_ANSWER_AFTER_GAP", "LOW_TYPED_RATIO",
)


def _busy_events() -> list:
    """Something of every fact, a conduct record, and every kind of legacy row."""
    return [
        _event("WINDOW_FOCUS_LOST", minute=2, duration_ms=8_000),
        _event("FULLSCREEN_EXITED", minute=2, duration_ms=8_000,
               metadata={ingestion.NOTE_KEY: ingestion.NOTE_SAME_ACT}),
        _event("WINDOW_FOCUS_LOST", minute=7, duration_ms=39_000),
        _event("WINDOW_FOCUS_LOST", minute=8, duration_ms=900,
               metadata={ingestion.NOTE_KEY: ingestion.NOTE_UNDER_IGNORE_WINDOW}),
        _event("BLOCKED_ACTION_ATTEMPTED", minute=10, metadata={"action": "paste"}),
        _event("BLOCKED_ACTION_ATTEMPTED", minute=11, metadata={"action": "drop"}),
        _event("BLOCKED_ACTION_ATTEMPTED", minute=12, metadata={"action": "copy"}),
        _event("SECOND_DEVICE_DETECTED", minute=15),
        _event("MULTIPLE_DISPLAYS_DETECTED", minute=16),
        _event("ABUSIVE_INPUT", minute=22),
        _event("MONITORING_INTERRUPTED", minute=30, duration_ms=45_000),
        *(_event(kind, minute=33, duration_ms=5_000, path="A") for kind in LEGACY_SKIPPED),
    ]


# ── The number ban and the word ban ──────────────────────────────────────────


def test_a_busy_report_carries_no_number_at_any_path() -> None:
    content = _compose(_Session(), _busy_events())
    assert not numbers.scan(_out(content), path="proctoring")


@pytest.mark.parametrize(
    "outcome",
    [OUTCOME_COMPLETED, OUTCOME_TERMINATED_WARNINGS, OUTCOME_TERMINATED_INTEGRITY,
     OUTCOME_TECHNICAL_FAILURE, OUTCOME_ABANDONED],
)
def test_every_outcome_composes_a_number_free_report(outcome: str) -> None:
    content = _compose(_Session(outcome=outcome), _busy_events())
    assert not numbers.scan(_out(content), path="proctoring")


def test_the_only_digits_in_the_report_are_clock_times() -> None:
    content = _compose(_Session(), _busy_events())
    for key in ("outcome", "summary", "closing", "candidate"):
        assert not any(c.isdigit() for c in content[key]), (key, content[key])
    for group in content["findings"].values():
        for sentence in group:
            assert not any(c.isdigit() for c in sentence), sentence
    for row in content["activity_log"]:
        for cell_key in ("what_happened", "how_long", "what_the_system_did"):
            assert not any(c.isdigit() for c in row[cell_key]), row
        assert re.fullmatch(r"\d{2}:\d{2}", row["time"]), row["time"]


def test_no_em_dash_and_no_identifier_reaches_the_report() -> None:
    rendered = repr(_compose(_Session(), _busy_events()))
    assert EM_DASH not in rendered
    for identifier in (*catalog.CATALOG, *LEGACY_SKIPPED):
        assert identifier not in rendered, identifier


@pytest.mark.parametrize("word", phrasing.FORBIDDEN_WORDS)
def test_no_forbidden_word_reaches_a_composed_report(word: str) -> None:
    content = _compose(_Session(outcome=OUTCOME_TERMINATED_INTEGRITY), _busy_events())
    haystack = " ".join(
        [content["outcome"], content["summary"], content["closing"]]
        + [s for group in content["findings"].values() for s in group]
        + [f"{r['what_happened']} {r['how_long']} {r['what_the_system_did']}" for r in content["activity_log"]]
    )
    assert not re.search(rf"(?<![a-z]){re.escape(word)}", haystack, re.IGNORECASE), word


# ── Only the facts ───────────────────────────────────────────────────────────


def test_the_facts_are_shown_in_plain_words() -> None:
    findings = _compose(_Session(), _busy_events())["findings"]
    assert findings["screen_browser"] == [
        "Left the conversation screen twice, for fifty-five seconds in total.",
        "Tried to paste text into an answer twice.",
        "The conversation was open on a second device or in a second browser window at the same time.",
        "A second screen was connected to the computer.",
    ]
    assert set(findings) == {"screen_browser"}


def test_rows_of_sessions_before_are_skipped_never_an_error() -> None:
    """A camera, face, typing or second-voice row is never shown."""
    only_legacy = [_event(kind, path="A") for kind in LEGACY_SKIPPED]
    content = _compose(_Session(), only_legacy)
    assert content["activity_log"] == []
    assert content["summary"] == phrasing.NO_EVENTS_AT_ALL
    assert content["findings"] == {"screen_browser": [phrasing.NO_ISSUES]}


def test_notes_stored_with_the_whole_answer_line_still_read() -> None:
    """A stored report keeps its sentence; a new one sends the key empty, so
    every reader of `answer_patterns` still finds a list."""
    stored = _compose(_Session(), [])
    stored["findings"] = {**stored["findings"], "answer_patterns": ["A whole answer appeared at once."]}
    assert _out(stored).findings.answer_patterns == ["A whole answer appeared at once."]
    assert _out(_compose(_Session(), [])).findings.answer_patterns == []


def test_a_stored_second_voice_row_is_skipped_never_shown_never_an_error() -> None:
    """Register W-129 dropped the check; rows stored before still read."""
    content = _compose(_Session(), [
        _event("SECOND_VOICE_HEARD", path="C"), _event("SECOND_VOICE_DETECTED", path="C"),
    ])
    assert content["activity_log"] == []
    assert content["summary"] == phrasing.NO_EVENTS_AT_ALL
    assert content["findings"] == {"screen_browser": [phrasing.NO_ISSUES]}


def test_a_conduct_record_and_a_refused_copy_are_not_shown() -> None:
    content = _compose(_Session(), [
        _event("ABUSIVE_INPUT"), _event("PROMPT_INJECTION_ATTEMPT"),
        _event("BLOCKED_ACTION_ATTEMPTED", metadata={"action": "copy"}),
    ])
    assert content["activity_log"] == []
    assert all(group == [phrasing.NO_ISSUES] for group in content["findings"].values())


def test_one_act_counts_once_but_adds_its_seconds() -> None:
    content = _compose(_Session(), [
        _event("WINDOW_FOCUS_LOST", duration_ms=10_000),
        _event("FULLSCREEN_EXITED", duration_ms=10_000,
               metadata={ingestion.NOTE_KEY: ingestion.NOTE_SAME_ACT}),
    ])
    assert content["findings"]["screen_browser"] == [
        "Left the conversation screen once, for twenty seconds."
    ]


def test_a_clean_session_says_nothing_was_noted() -> None:
    content = _compose(_Session(), [])
    assert content["summary"] == phrasing.NO_EVENTS_AT_ALL
    assert content["outcome"] == "Conversation completed."
    assert content["monitoring_was_incomplete"] is False


def test_a_gap_is_stated_and_marks_the_notes_incomplete() -> None:
    content = _compose(_Session(), [_event("MONITORING_INTERRUPTED", duration_ms=45_000)])
    assert "The page stopped reporting for forty-five seconds" in content["summary"]
    assert content["monitoring_was_incomplete"] is True


def test_the_activity_log_is_chronological_and_only_ever_noted() -> None:
    log = _compose(_Session(), _busy_events())["activity_log"]
    assert [row["time"] for row in log] == sorted(row["time"] for row in log)
    assert {row["what_the_system_did"] for row in log} == {phrasing.NOTED}
    assert log[0] == {
        "time": "15:32", "what_happened": "Left the conversation window",
        "how_long": "eight seconds", "what_the_system_did": "Noted",
    }


def test_an_ended_early_session_is_not_a_verdict() -> None:
    assert _compose(_Session(outcome=OUTCOME_TERMINATED_WARNINGS), [])["outcome"] == (
        "The conversation ended early."
    )


def test_the_date_line_carries_the_start_and_end_times() -> None:
    content = _compose(_Session(), [])
    assert re.search(r"\d{2}:\d{2} to \d{2}:\d{2}", content["date_line"]), content["date_line"]
    assert "December 2026" in content["date_line"]


def test_a_session_with_no_end_time_still_renders_a_date_line() -> None:
    assert "started at" in _compose(_Session(outcome=OUTCOME_ABANDONED, ended=False), [])["date_line"]


def test_the_report_timezone_matches_the_platforms_own() -> None:
    from app.core import config

    assert proctoring_report.REPORT_TIMEZONE == config.PLATFORM_TIMEZONE


def test_the_closing_line_names_identity_and_no_effect_on_a_grade() -> None:
    content = _compose(_Session(), [])
    assert content["closing"] == phrasing.CLOSING
    assert "Identity: to be checked by the employer at the first meeting" in content["closing"]


def test_the_composed_shape_validates_as_the_delivered_model() -> None:
    content = _compose(_Session(), _busy_events())
    out = _out(content)
    assert out.findings.screen_browser and out.activity_log and out.findings.camera == []
    assert set(content) == set(ProctoringReportOut.model_fields) - {"generated_at"}


def test_notes_stored_before_with_a_camera_group_still_read() -> None:
    """A report row is written once. One stored before 2026-12-28 carries a
    camera group; it still loads, and nothing writes one now."""
    stored = _compose(_Session(), [])
    stored["findings"]["camera"] = ["Nothing was recorded."]
    assert _out(stored).findings.camera == ["Nothing was recorded."]
