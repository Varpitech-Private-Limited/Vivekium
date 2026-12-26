"""Ordinal agreement metrics (Humalligence E3), each checked by hand."""
from __future__ import annotations

import math

import pytest

from app.evaluation import metrics as m

SCALE = ("A", "B", "C")
PAIRS = [("A", "A"), ("A", "B"), ("B", "B"), ("C", "C"), ("C", "A")]


def test_quadratic_weighted_kappa_by_hand() -> None:
    """Positions (truth, model): (0,0) (0,1) (1,1) (2,2) (2,0); n = 5, k = 3.
    Weights (i-j)^2/4: w01 = w12 = 0.25, w02 = 1.
    Observed weighted disagreement: (0,1) 0.25 + (2,0) 1 = 1.25.
    Truth totals A2 B1 C2; model totals A2 B2 C1.
    Expected = sum w_ij t_i p_j / n
      = [0.25*2*2 + 1*2*1] + [0.25*1*2 + 0.25*1*1] + [1*2*2 + 0.25*2*2], over 5
      = (3.0 + 0.75 + 5.0) / 5 = 1.75.
    QWK = 1 - 1.25 / 1.75 = 2/7."""
    assert math.isclose(m.quadratic_weighted_kappa(PAIRS, SCALE), 2 / 7)


def test_exact_and_adjacent_agreement_by_hand() -> None:
    """Exact: (0,0) (1,1) (2,2) = 3 of 5. Adjacent (|i-j| <= 1): all but (2,0) = 4 of 5."""
    assert m.exact_agreement(PAIRS, SCALE) == 0.6
    assert m.adjacent_agreement(PAIRS, SCALE) == 0.8


def test_weighted_kappa_is_undefined_not_zero_on_one_band() -> None:
    with pytest.raises(m.InsufficientData):
        m.quadratic_weighted_kappa([("A", "A"), ("A", "A")], SCALE)
    with pytest.raises(m.InsufficientData):
        m.quadratic_weighted_kappa([], SCALE)


def test_top_quartile_recall_by_hand() -> None:
    """n = 8 so k = ceil(8/4) = 2. Human values sorted 4,4,3,3,2,1,1,1: the
    2nd largest is 4, top = {a, g}. Model sorted 4,4,2,1,...: cut 4, top = {a, b}.
    Overlap {a}: recall 1/2."""
    human = {"a": 4, "b": 3, "c": 3, "d": 1, "e": 1, "f": 2, "g": 4, "h": 1}
    model = {"a": 4, "b": 4, "c": 1, "d": 1, "e": 1, "f": 1, "g": 2, "h": 1}
    assert m.top_quartile_recall(human, model) == 0.5


def test_top_quartile_recall_keeps_a_tie_at_the_cut() -> None:
    """n = 4, k = 1, but three cases tie at the top: all three are the human's
    top set. The model finds one of them: recall 1/3."""
    assert math.isclose(
        m.top_quartile_recall({"a": 4, "b": 4, "c": 4, "d": 1}, {"a": 4, "b": 1, "c": 1, "d": 1}), 1 / 3
    )


def test_run_to_run_agreement_by_hand() -> None:
    """x: A A B, mode share 2/3. y: B B B B, 1. z: A C, 1/2.
    Mean (2/3 + 1 + 1/2) / 3 = 13/18."""
    runs = {"x": ["A", "A", "B"], "y": ["B"] * 4, "z": ["A", "C"]}
    assert math.isclose(m.run_to_run_agreement(runs), 13 / 18)
    with pytest.raises(m.InsufficientData):
        m.run_to_run_agreement({"x": ["A"]})


def test_with_no_human_labels_every_metric_is_unavailable_and_carries_no_number() -> None:
    items = [m.LabelledGrade(f"c{n}", None, "A", {"level": "junior"}) for n in range(5)]
    report = m.human_label_report(items, SCALE)
    assert set(report) == {"quadratic_weighted_kappa", "exact_agreement", "adjacent_agreement", "top_quartile_recall"}
    for per_stratum in report.values():
        body = per_stratum[m.ALL_STRATUM].as_dict()
        assert body["status"] == "unavailable"
        assert "no human labels" in body["reason"]
        assert "value" not in body


def test_the_report_splits_by_stratum_and_carries_intervals() -> None:
    items = [
        m.LabelledGrade(f"c{n}", truth, predicted, {"level": "junior" if n < 3 else "senior"})
        for n, (truth, predicted) in enumerate(PAIRS)
    ]
    report = m.human_label_report(items, SCALE)
    exact = report["exact_agreement"]
    assert exact[m.ALL_STRATUM].value == 0.6
    # junior is pairs 0..2: (A,A) (A,B) (B,B), 2 of 3 exact.
    assert math.isclose(exact["level=junior"].value or 0.0, 2 / 3)
    assert exact["level=senior"].value == 0.5
    assert exact[m.ALL_STRATUM].interval is not None
    assert math.isclose(report["quadratic_weighted_kappa"][m.ALL_STRATUM].value or 0.0, 2 / 7)


def test_the_run_to_run_report_needs_no_label() -> None:
    runs = {"x": ["A", "A", "B"], "y": ["B"] * 4, "z": ["A", "C"]}
    report = m.run_to_run_report(runs, {"x": {"modality": "spoken"}, "y": {"modality": "typed"}, "z": {"modality": "typed"}})
    assert math.isclose(report[m.ALL_STRATUM].value or 0.0, 13 / 18)
    assert math.isclose(report["modality=typed"].value or 0.0, 0.75)
    assert report["modality=spoken"].note


def test_the_bootstrap_is_seeded() -> None:
    def qwk(sample):
        return m.quadratic_weighted_kappa(sample, SCALE)

    assert m.bootstrap_interval(qwk, PAIRS) == m.bootstrap_interval(qwk, PAIRS)
