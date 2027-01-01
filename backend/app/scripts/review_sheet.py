"""The weekly review sheet: disagreements and uncertain grades to label (Humalligence F2).

    python -m app.scripts.review_sheet export --days 7 --out week.csv
    python -m app.scripts.review_sheet import --sheet week.csv --labeller saravan

WHICH ANSWERS
-------------
Interview answers from the window that a person should look at:
  * a reviewer disagreed with the grade on that application (a Team Review
    divergence in `calibration_records`);
  * the grade is uncertain: not assessed, held for review (`needs_review`), or
    repeated grades spread across bands (`ai_evaluation_json.grading.spread`,
    H-04, written by `miti.items._grading`).

ANONYMISED BEFORE IT IS WRITTEN ANYWHERE
-----------------------------------------
The question and the answer pass through Yukti's scrub (`yukti.anonymise`):
the candidate's name and its parts, every employer and college the parser
found, emails, phones and profile links. Only the scrubbed text reaches the
sheet, the pending file beside it, and the dataset.

The sheet is the E2 sheet (`label_sheet.py`): no model grade on it. The
case's payload keeps what grading made of the answer (`grading_record`) for
`miti.abstention` to calibrate against the person's label. `export`
writes `<sheet>.cases.json` beside it; `import` moves ONLY the rows a person
graded into `datasets/reasoning/<REVIEW_VERSION>/cases.json` as
`production_sample` cases and writes their human labels through
`label_sheet.import_sheet`. Read only on the database, through `platform_read`.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import datetime as dt
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from sqlalchemy import text

from app.evaluation import golden
from app.scripts import label_sheet
from app.services.yukti import anonymise as scrub

NAME = golden.SET_REASONING
#: The folder the labelled production answers accumulate in.
REVIEW_VERSION = "2026.Q4.review"

SQL = """
WITH flagged AS (
    SELECT a.id, a.answer_json, a.ai_evaluation_json, a.question_id, a.conversation_id,
           EXISTS (
               SELECT 1 FROM calibration_records cr
               JOIN evaluations e ON e.id = cr.evaluation_id
               JOIN assessment_conversations c2 ON c2.job_candidate_link_id = e.link_id
               WHERE cr.source = 'team_review_divergence' AND c2.id = a.conversation_id
           ) AS reviewer_disagreed
    FROM assessment_answers a
    WHERE a.question_type = 'interview' AND a.ai_evaluation_json IS NOT NULL AND a.submitted_at >= :since
)
SELECT f.id::text AS answer_id, f.answer_json, f.ai_evaluation_json, f.reviewer_disagreed,
       q.prompt, q.rubric_json, comp.category AS bucket, conv.grade AS level,
       cand.full_name, p.parsed_fields_json
FROM flagged f
JOIN candidate_questions q ON q.id = f.question_id
JOIN job_competencies comp ON comp.id = q.competency_id
JOIN assessment_conversations conv ON conv.id = f.conversation_id
JOIN job_candidate_links l ON l.id = conv.job_candidate_link_id
JOIN candidates cand ON cand.id = l.candidate_id
LEFT JOIN profiles p ON p.id = l.profile_id
WHERE f.reviewer_disagreed
   OR f.ai_evaluation_json->>'grade_word' IS NULL
   OR f.answer_json->>'needs_review' IS NOT NULL
   OR (jsonb_typeof(f.ai_evaluation_json->'grading'->'spread') = 'number'
       AND (f.ai_evaluation_json->'grading'->>'spread')::float > 0)
