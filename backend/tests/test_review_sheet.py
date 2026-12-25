"""The weekly review sheet (Humalligence F2): flagged answers become an
anonymised E2 sheet, and only graded rows enter the dataset as human labels."""
from __future__ import annotations

import csv
import datetime as dt
import json

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.evaluation import golden
from app.scripts import label_sheet
from app.scripts import review_sheet as rs
from tests import skills_fixtures as fx

RUBRIC = {
    "what_good_looks_like": "A concrete account.",
    "criteria": ["Names a real instance.", "States the outcome."],
    "bands": {g: f"{g} band." for g in golden.GRADE_WORDS},
}


def _row(answer_id: str, **changes):
    row = {
        "answer_id": answer_id,
        "answer_json": {"main": "At Example Freight Ltd I, Avel Synthfield, cut costs. Mail avel@corp.example or +91 98765 43210.",
                        "input": "voice"},
        "ai_evaluation_json": {"grade_word": None, "reason": None},
        "reviewer_disagreed": False,
        "prompt": "Tell me about cost work, Avel.",
        "rubric_json": RUBRIC,
        "bucket": "must_have",
        "level": "managerial",
        "full_name": "Avel Synthfield",
        "parsed_fields_json": {"employment_history": [{"company": "Example Freight Ltd"}]},
    }
    row.update(changes)
    return row


@pytest.fixture()
def tree(tmp_path, monkeypatch):
    monkeypatch.setattr(golden, "DATASETS_ROOT", tmp_path / "datasets")
    return tmp_path


def test_a_flagged_answer_is_anonymised_before_it_is_written(tree) -> None:
    case = rs.case_from_row(_row("a1"))
    assert case is not None
    blob = json.dumps(case)
    for leaked in ("Avel", "Synthfield", "Example Freight", "avel@corp.example", "98765"):
        assert leaked not in blob, leaked
    assert case["extra_strata"] == {"length_band": "short", "modality": "spoken"}
    assert case["notes"] == "Flagged: not assessed."
    assert rs.case_from_row(_row("a2", level="intern")) is None


def test_round_trip_moves_only_graded_rows_into_the_dataset(tree) -> None:
    sheet = tree / "week.csv"
    rows = [_row("a1"), _row("a2", reviewer_disagreed=True, ai_evaluation_json={"grade_word": "Matching"}),
            _row("a3", level="intern")]
    assert rs.export_rows(rows, sheet, "2026-12-27") == (2, 1)
    with sheet.open(encoding="utf-8", newline="") as handle:
        filled = list(csv.DictReader(handle))
    assert all("Matching" not in (r.get(label_sheet.GRADE) or "") for r in filled)  # no model grade shown
    filled[0][label_sheet.GRADE] = "Partly Matching"
    with sheet.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(label_sheet.columns(rs.NAME)))
        writer.writeheader()
        writer.writerows(filled)
    assert rs.import_rows(sheet, "saravan", "2026-12-28") == 1
    judged = golden.load_judged_set(rs.NAME, rs.REVIEW_VERSION)
    assert [c.case_id for c in judged.cases] == ["rev-a1"]
    assert judged.cases[0].provenance == "production_sample"
    (label,) = golden.load_labels(rs.NAME, rs.REVIEW_VERSION)
    assert (label.case_id, label.label, label.source, label.human_verified, label.labeller) == (
        "rev-a1", "Partly Matching", "human", True, "saravan")
    # The next export skips what is already in the dataset.
    assert rs.export_rows(rows, tree / "next.csv", "2026-12-29") == (1, 1)


def test_a_refused_sheet_leaves_the_dataset_unchanged(tree) -> None:
    sheet = tree / "week.csv"
    rs.export_rows([_row("a1")], sheet, "b")
    with sheet.open(encoding="utf-8", newline="") as handle:
        filled = list(csv.DictReader(handle))
    filled[0][label_sheet.GRADE] = "Superb"
    with sheet.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(label_sheet.columns(rs.NAME)))
        writer.writeheader()
        writer.writerows(filled)
    with pytest.raises(label_sheet.SheetError):
        rs.import_rows(sheet, "saravan", "2026-12-28")
    assert not (golden.set_path(rs.NAME, rs.REVIEW_VERSION) / "cases.json").exists()


async def test_the_sql_runs_on_postgres() -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            async with superadmin_scope(session):
                rows = await rs.load(session, dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7))
    assert isinstance(rows, list)


def test_a_spread_stored_under_grading_flags_the_answer() -> None:
    """`miti.items._grading` stores `ai_evaluation_json.grading.spread`."""
    row = _row("a9", ai_evaluation_json={"grade_word": "Matching", "grading": {"spread": 1}})
    assert rs.why_flagged(row) == "repeated grades disagreed"
    assert rs.why_flagged(_row("a8", ai_evaluation_json={"grade_word": "Matching", "spread": 1})) == ""
    assert "'grading'->'spread'" in rs.SQL


def test_the_grading_record_reaches_the_dataset_payload_and_never_the_sheet(tree) -> None:
    """`miti.abstention` reads `payload.model_band` (the settled grade word,
    `ai_evaluation_json.grade_word`) and `payload.grading_spread`
    (`ai_evaluation_json.grading.spread`) from each labelled case. Internal:
    the labelling sheet shows no model grade."""
    sheet = tree / "week.csv"
    graded = {"grade_word": "Highly Matching", "reason": "r", "grading": {"models": ["m1", "m2"], "spread": 2}}
    rows = [_row("g1", ai_evaluation_json=graded), _row("g2")]  # g2: not assessed, no grading record
    rs.export_rows(rows, sheet, "b")
    header = sheet.read_text(encoding="utf-8").splitlines()[0]
    assert "model_band" not in header and "grading_spread" not in header
    with sheet.open(encoding="utf-8", newline="") as handle:
        filled = list(csv.DictReader(handle))
    # The rubric's band TEXTS name the grade words; no cell is the model's grade.
    assert not [v for row in filled for v in row.values() if v in ("Highly Matching", "2")]
    for row in filled:
        row[label_sheet.GRADE] = "Matching"
    with sheet.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(label_sheet.columns(rs.NAME)))
        writer.writeheader()
        writer.writerows(filled)
    assert rs.import_rows(sheet, "saravan", "2026-12-28") == 2
    by_id = {c.case_id: c for c in golden.load_judged_set(rs.NAME, rs.REVIEW_VERSION).cases}
    assert by_id["rev-g1"].payload["model_band"] == "Highly Matching"
    assert by_id["rev-g1"].payload["grading_spread"] == 2
    assert "model_band" not in by_id["rev-g2"].payload and "grading_spread" not in by_id["rev-g2"].payload
