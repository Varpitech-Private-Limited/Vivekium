"""The Conversation notes vocabulary (owner, 2026-12-28).

Rewritten on 2026-12-28: the consequence paths (A terminates, B warns, C logs)
were removed with the warnings and the terminations, and the camera, face,
device-pause and fast-typing identifiers left the catalog. This file restates
the vocabulary INDEPENDENTLY of `catalog.py` so a change to one has to be made
in both, and checks the schema refuses an identifier the browser may not emit.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.proctoring import EventBatchIn, EventIn
from app.services.proctoring import catalog

#: What the browser may send: away from the screen, paste attempts, a second
#: screen, another voice, its own checks stopping.
CLIENT = {
    "WINDOW_FOCUS_LOST",
    "FULLSCREEN_EXITED",
    "BLOCKED_ACTION_ATTEMPTED",
    "MULTIPLE_DISPLAYS_DETECTED",
    "SECOND_VOICE_HEARD",
    "INTEGRITY_CHECK_WARNING",
}
#: What only the server derives.
SERVER_ONLY = {
    "SECOND_DEVICE_DETECTED",
    "WHOLE_ANSWER_AT_ONCE",
    "MONITORING_INTERRUPTED",
    "ABUSIVE_INPUT",
    "PROMPT_INJECTION_ATTEMPT",
}
#: Removed on 2026-12-28 or before; a stored row is skipped by the report.
REMOVED = {
    "INTEGRITY_CHECK_FAILED",
    "DEVICE_PAUSE_LIMIT_EXCEEDED",
    "DEVICE_RECOVERY_TIMED_OUT",
    "FAST_TEXT_ENTRY",
    "QUICK_ANSWER_AFTER_GAP",
    "UNIFORM_TEXT_ENTRY",
    "LOW_TYPED_RATIO",
    "MOUSE_BEHAVIOR_DEVIATION",
    "AI_TEXT_SIGNAL",
    "CAMERA_PERMISSION_LOST",
    "CAMERA_STREAM_FAILED",
    "FACE_ABSENT_BRIEF",
    "SECOND_PERSON_DETECTED",
    "SECOND_VOICE_DETECTED",
    "KEYBOARD_SHORTCUT_BLOCKED",
    "SESSION_QUALITY_DEGRADED",
    "TYPING_TIMINGS_MISSING",
    "RECRUITER_STOPPED",
}


def test_the_catalog_is_exactly_the_noted_facts() -> None:
    assert set(catalog.CATALOG) == CLIENT | SERVER_ONLY
    assert catalog.CLIENT_EMITTABLE == CLIENT
    assert not REMOVED & set(catalog.CATALOG)


def test_there_is_no_consequence_path_any_more() -> None:
    """A note never warns and never ends a conversation: the catalog carries
    no path, no terminating set and no warning set."""
    for name in ("PATH_A", "PATH_B", "TERMINATING", "WARNING_EVENTS", "LOGGED_ONLY"):
        assert not hasattr(catalog, name), name
    assert not {"path", "terminates", "warns"} & set(catalog.EventSpec.__dataclass_fields__)


def test_the_conduct_events_are_server_only_and_never_shown() -> None:
    assert catalog.CONDUCT_EVENTS == {"ABUSIVE_INPUT", "PROMPT_INJECTION_ATTEMPT"}
    for event_type in catalog.CONDUCT_EVENTS:
        spec = catalog.spec_for(event_type)
        assert not spec.client_emittable and spec.group == catalog.GROUP_NOT_SHOWN


def test_every_entry_belongs_to_exactly_one_group() -> None:
    groups = {
        catalog.GROUP_SCREEN, catalog.GROUP_AUDIO, catalog.GROUP_ANSWERS,
        catalog.GROUP_SYSTEM, catalog.GROUP_NOT_SHOWN,
    }
    for spec in catalog.CATALOG.values():
        assert spec.group in groups, spec.event_type


@pytest.mark.parametrize("event_type", sorted(SERVER_ONLY | REMOVED))
def test_a_client_cannot_emit_a_server_or_removed_event(event_type: str) -> None:
    with pytest.raises(ValidationError):
        EventIn(event_type=event_type, occurred_at=datetime.now(timezone.utc))


def test_another_voice_is_a_client_event() -> None:
    event = EventIn(event_type="SECOND_VOICE_HEARD", occurred_at=datetime.now(timezone.utc))
    assert catalog.spec_for(event.event_type).group == catalog.GROUP_AUDIO


def test_an_unknown_identifier_is_refused_at_the_schema() -> None:
    with pytest.raises(ValidationError):
        EventIn(event_type="SOMETHING_ELSE", occurred_at=datetime.now(timezone.utc))
    assert not catalog.is_known("SOMETHING_ELSE")


def test_a_batch_must_carry_at_least_one_event() -> None:
    with pytest.raises(ValidationError):
        EventBatchIn(events=[])


def test_event_metadata_is_bounded_to_a_label() -> None:
    """A frame is megabytes; a label is bytes. The metadata field is the one
    place a client could smuggle an image through, and it is capped."""
    with pytest.raises(ValidationError):
        EventIn(
            event_type="WINDOW_FOCUS_LOST",
            occurred_at=datetime.now(timezone.utc),
            metadata={"frame": "x" * 5000},
        )
