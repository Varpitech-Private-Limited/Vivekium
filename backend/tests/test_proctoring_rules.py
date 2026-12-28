"""The Conversation notes rules, without a database (owner, 2026-12-28).

Rewritten on 2026-12-28 with the change it pins. Removed with their rules:
the warning state machine (three attempts, the last warning), every
termination (an unrecovered page check, the device pause), the typing
baseline, the fast-typing rule ("fast typing is fine"), the steady-span rule
and the pointer rule. What is left is pure:

  * what the server makes of a client event (`ingestion.note_for`), with the
    short-lived store replaced by a dictionary; the real store is exercised by
    `test_proctoring_pipeline.py`;
  * whether a whole answer appeared at once (`behaviour.evaluate`);
  * the second-device rule over a sequence of heartbeats.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.schemas.assessments import AnswerBehaviourIn
from app.schemas.proctoring import EventIn
from app.services.proctoring import behaviour, ingestion, state
from app.services.proctoring.config import get_config

CONFIG = get_config()
NOW = datetime(2026, 12, 28, 10, 30, tzinfo=timezone.utc)
MS = 1000


class _Store:
    """The four store calls the rules make, in memory."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def in_cooldown(self, _sid, key):
        return f"cooldown:{key}" in self.values

    async def start_cooldown(self, _sid, key, _seconds):
        self.values[f"cooldown:{key}"] = "1"

    async def claim_once(self, _sid, marker):
        if f"once:{marker}" in self.values:
            return False
        self.values[f"once:{marker}"] = "1"
        return True

    async def remember(self, _sid, name, value):
        self.values[f"marker:{name}"] = value

    async def recall(self, _sid, name):
        return self.values.get(f"marker:{name}")


@pytest.fixture
def store(monkeypatch) -> _Store:
    fake = _Store()
    for name in ("in_cooldown", "start_cooldown", "claim_once", "remember", "recall"):
        monkeypatch.setattr(state, name, getattr(fake, name))
    return fake


PS = SimpleNamespace(id=uuid.uuid4(), tenant_id=uuid.uuid4())


def _event(event_type: str, duration_ms: int | None = None, **metadata) -> EventIn:
    return EventIn(event_type=event_type, occurred_at=NOW, duration_ms=duration_ms, metadata=metadata)


# ── What the server makes of a client event ──────────────────────────────────


async def test_a_focus_loss_under_the_ignore_window_is_not_noted(store) -> None:
    short = int(CONFIG.focus_loss_ignore_under_seconds * MS) - 1
    assert await ingestion.note_for(PS, _event("WINDOW_FOCUS_LOST", short), CONFIG) == {
        ingestion.NOTE_KEY: ingestion.NOTE_UNDER_IGNORE_WINDOW
    }


async def test_leaving_the_screen_twice_in_the_merge_window_is_one_act(store) -> None:
    """Switching tab also leaves full screen; the browser reports both."""
    first = await ingestion.note_for(PS, _event("WINDOW_FOCUS_LOST", 9_000), CONFIG)
    second = await ingestion.note_for(PS, _event("FULLSCREEN_EXITED", 9_000), CONFIG)
    assert first == {} and second == {ingestion.NOTE_KEY: ingestion.NOTE_SAME_ACT}


async def test_a_second_screen_and_a_paste_are_noted_as_sent(store) -> None:
    for event in (_event("MULTIPLE_DISPLAYS_DETECTED"), _event("BLOCKED_ACTION_ATTEMPTED", action="paste")):
        assert await ingestion.note_for(PS, event, CONFIG) == {}


def test_nothing_in_ingestion_warns_or_ends_a_conversation() -> None:
    for name in ("terminate", "decide_warning", "outcome_for_termination",
                 "acknowledge_warning", "classify", "order_analysis"):
        assert not hasattr(ingestion, name), name


# ── The second device ────────────────────────────────────────────────────────


class _Session:
    def __init__(self) -> None:
        self.added: list = []

    def add(self, row) -> None:
        self.added.append(row)


async def _beat(session, page: str, at: datetime) -> None:
    await ingestion._second_device(session, PS, page, at, CONFIG.heartbeat_gap_seconds)


