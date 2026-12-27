"""Every paste attempt is refused, stored and counted in the Conversation notes.

The browser refuses the action and reports it as `BLOCKED_ACTION_ATTEMPTED`
with the action it refused in `metadata.action` (`frontend/lib/proctoring/
lockdown`). The server stores EVERY refused action as its own row and the
notes count the paste attempts (a paste or a drop) in one sentence.

Changed on 2026-12-28 with the behaviour it pins: only paste attempts are a
fact the owner asked for, so a refused copy, right-click or print is stored
and not shown, and no attempt is a warning any more.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.schemas.proctoring import EventBatchIn, EventIn
from app.services.proctoring import catalog, ingestion
from app.services.proctoring import report as proctoring_report
from app.services.proctoring.report import EventView

from tests.test_proctoring_pipeline import _Fx, _cleanup, _events, _factory_or_skip, _load, _seed

T0 = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


class _Ps:
    def __init__(self) -> None:
        self.started_at = T0
        self.consented_at = T0
        self.ended_at = T0 + timedelta(minutes=40)
        self.outcome = "completed"


def _blocked(minute: int, action: str | None) -> EventView:
    return EventView(
        event_type="BLOCKED_ACTION_ATTEMPTED",
        occurred_at=T0 + timedelta(minutes=minute),
        duration_ms=None,
        path=catalog.PATH_NOTED,
        warning_issued=False,
        warning_number=None,
        metadata={} if action is None else {"action": action, "via": "field"},
    )


def _compose(actions: list[str | None]) -> dict:
    return proctoring_report.compose(
        candidate_name="A Candidate",
        assessment_name="Tatva Assessment for a role",
        ps=_Ps(),
        events=[_blocked(minute, action) for minute, action in enumerate(actions)],
    )


def test_a_paste_attempt_is_a_client_event() -> None:
    assert "BLOCKED_ACTION_ATTEMPTED" in catalog.CLIENT_EMITTABLE


def test_pastes_and_drops_are_counted_together() -> None:
    content = _compose(["paste", "drop", "paste", "copy", "print", None])
    assert content["findings"]["screen_browser"] == ["Tried to paste text into an answer three times."]


def test_every_paste_attempt_has_its_own_row_in_the_activity_log() -> None:
    content = _compose(["paste", "copy", "drop"])
    assert [row["what_happened"] for row in content["activity_log"]] == [
        "Tried to paste text", "Tried to paste text",
    ]


def test_no_paste_attempt_means_no_paste_line() -> None:
    content = _compose(["copy", "cut", None])
    assert content["findings"]["screen_browser"] == ["Nothing was noted."]


@pytest.mark.asyncio
async def test_every_refused_action_is_stored_and_none_is_a_warning() -> None:
    from app.core.db import superadmin_scope

    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        now = datetime.now(timezone.utc)
        batch = EventBatchIn(
            events=[
                EventIn(
                    event_type="BLOCKED_ACTION_ATTEMPTED",
                    occurred_at=now,
                    metadata={"action": action, "via": "field"},
                )
                for action in ("paste", "paste", "copy", "drop", "print")
            ]
        )
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    out = await ingestion.ingest(s, ps, batch, now=now)
                    assert out.accepted == 5
                    rows = await _events(s, fx)
                    assert [row.event_type for row in rows] == ["BLOCKED_ACTION_ATTEMPTED"] * 5
                    assert not any(row.warning_issued for row in rows)
                    ps.outcome = "completed"
                    ps.ended_at = now
                    report = await proctoring_report.generate(s, ps)
                    assert report.report_content["findings"]["screen_browser"] == [
                        "Tried to paste text into an answer three times."
                    ]
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()
