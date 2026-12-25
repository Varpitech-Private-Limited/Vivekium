"""The tier comparison (Humalligence M7), with one fake grader per tier."""
from __future__ import annotations

import asyncio
import json

import pytest

from app.evaluation import compare_tiers as ct
from app.evaluation import golden, grading

CASES = golden.load_judged_set(golden.SET_REASONING, golden.SYNTHETIC_VERSION).cases[:8]
PRICES = {
    "luna": grading.Price(0.10, 0.01, 0.50),
    "terra": grading.Price(1.00, 0.05, 5.00),
    "sol": grading.Price(2.00, 0.10, 10.00),
}


def _graders():
    return {
        "luna": grading.fake_grader("luna", flaky_every=3),
        "terra": grading.fake_grader("terra"),
        "sol": grading.fake_grader("sol"),
    }


def test_without_labels_quality_is_marked_indicative_and_cost_follows_the_prices(tmp_path) -> None:
    report = asyncio.run(ct.compare(_graders(), PRICES, CASES, repeats=3))
    assert report["quality_basis"] == ct.INDICATIVE
    luna, terra, sol = (report["tiers"][t] for t in ct.TIERS)
    assert luna["quality"]["self_agreement"] < terra["quality"]["self_agreement"] == 1.0
    assert "quadratic_weighted_kappa" not in terra["quality"]
    # The fake spends 800 fresh, 400 cached and 80 output tokens a call; 24 calls.
    per_call = (800 * 1.00 + 400 * 0.05 + 80 * 5.00) / 1_000_000
    assert terra["cost"]["total_usd"] == pytest.approx(24 * per_call)
    assert sol["cost"]["total_usd"] == pytest.approx(2 * terra["cost"]["total_usd"])
    assert terra["latency_ms"]["p95"] is not None
    target = tmp_path / "TIERS.md"
    ct.write_report(report, target)
    assert ct.INDICATIVE in target.read_text(encoding="utf-8")
    assert json.loads(target.with_suffix(".json").read_text(encoding="utf-8"))["cases"] == 8


def test_with_labels_quality_is_measured_against_them() -> None:
    labels = {case.case_id: golden.GRADE_WORDS[n % 4] for n, case in enumerate(CASES)}
    report = asyncio.run(ct.compare(_graders(), PRICES, CASES, repeats=1, labels=labels))
    assert report["quality_basis"] == "human labels"
    exact = report["tiers"]["terra"]["quality"]["exact_agreement"]
    assert exact["status"] == "measured" and exact["sample_size"] == 8


def test_a_tier_without_a_price_is_refused() -> None:
    with pytest.raises(ValueError):
        asyncio.run(ct.compare(_graders(), {"luna": PRICES["luna"]}, CASES))
