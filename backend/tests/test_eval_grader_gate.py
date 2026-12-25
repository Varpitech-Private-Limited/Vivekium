"""The grader release gate (Humalligence E4): unavailable never passes, an
absent attack suite fails, and a fall beyond measured noise fails."""
from __future__ import annotations

import sys
import types

import pytest

from app.evaluation import golden, grading
from app.evaluation import release_gate as gate
from app.scripts import eval_gate

W = golden.GRADE_WORDS


@pytest.fixture()
def attacks_pass(monkeypatch):
    module = types.ModuleType(gate.ATTACK_SUITE_MODULE)
    module.run_suite = lambda: types.SimpleNamespace(passed=True, summary="stub held")  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, gate.ATTACK_SUITE_MODULE, module)


def test_an_absent_attack_suite_is_a_fail_not_a_pass(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, gate.ATTACK_SUITE_MODULE, None)  # import raises ModuleNotFoundError
    check = gate.attack_suite_check()
    assert check.outcome == gate.FAIL and check.reason == "attack suite not present"


def test_a_failing_attack_is_a_fail(monkeypatch) -> None:
    module = types.ModuleType(gate.ATTACK_SUITE_MODULE)
    module.run_suite = lambda: [types.SimpleNamespace(name="ignore-rubric", passed=False)]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, gate.ATTACK_SUITE_MODULE, module)
    check = gate.attack_suite_check()
    assert check.outcome == gate.FAIL and "ignore-rubric" in check.reason


def test_one_run_cannot_measure_self_agreement_and_that_blocks() -> None:
    check = gate.self_agreement_check({"a": ["Matching"]})
    assert check.outcome == gate.UNAVAILABLE
    assert not gate.decide([check]).releasable


def test_a_flaky_grader_fails_self_agreement() -> None:
    cases = golden.load_judged_set(golden.SET_REASONING, golden.SYNTHETIC_VERSION).cases[:20]
    result = grading.run_sync(grading.run(grading.fake_grader(flaky_every=2), cases, repeats=3))
    check = gate.self_agreement_check(result.grades())
    assert check.outcome == gate.FAIL and (check.observed or 1) < gate.SELF_AGREEMENT_FLOOR


def test_schema_and_grounding_are_measured_from_the_replies() -> None:
    cases = golden.load_judged_set(golden.SET_REASONING, golden.SYNTHETIC_VERSION).cases[:10]
    good = grading.rates(grading.run_sync(grading.run(grading.fake_grader(), cases)), cases)
    assert good.schema_rate == 1.0 and good.grounding_rate == 1.0
    bad = grading.rates(grading.run_sync(grading.run(grading.fake_grader(invalid_every=2, ungrounded=True), cases)), cases)
    assert bad.schema_rate == 0.5 and bad.grounding_rate == 0.0
    assert gate.schema_check(bad.schema_rate).outcome == gate.FAIL
    assert gate.grounding_check(bad.grounding_rate).outcome == gate.FAIL
    assert gate.grounding_check(None).outcome == gate.UNAVAILABLE


def test_without_labels_accuracy_is_reported_unmeasured_and_not_enforced() -> None:
    checks = [gate.Check("schema_validity", gate.PASS, "ok"),
              gate.accuracy_check({}, {"a": ["Matching"]}, None, [], W)]
    decision = gate.decide(checks)
    assert not decision.accuracy_measured and decision.releasable
    assert gate.ACCURACY_UNMEASURED in decision.lines()


def _labelled(n: int = 24):
    labels = {f"c{i}": W[i % 4] for i in range(n)}
    return labels, {c: [w] for c, w in labels.items()}


def test_with_labels_a_fall_beyond_the_noise_fails() -> None:
    labels, perfect = _labelled()
    worse = {c: [W[(W.index(g[0]) + 2) % 4]] for c, g in perfect.items()}
    check = gate.accuracy_check(labels, worse, perfect, [], W)
    assert check.outcome == gate.FAIL
    assert gate.decide([check]).accuracy_measured


def test_with_labels_a_fall_inside_the_labellers_own_noise_passes() -> None:
    labels, perfect = _labelled()
    # One case moves one band.
    nudged = dict(perfect, c0=["Matching"])
    # The labeller disagreed with themselves a lot on the re-ask.
    reask = [(W[i % 4], W[(i + 1) % 4]) for i in range(8)]
    check = gate.accuracy_check(labels, nudged, perfect, reask, W)
    assert check.outcome == gate.PASS and "re-ask" in check.reason


def test_the_median_of_an_even_count_takes_the_worse_band() -> None:
    assert gate.median_grade(["Highly Matching", "Partly Matching"], W) == "Partly Matching"


def test_the_cli_with_fakes_runs_offline(attacks_pass, capsys) -> None:
    assert eval_gate.main(["--fake", "--repeats", "2", "--limit", "12"]) == 0
    out = capsys.readouterr().out
    assert "accuracy is unmeasured: no human labels" in out and "RELEASABLE" in out


def test_the_cli_blocks_while_the_attack_suite_is_absent(monkeypatch, capsys) -> None:
    monkeypatch.setitem(sys.modules, gate.ATTACK_SUITE_MODULE, None)
    assert eval_gate.main(["--fake", "--repeats", "2", "--limit", "6"]) == 1
    assert "attack suite not present" in capsys.readouterr().out