async def test_two_pages_heartbeating_together_are_noted_once(store) -> None:
    session = _Session()
    step = timedelta(seconds=CONFIG.heartbeat_interval_seconds // 2)
    for index, page in enumerate(["page-aaaa", "page-bbbb", "page-aaaa", "page-bbbb", "page-aaaa"]):
        await _beat(session, page, NOW + index * step)
    assert [row.event_type for row in session.added] == ["SECOND_DEVICE_DETECTED"]


async def test_a_page_reopened_is_not_a_second_device(store) -> None:
    """A reload in a new tab never returns to the older page."""
    session = _Session()
    step = timedelta(seconds=CONFIG.heartbeat_interval_seconds)
    for index, page in enumerate(["page-aaaa", "page-aaaa", "page-bbbb", "page-bbbb", "page-cccc"]):
        await _beat(session, page, NOW + index * step)
    assert session.added == []


async def test_an_old_page_returning_long_after_is_not_a_second_device(store) -> None:
    session = _Session()
    await _beat(session, "page-aaaa", NOW)
    await _beat(session, "page-bbbb", NOW + timedelta(seconds=5))
    await _beat(session, "page-aaaa", NOW + timedelta(seconds=CONFIG.heartbeat_gap_seconds + 60))
    assert session.added == []


# ── A whole answer appearing at once ─────────────────────────────────────────


def _typed(count: int, *, gap_ms: int = 200, backspaces: int = 0) -> AnswerBehaviourIn:
    offsets = [i * gap_ms for i in range(count)]
    return AnswerBehaviourIn(keydown_offsets_ms=offsets, backspace_offsets_ms=offsets[:backspaces])


def test_fast_typing_is_fine() -> None:
    """Owner, 2026-12-28. A whole answer typed at a pace no hand keeps for
    long is still typed, and is not noted."""
    length = CONFIG.low_ratio_min_length * 3
    summary = behaviour.summarise(_typed(length, gap_ms=15), length)
    assert behaviour.evaluate(summary, CONFIG) is None


def test_text_that_arrived_without_typing_is_a_whole_answer_at_once() -> None:
    length = CONFIG.low_ratio_min_length * 4
    found = behaviour.evaluate(behaviour.summarise(_typed(20), length), CONFIG)
    assert found is not None and found["rules"] == ["text_without_typing"]


def test_a_short_answer_is_never_judged_on_its_ratio() -> None:
    summary = behaviour.summarise(_typed(5), CONFIG.low_ratio_min_length)
    assert behaviour.evaluate(summary, CONFIG) is None


def test_a_long_gap_then_a_whole_answer_at_once_is_noted() -> None:
    gap = (CONFIG.quick_answer_gap_seconds + 1) * MS
    after = [gap + i * 50 for i in range(CONFIG.quick_answer_min_chars)]
    data = AnswerBehaviourIn(keydown_offsets_ms=[0, *after])
    found = behaviour.evaluate(behaviour.summarise(data, len(after) + 1), CONFIG)
    assert found is not None and found["rules"] == ["all_at_once_after_gap"]


def test_ordinary_thinking_then_typing_is_not_noted() -> None:
    gap = (CONFIG.quick_answer_gap_seconds + 1) * MS
    after = [gap + i * 400 for i in range(CONFIG.quick_answer_min_chars)]
    data = AnswerBehaviourIn(keydown_offsets_ms=[0, *after])
    assert behaviour.evaluate(behaviour.summarise(data, len(after) + 1), CONFIG) is None


def test_corrections_are_not_counted_as_characters_typed() -> None:
    summary = behaviour.summarise(_typed(100, backspaces=30), 100)
    assert (summary.keystrokes, summary.corrections, summary.typed_chars) == (100, 30, 70)


def test_the_note_carries_no_raw_offsets() -> None:
    length = CONFIG.low_ratio_min_length * 4
    found = behaviour.evaluate(behaviour.summarise(_typed(20), length), CONFIG)
    assert found is not None
    for key, value in found.items():
        assert key == "rules" or not isinstance(value, (list, tuple, dict)), found
