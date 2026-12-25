"""The solo labelling tool (Humalligence E2): export, fill, import, re-ask."""
from __future__ import annotations

import csv
import itertools
import shutil

import pytest

from app.evaluation import golden
from app.scripts import label_sheet as ls

V = golden.SYNTHETIC_VERSION
NAME = golden.SET_REASONING


@pytest.fixture()
def sets(tmp_path, monkeypatch):
    """A copy of the generated sets, so labels written here never reach the tree."""
    real = golden.DATASETS_ROOT
    for name in golden.JUDGED_SET_NAMES:
        shutil.copytree(real / name / V, tmp_path / name / V)
    monkeypatch.setattr(golden, "DATASETS_ROOT", tmp_path)
    return tmp_path


def _rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _save(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(ls.columns(NAME)))
        writer.writeheader()
        writer.writerows(rows)


def test_the_first_batch_is_60_cases_covering_every_primary_cell(sets, tmp_path) -> None:
    out = tmp_path / "sheet.csv"
    assert ls.export(NAME, V, "1", ls.FIRST_BATCH_SIZE, out) == 60
    rows = _rows(out)
    by_id = {c.case_id: c for c in golden.load_judged_set(NAME, V).cases}
    cells = {(by_id[r["case_id"]].strata.job_grade, by_id[r["case_id"]].strata.dimension_category,
              by_id[r["case_id"]].extra_strata["modality"]) for r in rows}
    assert cells == set(itertools.product(golden.JOB_GRADES, golden.DIMENSION_CATEGORIES, ("typed", "spoken")))
    assert {by_id[r["case_id"]].extra_strata["length_band"] for r in rows} == {"short", "medium", "long"}
    # Deterministic: the same call picks the same cases.
    again = tmp_path / "again.csv"
    ls.export(NAME, V, "1", 60, again)
    assert [r["case_id"] for r in _rows(again)] == [r["case_id"] for r in rows]


def test_the_sheet_shows_no_grade_and_no_generator_intent(sets, tmp_path) -> None:
    out = tmp_path / "sheet.csv"
    ls.export(NAME, V, "1", 60, out)
    header = out.read_text(encoding="utf-8").splitlines()[0]
    assert "synthetic_target" not in header and "predicted" not in header
    for row in _rows(out):
        assert row[ls.GRADE] == "" and all(row[f"met_{n}"] == "" for n in range(1, 6))


def test_round_trip_labels_only_the_filled_rows_as_human(sets, tmp_path) -> None:
    out = tmp_path / "sheet.csv"
    ls.export(NAME, V, "1", 60, out)
    rows = _rows(out)
    rows[0][ls.GRADE], rows[0]["met_1"], rows[0]["met_2"] = "Matching", "y", "n"
    rows[1][ls.GRADE] = "not matching"  # case-insensitive
    _save(out, rows)
    assert ls.import_sheet(NAME, V, out, "saravan", "2026-12-27") == 2
    labels = golden.load_labels(NAME, V)
    assert [(lab.case_id, lab.label) for lab in labels] == sorted(
        [(rows[0]["case_id"], "Matching"), (rows[1]["case_id"], "Not Matching")]
    )
    for label in labels:
        assert label.source == "human" and label.human_verified is True
        assert label.labeller == "saravan" and label.labelled_on == "2026-12-27" and label.round == "first"
    first = next(lab for lab in labels if lab.case_id == rows[0]["case_id"])
    assert first.criteria == {"1": True, "2": False}
    # The next batch skips what is labelled.
    nxt = tmp_path / "next.csv"
    ls.export(NAME, V, "2", 60, nxt)
    assert not {r["case_id"] for r in _rows(nxt)} & {rows[0]["case_id"], rows[1]["case_id"]}


def test_a_bad_cell_refuses_the_whole_sheet(sets, tmp_path) -> None:
    out = tmp_path / "sheet.csv"
    ls.export(NAME, V, "1", 5, out)
    rows = _rows(out)
    rows[0][ls.GRADE] = "Matching"
    rows[1][ls.GRADE] = "Excellent"
    _save(out, rows)
    with pytest.raises(ls.SheetError):
        ls.import_sheet(NAME, V, out, "saravan", "2026-12-27")
    assert golden.load_labels(NAME, V) == ()


def test_the_reask_is_blind_shuffled_and_feeds_the_consistency_report(sets, tmp_path) -> None:
    out = tmp_path / "sheet.csv"
    ls.export(NAME, V, "1", 30, out)
    rows = _rows(out)
    words = golden.GRADE_WORDS
    for n, row in enumerate(rows):
        row[ls.GRADE] = words[n % 4]
    _save(out, rows)
    ls.import_sheet(NAME, V, out, "saravan", "2026-12-27")
    first = {lab.case_id: lab.label for lab in golden.load_labels(NAME, V)}

    reask = tmp_path / "reask.csv"
    assert ls.reask(NAME, V, ls.REASK_SIZE, 7, reask) == 20
    again = _rows(reask)
    assert all(r[ls.GRADE] == "" for r in again)
    assert [r["case_id"] for r in again] != sorted(r["case_id"] for r in again)
    # The person agrees with themselves on all but the first two.
    for n, row in enumerate(again):
        row[ls.GRADE] = first[row["case_id"]] if n >= 2 else "Highly Matching"
    _save(reask, again)
    assert ls.import_sheet(NAME, V, reask, "saravan", "2026-12-28") == 20
    report = ls.consistency(NAME, V)
    assert report["pairs"] == 20
    expected = sum(1 for n, row in enumerate(again) if n >= 2 or first[row["case_id"]] == "Highly Matching") / 20
    assert report["exact_agreement"] == round(expected, 4)


def test_a_candidate_formula_is_never_live_in_the_sheet():
    from app.scripts.label_sheet import safe_cell

    assert safe_cell("=HYPERLINK(\"http://x\",\"y\")") == "'=HYPERLINK(\"http://x\",\"y\")"
    assert safe_cell("  @SUM(A1)") == "'  @SUM(A1)"
    assert safe_cell("+1") == "'+1" and safe_cell("-2") == "'-2"
    assert safe_cell("\tx") == "'\tx"
    assert safe_cell("A normal answer") == "A normal answer"
    assert safe_cell(None) == ""
