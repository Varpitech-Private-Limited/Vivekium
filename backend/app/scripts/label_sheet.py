"""The solo labelling tool (Humalligence E2): a plain CSV sheet out, labels in.

    python -m app.scripts.label_sheet export --set reasoning --batch 1 --out sheet.csv
    python -m app.scripts.label_sheet import --set reasoning --sheet filled.csv --labeller saravan
    python -m app.scripts.label_sheet reask --set reasoning --count 20 --out reask.csv
    python -m app.scripts.label_sheet consistency --set reasoning

WHAT THE SHEET SHOWS, AND WHAT IT NEVER SHOWS
----------------------------------------------
It shows the case: the question, the rubric (what good looks like, the
criteria, the four bands) and the answer; or the job and the resume. It NEVER
shows a model's grade, nor the generator's `synthetic_target`: a label written
next to a suggestion measures how often the person agreed with the suggestion.

A LABEL IS WRITTEN ONLY FROM A FILLED ROW
------------------------------------------
`import` writes `source: human`, `human_verified: true`, the labeller and the
date for exactly the rows whose GRADE cell a person filled, and for no other
row. Nothing in this tool reads a model output. An empty row stays unlabelled.

THE BLIND RE-ASK
----------------
`reask` re-exports labelled cases, shuffled, with no prior label shown, as round
`reask`. `consistency` compares the two rounds: the person's agreement with
themselves is the noise floor the release gate reads (E4).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import random
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.evaluation import golden
from app.evaluation import metrics as m

MAX_CRITERIA = 5
GRADE = "GRADE"
FIRST_BATCH_SIZE = 60
REASK_SIZE = 20

BASE_COLUMNS = ("sheet", "case_id", "level", "bucket", "strata")
CONTENT_COLUMNS: dict[str, tuple[str, ...]] = {
    golden.SET_REASONING: (
        "job_title", "skill", "question", "what_good_looks_like",
        *(f"criterion_{n}" for n in range(1, MAX_CRITERIA + 1)),
        "band_highly_matching", "band_matching", "band_partly_matching", "band_not_matching",
        "answer", "extra_turn_answer",
    ),
    golden.SET_SCREENING: ("job", "resume_text"),
    golden.SET_DECISION: ("job", "resume_text", "answers", "join_stay"),
}
LABEL_COLUMNS = (GRADE, *(f"met_{n}" for n in range(1, MAX_CRITERIA + 1)), "disposition", "notes")

_YES = {"y", "yes", "1", "met", "true"}
_NO = {"n", "no", "0", "not met", "false"}


class SheetError(ValueError):
    """A sheet that cannot be imported, with every problem named."""


def columns(name: str) -> tuple[str, ...]:
    return (*BASE_COLUMNS, *CONTENT_COLUMNS[name], *LABEL_COLUMNS)


def _job_text(job: dict[str, Any]) -> str:
    parts = [f"{job.get('title', '')} ({job.get('level', '')})"]
    for key in ("must_have", "nice_to_have", "behavioural"):
        if job.get(key):
            parts.append(f"{key.replace('_', ' ')}: {', '.join(job[key])}")
    if job.get("role_summary"):
        parts.append(str(job["role_summary"]))
    return "; ".join(parts)


def _content(name: str, case: golden.JudgedCase) -> dict[str, str]:
    p = case.payload
    if name == golden.SET_REASONING:
        rubric = p.get("rubric") or {}
        criteria = list(rubric.get("criteria") or [])[:MAX_CRITERIA]
        bands = rubric.get("bands") or {}
        row = {
            "job_title": p.get("job_title", ""), "skill": p.get("skill", ""),
            "question": p.get("question", ""),
            "what_good_looks_like": rubric.get("what_good_looks_like", ""),
            "band_highly_matching": bands.get("Highly Matching", ""),
            "band_matching": bands.get("Matching", ""),
            "band_partly_matching": bands.get("Partly Matching", ""),
            "band_not_matching": bands.get("Not Matching", ""),
            "answer": p.get("answer", ""), "extra_turn_answer": p.get("extra_turn_answer", ""),
        }
        for n in range(MAX_CRITERIA):
            row[f"criterion_{n + 1}"] = criteria[n] if n < len(criteria) else ""
        return row
    row = {"job": _job_text(p.get("job") or {}), "resume_text": p.get("resume_text", "")}
    if name == golden.SET_DECISION:
        row["answers"] = "; ".join(f"{a['skill']}: {a['grade_word']}" for a in p.get("answers") or [])
        row["join_stay"] = "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in (p.get("join_stay") or {}).items())
    return row


_FORMULA_LEADS = ("=", "+", "-", "@")
_CONTROL_LEADS = ("\t", "\r", "\n")


def safe_cell(value: object) -> str:
    """A cell a spreadsheet will never run as a formula (CSV injection).

    Answer and resume text is the candidate's own. A leading `=`, `+`, `-` or
    `@` (after spaces) or a control character makes a spreadsheet evaluate it,
    so such a cell gets a leading apostrophe. Import never reads content back.
    """
    text = str(value or "")
    if text[:1] in _CONTROL_LEADS or text.lstrip()[:1] in _FORMULA_LEADS:
        return "'" + text
    return text


def sheet_row(name: str, sheet: str, case: golden.JudgedCase) -> dict[str, str]:
    # Deliberately absent: case.synthetic_target and any grade a model gave.
    return {
        "sheet": sheet, "case_id": case.case_id, "level": case.strata.job_grade,
        "bucket": case.strata.dimension_category,
        "strata": ", ".join(f"{k}={v}" for k, v in sorted(case.extra_strata.items())),
        **{key: safe_cell(value) for key, value in _content(name, case).items()},
        **{column: "" for column in LABEL_COLUMNS},
    }


def _cell(case: golden.JudgedCase) -> tuple[str, ...]:
    """The primary stratum: level, bucket and typed or spoken (or full or truncated)."""
    extra = tuple(case.extra_strata[k] for k in ("modality", "resume") if k in case.extra_strata)
    return (case.strata.job_grade, case.strata.dimension_category, *extra)


def _round_robin(queues: list[list[golden.JudgedCase]], count: int) -> list[golden.JudgedCase]:
    chosen: list[golden.JudgedCase] = []
    while len(chosen) < count and any(queues):
        for queue in queues:
            if queue and len(chosen) < count:
                chosen.append(queue.pop(0))
    return chosen


def select_batch(cases: Sequence[golden.JudgedCase], count: int, exclude: set[str]) -> list[golden.JudgedCase]:
    """Deterministic stratified pick. Round robin over the primary cells (level,
    bucket, modality), so every cell appears once before any appears twice;
    inside a cell, round robin over the length bands, lowest case id first."""
    cells: dict[tuple[str, ...], dict[str, list[golden.JudgedCase]]] = {}
    for case in sorted(cases, key=lambda c: c.case_id):
        if case.case_id not in exclude:
            bands = cells.setdefault(_cell(case), {})
            bands.setdefault(case.extra_strata.get("length_band", ""), []).append(case)
    queues = [
        _round_robin([bands[key] for key in sorted(bands)], sum(len(v) for v in bands.values()))
        for _, bands in sorted(cells.items())
    ]
    return _round_robin(queues, count)


def _write(path: Path, name: str, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns(name)))
        writer.writeheader()
        writer.writerows(rows)


def _labels_body(name: str, version: str) -> dict[str, Any]:
    path = golden.labels_path(name, version)
    if path.exists():
        body: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return body
    return {"set": name, "version": version, "artefact": "labels", "labels": []}


def export(name: str, version: str, batch: str, count: int, out: Path) -> int:
    cases = golden.load_judged_set(name, version).cases
    done = {label.case_id for label in golden.load_labels(name, version) if label.round == "first"}
    chosen = select_batch(cases, count, done)
    sheet = f"{name}/{version}/first/{batch}"
    _write(out, name, [sheet_row(name, sheet, case) for case in chosen])
    return len(chosen)


def reask(name: str, version: str, count: int, seed: int, out: Path) -> int:
    labels = golden.load_labels(name, version)
    asked = {label.case_id for label in labels if label.round == "reask"}
    first = sorted({label.case_id for label in labels if label.round == "first"} - asked)
    if not first:
        raise SheetError("no first-round label to re-ask; label a batch first")
    rng = random.Random(seed)
    picked = rng.sample(first, min(count, len(first)))
    by_id = {case.case_id: case for case in golden.load_judged_set(name, version).cases}
    sheet = f"{name}/{version}/reask/seed{seed}"
    # Shuffled by `sample`; no prior label in any column.
    _write(out, name, [sheet_row(name, sheet, by_id[case_id]) for case_id in picked])
    return len(picked)


def _met(value: str, where: str, problems: list[str]) -> bool | None:
    text = value.strip().casefold()
    if not text:
        return None
    if text in _YES:
        return True
    if text in _NO:
        return False
    problems.append(f"{where}: {value!r} is not y or n")
    return None


def import_sheet(name: str, version: str, sheet_path: Path, labeller: str, labelled_on: str) -> int:
    """Write a label for every row a person filled. Returns the count written.
    Any problem anywhere refuses the whole sheet, so a half-read sheet never
    leaves half its labels behind."""
    if not labeller.strip():
        raise SheetError("--labeller is required: a label names the person who gave it")
    by_id = {case.case_id: case for case in golden.load_judged_set(name, version).cases}
    words = {word.casefold(): word for word in golden.GRADE_WORDS}
    body = _labels_body(name, version)
    existing = {(entry["case_id"], entry["round"]) for entry in body["labels"]}
    problems: list[str] = []
    new: list[dict[str, Any]] = []
    with sheet_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != columns(name):
            raise SheetError(f"the sheet's columns are not the {name} sheet's columns; export a fresh one")
        for number, row in enumerate(reader, start=2):
            where = f"row {number} ({row.get('case_id')})"
            grade = (row.get(GRADE) or "").strip()
            if not grade:
                continue  # not filled: stays unlabelled
            parts = (row.get("sheet") or "").split("/")
            if len(parts) != 4 or parts[0] != name or parts[1] != version or parts[2] not in golden.LABEL_ROUNDS:
                problems.append(f"{where}: sheet column {row.get('sheet')!r} is not a {name}/{version} sheet")
                continue
            round_, batch = parts[2], parts[3]
            case_id = row.get("case_id") or ""
            if case_id not in by_id:
                problems.append(f"{where}: no such case")
                continue
            if grade.casefold() not in words:
                problems.append(f"{where}: {grade!r} is not one of {', '.join(golden.GRADE_WORDS)}")
                continue
            if (case_id, round_) in existing:
                problems.append(f"{where}: already labelled in round {round_}")
                continue
            criteria = {
                str(n): met
                for n in range(1, MAX_CRITERIA + 1)
                if (met := _met(row.get(f"met_{n}") or "", f"{where} met_{n}", problems)) is not None
            }
            entry: dict[str, Any] = {
                "case_id": case_id, "label": words[grade.casefold()], "criteria": criteria,
                "source": golden.SOURCE_HUMAN, "human_verified": True,
                "labeller": labeller.strip(), "labelled_on": labelled_on,
                "round": round_, "batch": batch,
            }
            if (row.get("disposition") or "").strip():
                entry["disposition"] = row["disposition"].strip()
            existing.add((case_id, round_))
            new.append(entry)
    if problems:
        raise SheetError("the sheet was not imported:\n  " + "\n  ".join(problems))
    body["labels"] = sorted([*body["labels"], *new], key=lambda e: (e["round"], e["case_id"]))
    path = golden.labels_path(name, version)
    path.write_text(json.dumps(body, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return len(new)


def consistency(name: str, version: str) -> dict[str, Any]:
    """The person against themselves: first round against the blind re-ask."""
    labels = golden.load_labels(name, version)
    first = {label.case_id: label.label for label in labels if label.round == "first"}
    again = {label.case_id: label.label for label in labels if label.round == "reask"}
    pairs = [(first[case_id], again[case_id]) for case_id in sorted(set(first) & set(again))]
    report: dict[str, Any] = {"set": name, "version": version, "pairs": len(pairs)}
    for metric, fn in (
        ("exact_agreement", m.exact_agreement),
        ("adjacent_agreement", m.adjacent_agreement),
        ("quadratic_weighted_kappa", m.quadratic_weighted_kappa),
    ):
        try:
            report[metric] = round(fn(pairs, golden.GRADE_WORDS), 4)
        except m.InsufficientData as exc:
            report[metric] = {"status": "unavailable", "reason": exc.reason}
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("export", "import", "reask", "consistency"):
        p = sub.add_parser(command)
        p.add_argument("--set", dest="name", choices=golden.JUDGED_SET_NAMES, default=golden.SET_REASONING)
        p.add_argument("--version", default=golden.SYNTHETIC_VERSION)
    sub.choices["export"].add_argument("--batch", default="1")
    sub.choices["export"].add_argument("--count", type=int, default=FIRST_BATCH_SIZE)
    sub.choices["export"].add_argument("--out", type=Path, required=True)
    sub.choices["import"].add_argument("--sheet", type=Path, required=True)
    sub.choices["import"].add_argument("--labeller", required=True)
    sub.choices["import"].add_argument("--date", default=dt.date.today().isoformat())
    sub.choices["reask"].add_argument("--count", type=int, default=REASK_SIZE)
    sub.choices["reask"].add_argument("--seed", type=int, default=1)
    sub.choices["reask"].add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            print(f"exported {export(args.name, args.version, args.batch, args.count, args.out)} cases to {args.out}")
        elif args.command == "import":
            written = import_sheet(args.name, args.version, args.sheet, args.labeller, args.date)
            print(f"wrote {written} human labels")
        elif args.command == "reask":
            print(f"exported {reask(args.name, args.version, args.count, args.seed, args.out)} cases, blind, to {args.out}")
        else:
            print(json.dumps(consistency(args.name, args.version), indent=1))
    except SheetError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
