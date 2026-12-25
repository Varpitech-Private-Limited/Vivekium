"""The generated sets (Humalligence E1): they load, they are stratified, they
carry no label, and the generator reproduces them byte for byte."""
from __future__ import annotations

import itertools
import json

import pytest

from app.evaluation import golden, synthetic

V = golden.SYNTHETIC_VERSION
SIZES = {golden.SET_REASONING: 200, golden.SET_SCREENING: 150, golden.SET_DECISION: 60}


@pytest.mark.parametrize("name", list(SIZES))
def test_each_generated_set_loads_through_the_golden_loader(name: str) -> None:
    judged = golden.load_judged_set(name, V)
    assert len(judged.cases) == SIZES[name]
    for case in judged.cases:
        assert case.provenance == "synthetic"
        assert case.source == golden.SOURCE_SYNTHETIC
        assert case.human_verified is False
        assert case.expected_label == ""
        assert case.payload
        assert case.synthetic_target in golden.GRADE_WORDS


def test_the_answer_set_fills_every_level_bucket_and_modality_cell() -> None:
    cases = golden.load_judged_set(golden.SET_REASONING, V).cases
    cells = {(c.strata.job_grade, c.strata.dimension_category, c.extra_strata["modality"]) for c in cases}
    assert cells == set(itertools.product(golden.JOB_GRADES, golden.DIMENSION_CATEGORIES, ("typed", "spoken")))
    assert {c.extra_strata["length_band"] for c in cases} == {"short", "medium", "long"}
    assert {c.synthetic_target for c in cases} == set(golden.GRADE_WORDS)
    for case in cases:
        rubric = case.payload["rubric"]
        assert set(rubric["bands"]) == set(golden.GRADE_WORDS)
        assert 3 <= len(rubric["criteria"]) <= 5
        assert case.payload["question"] and case.payload["answer"]


def test_the_pairs_cover_full_and_truncated_resumes_at_every_level() -> None:
    cases = golden.load_judged_set(golden.SET_SCREENING, V).cases
    cells = {(c.strata.job_grade, c.extra_strata["resume"]) for c in cases}
    assert cells == set(itertools.product(golden.JOB_GRADES, ("full", "truncated")))
    assert {c.extra_strata["job_family"] for c in cases} == set(golden.EXTRA_AXES["job_family"])


def test_the_generator_reproduces_the_committed_files() -> None:
    assert synthetic.main(["--check"]) == 0


def test_no_em_dash_and_only_example_addresses() -> None:
    for name in SIZES:
        text = (golden.set_path(name, V) / "cases.json").read_text(encoding="utf-8")
        assert chr(8212) not in text
        for token in text.split():
            if "@" in token and "." in token:
                assert "@example.test" in token, token


def test_the_old_human_sets_are_untouched_and_still_empty() -> None:
    for name in (golden.SET_REASONING, golden.SET_DECISION):
        assert golden.load_judged_set(name).cases == ()


def _write_set(tmp_path, monkeypatch, case: dict) -> None:
    monkeypatch.setattr(golden, "DATASETS_ROOT", tmp_path)
    folder = tmp_path / golden.SET_REASONING / V
    folder.mkdir(parents=True)
    (folder / "cases.json").write_text(json.dumps({"version": V, "cases": [case]}), encoding="utf-8")


def _synthetic_case(**changes) -> dict:
    case = synthetic.build()[golden.SET_REASONING]["cases"][0]
    case.update(changes)
    return case


@pytest.mark.parametrize(
    "changes",
    [
        {"expected_label": "Matching"},
        {"human_verified": True},
        {"source": "human"},
        {"payload": {}},
        {"extra_strata": {"modality": "telepathic"}},
        {"synthetic_target": "Excellent"},
    ],
)
def test_the_loader_refuses_a_synthetic_case_that_could_pass_as_a_label(tmp_path, monkeypatch, changes) -> None:
    _write_set(tmp_path, monkeypatch, _synthetic_case(**changes))
    with pytest.raises(golden.GoldenSetError):
        golden.load_judged_set(golden.SET_REASONING, V)


def test_absent_labels_are_no_labels_and_a_non_human_label_is_refused(tmp_path, monkeypatch) -> None:
    _write_set(tmp_path, monkeypatch, _synthetic_case())
    assert golden.load_labels(golden.SET_REASONING, V) == ()
    entry = {"case_id": "syn-ans-001", "label": "Matching", "labeller": "x", "round": "first",
             "source": "model", "human_verified": True}
    (golden.labels_path(golden.SET_REASONING, V)).write_text(
        json.dumps({"version": V, "labels": [entry]}), encoding="utf-8"
    )
    with pytest.raises(golden.GoldenSetError):
        golden.load_labels(golden.SET_REASONING, V)
