"""The time for one answer (Final Build Document section 5, "Speak or type")."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.services.assessment_conversation import answer_window as aw


def test_the_times_are_the_build_documents_by_default() -> None:
    assert aw.timing("past_experience", follow_up=False) == {"think": 30, "speak": 120, "type": 180}
    assert aw.timing("work_situation", follow_up=False) == {"think": 60, "speak": 180, "type": 270}
    assert aw.timing("business", follow_up=False) == {"think": 90, "speak": 240, "type": 360}
    # A follow-up has its own time, whatever its question was.
    assert aw.timing("business", follow_up=True) == {"think": 15, "speak": 90, "type": 135}
    # A code reading question is a work situation.
    assert aw.timing("code_reading", follow_up=False) == aw.timing("work_situation", follow_up=False)
    assert aw.timing(None, follow_up=False) is None


def test_the_times_are_a_setting(monkeypatch) -> None:
    table = dict(get_settings().interview_turn_seconds)
    table["past_experience"] = {"think": 5, "speak": 10, "type": 20}
    monkeypatch.setattr(get_settings(), "interview_turn_seconds", table)
    assert aw.timing("past_experience", follow_up=False) == {"think": 5, "speak": 10, "type": 20}


def test_the_window_follows_the_way_the_answer_was_given() -> None:
    row = {"think": 30, "speak": 120, "type": 180}
    assert aw.window_seconds(row, "voice") == 150
    assert aw.window_seconds(row, "typed") == 210
    assert aw.window_seconds(row, "mixed") == 210
    assert aw.whole_window(row) == 210
    grace = get_settings().assessment_submit_grace_seconds
    assert not aw.over(150 + grace, row, "voice")
    assert aw.over(151 + grace, row, "voice")
    assert not aw.over(151 + grace, row, "typed")
    assert not aw.over(10_000, None, "typed")


def test_a_late_answer_keeps_the_words_saved_in_time() -> None:
    conversation = SimpleNamespace(draft_turn_seq=4, draft_answer_json={"answer": " Saved words "})
    assert aw.late_text(conversation, 4) == "Saved words"
    assert aw.late_text(conversation, 5) == aw.NO_ANSWER_TEXT
    assert aw.late_text(SimpleNamespace(draft_turn_seq=None, draft_answer_json=None), 4) == aw.NO_ANSWER_TEXT


def test_no_answer_before_ready() -> None:
    with pytest.raises(HTTPException) as refused:
        aw.require_ready(SimpleNamespace(turn_allocation_seconds=None))
    assert refused.value.status_code == 409
    aw.require_ready(SimpleNamespace(turn_allocation_seconds=210))
