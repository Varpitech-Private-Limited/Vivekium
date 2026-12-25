"""Calibration anchors from human labels (lane L4 Q5): loaded only from
`human_verified: true` cases, empty until then, and sent to the grader as
data. No database."""
from __future__ import annotations

import json

import pytest

from app.core.config import get_settings
from app.services import rating
from app.services.miti import anchors, items


def _set(tmp_path, cases) -> object:
    (tmp_path / "2026.Q4.1").mkdir()
    (tmp_path / "2026.Q4.1" / "cases.json").write_text(json.dumps({"cases": cases}), encoding="utf-8")
    anchors.cases.cache_clear()
    return tmp_path


def test_the_shipped_set_has_no_human_labels_so_there_are_no_anchors() -> None:
    anchors.cases.cache_clear()
    assert anchors.load() == {}


def test_only_human_verified_grade_labelled_answers_are_anchors(tmp_path) -> None:
    root = _set(tmp_path, [
        {"case_id": "a", "human_verified": True, "expected_label": rating.GRADE_MATCHING, "answer": "I  built it."},
        {"case_id": "b", "human_verified": False, "expected_label": rating.GRADE_HIGHLY, "answer": "Model said so."},
        {"case_id": "c", "human_verified": "true", "expected_label": rating.GRADE_NOT, "answer": "A string is not true."},
        {"case_id": "d", "human_verified": True, "expected_label": "Excellent", "answer": "Not a grade."},
        {"case_id": "e", "human_verified": True, "expected_label": rating.GRADE_PARTLY, "answer": ""},
        *({"case_id": f"m{i}", "human_verified": True, "expected_label": rating.GRADE_MATCHING, "answer": f"More {i}."}
          for i in range(3)),
    ])
    assert anchors.load(root) == {rating.GRADE_MATCHING: ("I built it.", "More 0.")}


def test_an_unreadable_set_is_no_anchors_and_is_logged(tmp_path, caplog) -> None:
    (tmp_path / "v1").mkdir()
    (tmp_path / "v1" / "cases.json").write_text("{not json", encoding="utf-8")
    anchors.cases.cache_clear()
    with caplog.at_level("WARNING"):
        assert anchors.load(tmp_path) == {}
    assert any("miti.anchors_unreadable" in r.getMessage() for r in caplog.records)


async def _payload(monkeypatch, found) -> dict:
    sent = []

    async def judge(task, messages, **kwargs):
        sent.append(json.loads(messages[1]["content"]))
        return '{"band": "75_89", "position": "mid"}'

    monkeypatch.setattr(anchors, "load", lambda: found)
    await items._rubric_judgement(None, framing="Why?", rubric={"75_89": "Names it."}, answer="Because.", invoke=judge)
    return sent[0]


@pytest.mark.parametrize("on", [True, False])
async def test_anchors_ride_as_data_only_when_on_and_present(monkeypatch, on) -> None:
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)
    monkeypatch.setattr(get_settings(), "grading_calibration_anchors", on)
    found = {rating.GRADE_MATCHING: ("I built the queue and measured it.",)}
    payload = await _payload(monkeypatch, found)
    assert (items.ANCHORS_KEY in payload) is on
    if on:
        assert payload[items.ANCHORS_KEY] == {rating.GRADE_MATCHING: ["I built the queue and measured it."]}
    monkeypatch.setattr(get_settings(), "grading_calibration_anchors", True)
    assert items.ANCHORS_KEY not in await _payload(monkeypatch, {}), "no labels, no key"
    monkeypatch.setattr(get_settings(), "criterion_rubrics", False)
    assert items.ANCHORS_KEY not in await _payload(monkeypatch, found), "inert with CRITERION_RUBRICS off"
