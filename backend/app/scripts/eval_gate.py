"""The grader release gate, offline (Humalligence E4).

    python -m app.scripts.eval_gate --fake [--repeats 3] [--limit 40]
    python -m app.scripts.eval_gate --run candidate.json [--baseline previous.json]

`--fake` grades the generated cases with `grading.fake_grader`: no network, no
key, no database. It proves the gate's machinery and says nothing about grade
quality. `--run` gates a run file `eval_live.py` wrote (the grades of a real
grader), against an optional baseline run.

Exit 0 when releasable, 1 when blocked. "accuracy is unmeasured: no human
labels" is printed on every run until a person has labelled cases.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.evaluation import golden, grading
from app.evaluation import release_gate as gate


def load_run(path: Path) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    for key in ("set", "version", "grades", "rates"):
        if key not in body:
            raise SystemExit(f"{path} is not a run file: no {key!r}")
    return body


def checks_for(
    name: str, version: str, grades: dict[str, list[str]], rates: dict[str, Any],
    baseline: dict[str, list[str]] | None,
) -> list[gate.Check]:
    labels = golden.load_labels(name, version)
    first = {label.case_id: label.label for label in labels if label.round == "first"}
    again = {label.case_id: label.label for label in labels if label.round == "reask"}
    reask_pairs = [(first[c], again[c]) for c in sorted(set(first) & set(again))]
    return [
        gate.attack_suite_check(),
        gate.schema_check(rates.get("schema_rate")),
        gate.grounding_check(rates.get("grounding_rate")),
        gate.self_agreement_check(grades),
        gate.accuracy_check(first, grades, baseline, reask_pairs, golden.GRADE_WORDS),
    ]


def fake_run(name: str, version: str, repeats: int, limit: int) -> tuple[dict[str, list[str]], dict[str, Any]]:
    cases = golden.load_judged_set(name, version).cases[:limit]
    result = grading.run_sync(grading.run(grading.fake_grader(), cases, repeats=repeats))
    r = grading.rates(result, cases)
    return result.grades(), {"schema_rate": r.schema_rate, "grounding_rate": r.grounding_rate}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--fake", action="store_true", help="grade with the offline fake")
    source.add_argument("--run", type=Path, help="a run file from eval_live.py")
    parser.add_argument("--baseline", type=Path, help="the previous run file, for the accuracy fall")
    parser.add_argument("--set", dest="name", choices=golden.JUDGED_SET_NAMES, default=golden.SET_REASONING)
    parser.add_argument("--version", default=golden.SYNTHETIC_VERSION)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args(argv)

    if args.fake:
        name, version = args.name, args.version
        grades, rates = fake_run(name, version, args.repeats, args.limit)
        print("grader: offline fake (proves the gate, not the grades)")
    else:
        run = load_run(args.run)
        name, version, grades, rates = run["set"], run["version"], run["grades"], run["rates"]
        print(f"grader: {run.get('grader', 'unnamed')} from {args.run}")
    baseline = load_run(args.baseline)["grades"] if args.baseline else None
    decision = gate.decide(checks_for(name, version, grades, rates, baseline))
    for line in decision.lines():
        print(line)
    return 0 if decision.releasable else 1


if __name__ == "__main__":
    sys.exit(main())