ORDER BY f.id
"""


def why_flagged(row: Mapping[str, Any]) -> str:
    evaluation = row.get("ai_evaluation_json") or {}
    reasons = []
    if row.get("reviewer_disagreed"):
        reasons.append("reviewer disagreed")
    if not evaluation.get("grade_word"):
        reasons.append("not assessed")
    if (row.get("answer_json") or {}).get("needs_review"):
        reasons.append("held for review")
    spread = (evaluation.get("grading") or {}).get("spread")
    if isinstance(spread, (int, float)) and spread > 0:
        reasons.append("repeated grades disagreed")
    return ", ".join(reasons)


def grading_record(evaluation: Mapping[str, Any]) -> dict[str, Any]:
    """What grading made of the answer, for `miti.abstention`: the settled
    grade word (`model_band`, `ai_evaluation_json.grade_word`) and the spread
    of the repeated grades in bands (`grading_spread`,
    `ai_evaluation_json.grading.spread`, `miti.items._grading`). INTERNAL: it
    rides in the dataset case's payload and never on the sheet, which shows
    no model grade (`label_sheet.sheet_row` reads none of these keys). A key
    with nothing stored is left out, never filled."""
    out: dict[str, Any] = {}
    if evaluation.get("grade_word") in golden.GRADE_WORDS:
        out["model_band"] = evaluation["grade_word"]
    spread = (evaluation.get("grading") or {}).get("spread")
    if isinstance(spread, int) and not isinstance(spread, bool):
        out["grading_spread"] = spread
    return out


def case_from_row(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """One flagged answer as an anonymised case, or None when it cannot be
    placed on the strata (the count of those is reported, never hidden)."""
    level, bucket = str(row.get("level") or ""), str(row.get("bucket") or "")
    if level not in golden.JOB_GRADES or bucket not in golden.DIMENSION_CATEGORIES:
        return None
    names = scrub.name_tokens(row.get("full_name"))
    orgs = scrub.organisations_from(row.get("parsed_fields_json") or {})

    def clean(value: Any) -> str:
        return scrub.anonymise(str(value or ""), identities=names, organisations=orgs).strip()

    answer = dict(row.get("answer_json") or {})
    rubric = dict(row.get("rubric_json") or {})
    said = " ".join(filter(None, (clean(answer.get("main")), clean(answer.get("extra")))))
    words = len(said.split())
    extra: dict[str, str] = {"length_band": "short" if words < 40 else "medium" if words < 120 else "long"}
    # Only an answer given before 2027-01-01 says how it was made.
    if answer.get("input") in ("typed", "voice"):
        extra["modality"] = "spoken" if answer["input"] == "voice" else "typed"
    return {
        "case_id": f"rev-{row['answer_id']}",
        "provenance": "production_sample",
        "source": golden.SOURCE_HUMAN,
        "human_verified": False,
        "expected_label": "",
        "strata": {"job_grade": level, "dimension_category": bucket, "evidence_tier": "E4"},
        "extra_strata": extra,
        "payload": {
            "question": clean(row.get("prompt")),
            "rubric": {
                "what_good_looks_like": clean(rubric.get("what_good_looks_like")),
                "criteria": [clean(c) for c in rubric.get("criteria") or []],
                "bands": {grade: clean((rubric.get("bands") or {}).get(grade)) for grade in golden.GRADE_WORDS},
            },
            "answer": clean(answer.get("main")),
            "extra_turn_answer": clean(answer.get("extra")),
            **grading_record(row.get("ai_evaluation_json") or {}),
        },
        "notes": f"Flagged: {why_flagged(row)}.",
    }


def pending_path(sheet: Path) -> Path:
    return sheet.with_name(sheet.name + ".cases.json")


def export_rows(rows: Sequence[Mapping[str, Any]], sheet: Path, batch: str) -> tuple[int, int]:
    """Write the sheet and its pending cases. Returns (written, unplaceable)."""
    placed = [c for c in (case_from_row(row) for row in rows) if c is not None]
    existing = _dataset_ids()
    cases = [c for c in placed if c["case_id"] not in existing]
    tag = f"{NAME}/{REVIEW_VERSION}/first/{batch}"
    with sheet.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(label_sheet.columns(NAME)))
        writer.writeheader()
        for case in cases:
            writer.writerow(label_sheet.sheet_row(NAME, tag, golden.judged_case(case)))
    pending_path(sheet).write_text(json.dumps({"cases": cases}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(cases), len(rows) - len(placed)


def _cases_file() -> Path:
    return golden.set_path(NAME, REVIEW_VERSION) / "cases.json"


def _dataset_ids() -> set[str]:
    path = _cases_file()
    if not path.exists():
        return set()
    return {str(c["case_id"]) for c in json.loads(path.read_text(encoding="utf-8")).get("cases", [])}


def import_rows(sheet: Path, labeller: str, labelled_on: str) -> int:
    """Move the graded rows' cases into the dataset, then write their labels.
    A refused sheet leaves the dataset exactly as it was."""
    pending = {c["case_id"]: c for c in json.loads(pending_path(sheet).read_text(encoding="utf-8"))["cases"]}
    with sheet.open(encoding="utf-8-sig", newline="") as handle:
        graded = [row["case_id"] for row in csv.DictReader(handle) if (row.get(label_sheet.GRADE) or "").strip()]
    unknown = [case_id for case_id in graded if case_id not in pending]
    if unknown:
        raise label_sheet.SheetError(f"rows not in this sheet's pending cases: {', '.join(unknown)}")
    path = _cases_file()
    before = path.read_text(encoding="utf-8") if path.exists() else None
    body: dict[str, Any] = json.loads(before) if before else {
        "set": NAME, "version": REVIEW_VERSION, "artefact": "cases", "judge_free": False,
        "question": "did the grader place this answer in the right band (production answers a person labelled)",
        "cases": [],
    }
    have = {c["case_id"] for c in body["cases"]}
    body["cases"] += [pending[case_id] for case_id in graded if case_id not in have]
    body["cases"].sort(key=lambda c: c["case_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    try:
        return label_sheet.import_sheet(NAME, REVIEW_VERSION, sheet, labeller, labelled_on)
    except label_sheet.SheetError:
        if before is None:
            path.unlink()
        else:
            path.write_text(before, encoding="utf-8", newline="\n")
        raise


async def load(session: Any, since: dt.datetime) -> list[dict[str, Any]]:
    return [dict(r._mapping) for r in (await session.execute(text(SQL), {"since": since})).all()]


async def _export(args: argparse.Namespace) -> int:
    from app.scripts.platform_read import platform_read

    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.days)
    async with platform_read("review_sheet", "weekly disagreements and uncertain grades, anonymised for labelling") as session:
        rows = await load(session, since)
    written, unplaced = export_rows(rows, args.out, args.batch)
    print(f"exported {written} anonymised cases to {args.out}; {unplaced} could not be placed on the strata")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export")
    export.add_argument("--days", type=int, default=7)
    export.add_argument("--batch", default=dt.date.today().isoformat())
    export.add_argument("--out", type=Path, required=True)
    imp = sub.add_parser("import")
    imp.add_argument("--sheet", type=Path, required=True)
    imp.add_argument("--labeller", required=True)
    imp.add_argument("--date", default=dt.date.today().isoformat())
    args = parser.parse_args(argv)
    if args.command == "export":
        return asyncio.run(_export(args))
    try:
        print(f"wrote {import_rows(args.sheet, args.labeller, args.date)} human labels")
    except label_sheet.SheetError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
