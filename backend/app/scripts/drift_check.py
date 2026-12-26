"""The drift check: a fixed synthetic set re-graded, against the stored run (Humalligence O4).

    python -m app.scripts.drift_check --check     # on demand
    python -m app.scripts.drift_check --record    # store a run as the new reference

Weekly it runs as `pickready.check_ai_drift` (`workers/tasks.py`), OFF until
`AI_DRIFT_CHECK_ENABLED` is set, because every case is a live model call.

The cases are `app/evaluation/drift/cases.json` (written by
`evaluation/synthetic.py`); the reference is `drift/stored_run.json`, written by
`--record` from a live run. Both are READ AS FILES: this module is reached by a
worker, and nothing a worker reaches may import `app.evaluation`
(`tests/test_judge_isolation.py`).

The grade is the product's: `miti.items` scores the answer against the rubric
through the router, and `rating.grade_for_percent` turns the score into a word.
Agreement is the share of cases graded the same word as the stored run. Below
`AI_DRIFT_AGREEMENT_THRESHOLD`, or when it cannot be measured, it logs

    ai.drift agreement=<value or unavailable> threshold=<threshold> ...

which the alarms match on the `ai.drift` prefix. A case the grader could not
grade counts as a disagreement: "not assessed" is never agreement.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import logging
import sys
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any

logger = logging.getLogger("app.scripts.drift_check")

DRIFT_DIR = Path(__file__).resolve().parents[1] / "evaluation" / "drift"
CASES_PATH = DRIFT_DIR / "cases.json"
STORED_PATH = DRIFT_DIR / "stored_run.json"

Grade = Callable[[Mapping[str, Any]], Awaitable[str | None]]


def load_cases(path: Path = CASES_PATH) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["cases"]
    if not cases:
        raise ValueError(f"{path} holds no drift cases")
    return cases


def load_stored(path: Path = STORED_PATH) -> dict[str, str | None] | None:
    if not path.exists():
        return None
    grades: dict[str, str | None] = json.loads(path.read_text(encoding="utf-8"))["grades"]
    return grades


async def product_grade(case: Mapping[str, Any], invoke: Any = None) -> str | None:
    """The product grader on one case: Miti's rubric judgement through the
    router, the score turned into a word. None when it could not grade."""
    from app.services import rating
    from app.services.miti import items

    if invoke is None:
        from app.services.miti import live

        invoke = live._item_invoke
    graded = await items._rubric_judgement(
        None, framing=str(case["question"]), rubric=dict(case["rubric"]), answer=str(case["answer"]), invoke=invoke,
    )
    # H-04: the settled grade of possibly several (`items.Graded`).
    return rating.grade_for_percent(graded.judged.score)


async def grade_all(cases: list[dict[str, Any]], grade: Grade) -> dict[str, str | None]:
    return {str(case["case_id"]): await grade(case) for case in cases}


def agreement(stored: Mapping[str, str | None], fresh: Mapping[str, str | None]) -> float | None:
    """Share of the stored cases graded the same word now. A None on either
    side is a disagreement. None when nothing is shared."""
    shared = [case for case in stored if case in fresh]
    if not shared:
        return None
    return sum(1 for c in shared if stored[c] is not None and stored[c] == fresh[c]) / len(shared)


async def check(threshold: float, grade: Grade = product_grade, cases_path: Path = CASES_PATH,
                stored_path: Path = STORED_PATH) -> dict[str, Any]:
    stored = load_stored(stored_path)
    if stored is None:
        logger.warning("ai.drift agreement=unavailable threshold=%s reason=no_stored_run", threshold)
        return {"status": "unavailable", "reason": "no stored run; record one with --record", "threshold": threshold}
    fresh = await grade_all(load_cases(cases_path), grade)
    value = agreement(stored, fresh)
    ungraded = sum(1 for g in fresh.values() if g is None)
    if value is None:
        logger.warning("ai.drift agreement=unavailable threshold=%s reason=no_shared_cases", threshold)
        return {"status": "unavailable", "reason": "the stored run shares no case with the drift set", "threshold": threshold}
    result = {"status": "measured", "agreement": round(value, 4), "threshold": threshold,
              "cases": len(fresh), "not_graded": ungraded}
    if value < threshold:
        logger.warning("ai.drift agreement=%.4f threshold=%s cases=%d not_graded=%d",
                       value, threshold, len(fresh), ungraded)
        result["status"] = "drifted"
    else:
        logger.info("drift.check agreement=%.4f threshold=%s cases=%d", value, threshold, len(fresh))
    return result


async def record(grade: Grade = product_grade, cases_path: Path = CASES_PATH,
                 stored_path: Path = STORED_PATH, note: str = "") -> dict[str, Any]:
    grades = await grade_all(load_cases(cases_path), grade)
    body = {"recorded_on": dt.date.today().isoformat(), "note": note, "grades": grades}
    stored_path.write_text(json.dumps(body, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return body


def main(argv: list[str] | None = None) -> int:
    from app.core.config import get_settings

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--record", action="store_true")
    parser.add_argument("--note", default="", help="why this run is the new reference")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.record:
        body = asyncio.run(record(note=args.note))
        print(f"stored {len(body['grades'])} grades in {STORED_PATH}")
        return 0
    result = asyncio.run(check(get_settings().ai_drift_agreement_threshold))
    print(json.dumps(result, indent=1))
    return 0 if result["status"] == "measured" else 1


if __name__ == "__main__":
    sys.exit(main())
