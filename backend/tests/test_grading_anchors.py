"""Calibration anchors from human labels (lane L4 Q5): loaded only from
`human_verified: true` cases, empty until then, and sent to the grader as
data. No database."""
from __future__ import annotations

import json

import pytest

from app.core.config import get_settings
from app.services import rating
from app.services.miti import anchors, items


def _case(case_id: str, answer: str, **extra) -> dict:
    """A case as golden.judged_case reads it: the answer under payload."""
    return {"case_id": case_id, "human_verified": False, "expected_label": "", "source": "synthetic",
            "payload": {"answer": answer, "question": "Q?", **extra}}


def _label(case_id: str, label: str, **over) -> dict:
    """A label as label_sheet.import_sheet writes it to labels.json."""
    return {"case_id": case_id, "label": label, "labeller": "a person", "labelled_on": "2026-12-27",
            "round": "first", "batch": "b1", "criteria": {}, "source": "human", "human_verified": True, **over}


def _set(tmp_path, cases, labels=None, version: str = anchors.LABELLED_VERSIONS[0]) -> object:
    folder = tmp_path / version
    folder.mkdir()
    (folder / "cases.json").write_text(json.dumps({"cases": cases}), encoding="utf-8")
    if labels is not None:
        (folder / "labels.json").write_text(json.dumps({"labels": labels}), encoding="utf-8")
    anchors.labelled.cache_clear()
    return tmp_path


def test_the_shipped_sets_have_no_human_labels_so_there_are_no_anchors() -> None:
    anchors.labelled.cache_clear()
    assert anchors.load() == {}


def test_without_a_labels_file_there_are_no_anchors(tmp_path) -> None:
    root = _set(tmp_path, [_case("a", "I built it.")])
    assert anchors.load(root) == {}


def test_human_first_round_labels_join_their_cases_answers(tmp_path) -> None:
    """Review E2: labels come from labels.json (source human, first round),
    joined to cases by case_id, the answer from payload.answer."""
    root = _set(tmp_path, [
        _case("a", "I  built it.", extra_turn_answer="And measured it."),
        _case("b", "Model said so."), _case("c", "Asked again."), _case("d", "Not a grade."),
        *(_case(f"m{i}", f"More {i}.") for i in range(3)),
    ], [
        _label("a", rating.GRADE_MATCHING),
        _label("b", rating.GRADE_HIGHLY, source="model"),
        _label("c", rating.GRADE_NOT, round="reask"),
        _label("d", "Excellent"),
        _label("ghost", rating.GRADE_PARTLY),
        *(_label(f"m{i}", rating.GRADE_MATCHING) for i in range(3)),
    ])
    assert anchors.load(root) == {rating.GRADE_MATCHING: ("I built it. And measured it.", "More 0.")}


def test_versions_are_chosen_explicitly_never_by_sorting(tmp_path) -> None:
    review, first = anchors.LABELLED_VERSIONS[-1], anchors.LABELLED_VERSIONS[0]
    _set(tmp_path, [_case("r", "From the review set.")], [_label("r", rating.GRADE_PARTLY)], version=review)
    root = _set(tmp_path, [_case("s", "From the first set.")], [_label("s", rating.GRADE_NOT)], version=first)
    (tmp_path / "2099.Z9.9").mkdir()
    (tmp_path / "2099.Z9.9" / "cases.json").write_text('{"cases": []}', encoding="utf-8")
    assert anchors.load(root) == {rating.GRADE_PARTLY: ("From the review set.",), rating.GRADE_NOT: ("From the first set.",)}


def test_an_unreadable_set_is_no_anchors_and_is_logged(tmp_path, caplog) -> None:
    folder = tmp_path / anchors.LABELLED_VERSIONS[0]
    folder.mkdir()
    (folder / "cases.json").write_text("{not json", encoding="utf-8")
    (folder / "labels.json").write_text(json.dumps({"labels": [_label("a", rating.GRADE_MATCHING)]}), encoding="utf-8")
    anchors.labelled.cache_clear()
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
