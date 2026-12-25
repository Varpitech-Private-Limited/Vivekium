"""The drift check (Humalligence O4): agreement with the stored run, the
`ai.drift` alert, the weekly task off by default, and the product grader."""
from __future__ import annotations

import json
import logging

from app.core.config import get_settings
from app.scripts import drift_check as drift
from app.workers import tasks

CASES = drift.load_cases()


def _grader(words: dict[str, str | None] | None = None, default: str | None = "Matching"):
    async def grade(case):
        return (words or {}).get(case["case_id"], default)

    return grade


def test_the_drift_set_is_one_case_per_cell() -> None:
    assert len(CASES) == 24
    assert all({"case_id", "question", "rubric", "answer"} <= set(c) for c in CASES)


def test_agreement_counts_an_ungraded_case_as_a_disagreement() -> None:
    assert drift.agreement({"a": "Matching", "b": "Matching"}, {"a": "Matching", "b": None}) == 0.5
    assert drift.agreement({"a": None}, {"a": None}) == 0.0
    assert drift.agreement({"a": "Matching"}, {"z": "Matching"}) is None


async def test_no_stored_run_is_unavailable_and_alerts(tmp_path, caplog) -> None:
    with caplog.at_level(logging.WARNING, logger="app.scripts.drift_check"):
        result = await drift.check(0.9, _grader(), stored_path=tmp_path / "none.json")
    assert result["status"] == "unavailable"
    assert any(r.getMessage().startswith("ai.drift agreement=unavailable threshold=0.9") for r in caplog.records)


async def test_a_steady_grader_passes_and_a_drifted_one_alerts(tmp_path, caplog) -> None:
    stored = tmp_path / "stored.json"
    body = await drift.record(_grader(), stored_path=stored, note="test")
    assert json.loads(stored.read_text(encoding="utf-8"))["grades"] == body["grades"]

    with caplog.at_level(logging.INFO, logger="app.scripts.drift_check"):
        steady = await drift.check(0.9, _grader(), stored_path=stored)
    assert steady == {"status": "measured", "agreement": 1.0, "threshold": 0.9, "cases": 24, "not_graded": 0}
    assert not [r for r in caplog.records if r.getMessage().startswith("ai.drift")]

    moved = {c["case_id"]: "Partly Matching" for c in CASES[:6]}
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="app.scripts.drift_check"):
        drifted = await drift.check(0.9, _grader(moved), stored_path=stored)
    assert drifted["status"] == "drifted" and drifted["agreement"] == 0.75
    assert any(r.getMessage().startswith("ai.drift agreement=0.7500 threshold=0.9") for r in caplog.records)


async def test_the_product_grader_turns_the_score_into_a_word() -> None:
    async def scores_80(task, messages, **kwargs):
        payload = json.loads(messages[-1]["content"])
        assert payload["question"] == CASES[0]["question"] and "rubric" in payload
        return json.dumps({"score": 80})

    assert await drift.product_grade(CASES[0], invoke=scores_80) == "Matching"


def test_the_weekly_task_does_nothing_while_off(monkeypatch) -> None:
    called = []
    monkeypatch.setattr(drift, "check", lambda threshold: called.append(threshold))
    assert get_settings().ai_drift_check_enabled is False
    assert tasks.check_ai_drift() == {"status": "skipped", "reason": "ai_drift_check_enabled is off"}
    assert not called


def test_the_weekly_task_runs_the_check_when_on(monkeypatch) -> None:
    monkeypatch.setenv("AI_DRIFT_CHECK_ENABLED", "true")
    get_settings.cache_clear()
    try:
        async def fake_check(threshold):
            return {"status": "measured", "threshold": threshold}

        monkeypatch.setattr(drift, "check", fake_check)
        assert tasks.check_ai_drift() == {"status": "measured", "threshold": 0.9}
    finally:
        monkeypatch.delenv("AI_DRIFT_CHECK_ENABLED")
        get_settings.cache_clear()


def test_every_drift_case_says_it_is_synthetic_and_unverified() -> None:
    """A drift case is generated content, never a label: each says so itself."""
    for case in CASES:
        assert case["source"] == "synthetic" and case["human_verified"] is False, case["case_id"]
        assert "expected_label" not in case and "synthetic_target" not in case
