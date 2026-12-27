"""Calibration tables: the words the product said against what happened (Humalligence F3).

    python -m app.scripts.calibration_tables [--min-count 20] [--json]

For the grade word, the "Likely to join" word and the "Likely to stay" word, the
outcomes recorded later (`calibration_records`, `source = 'outcome'`, written
by another lane's outcome writer): pooled across the platform, per job family
and per tenant. A cell with fewer than `--min-count` outcomes reads
"not enough data" and shows no share, because a share over a handful of hires
reads like a finding and is noise.

The job family is `jobs.department` (the product has no family column);
an empty department reads "unspecified". Read only, through `platform_read`.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from sqlalchemy import text

MIN_COUNT = 20
NOT_ENOUGH = "not enough data"
WORD_KINDS = ("grade_word", "join_word", "stay_word")
#: `ck_calibration_outcome`, transcribed.
OUTCOMES = ("interviewed", "offered", "hired", "rejected", "withdrew")

SQL = """
SELECT cr.tenant_id::text AS tenant_id,
       coalesce(nullif(trim(j.department), ''), 'unspecified') AS job_family,
       cr.predicted_grade AS grade_word,
       coalesce(va.content_json->'joining'->>'likelihood', va.content_json->'joining'->>'grade') AS join_word,
       coalesce(va.content_json->'stay'->>'likelihood', va.content_json->'stay'->>'grade') AS stay_word,
       cr.outcome
FROM calibration_records cr
JOIN jobs j ON j.id = cr.job_id
LEFT JOIN evaluations e ON e.id = cr.evaluation_id
LEFT JOIN LATERAL (
    SELECT v.content_json FROM vhint_analyses v
    WHERE v.job_candidate_link_id = e.link_id
    ORDER BY v.created_at DESC LIMIT 1
) va ON true
WHERE cr.source = 'outcome' AND cr.outcome IS NOT NULL
"""

SCOPES: dict[str, Callable[[Mapping[str, Any]], str]] = {
    "platform": lambda row: "all",
    "job_family": lambda row: str(row["job_family"]),
    "tenant": lambda row: str(row["tenant_id"]),
}


def tables(rows: Sequence[Mapping[str, Any]], min_count: int = MIN_COUNT) -> dict[str, Any]:
    """{word kind: {scope: {scope value: {word: cell}}}}. A cell is the count
    and, at or above `min_count`, the outcome counts and the hired share."""
    out: dict[str, Any] = {}
    for kind in WORD_KINDS:
        out[kind] = {}
        for scope, key in SCOPES.items():
            groups: dict[str, dict[str, list[str]]] = {}
            for row in rows:
                word, outcome = row.get(kind), row.get("outcome")
                if not word or outcome not in OUTCOMES:
                    continue
                groups.setdefault(key(row), {}).setdefault(str(word), []).append(str(outcome))
            out[kind][scope] = {
                value: {word: _cell(outcomes, min_count) for word, outcomes in sorted(words.items())}
                for value, words in sorted(groups.items())
            }
    return out


def _cell(outcomes: list[str], min_count: int) -> dict[str, Any]:
    if len(outcomes) < min_count:
        return {"n": len(outcomes), "status": NOT_ENOUGH}
    counts = {name: outcomes.count(name) for name in OUTCOMES}
    return {"n": len(outcomes), "outcomes": counts, "hired_share": round(counts["hired"] / len(outcomes), 4)}


async def load(session: Any) -> list[dict[str, Any]]:
    return [dict(row._mapping) for row in (await session.execute(text(SQL))).all()]


async def _main(args: argparse.Namespace) -> int:
    from app.scripts.platform_read import platform_read

    async with platform_read("calibration_tables", "grade, join and stay words against recorded outcomes") as session:
        rows = await load(session)
    print(json.dumps({"outcomes": len(rows), "min_count": args.min_count, "tables": tables(rows, args.min_count)},
                     indent=None if args.json else 1, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--min-count", type=int, default=MIN_COUNT)
    parser.add_argument("--json", action="store_true", help="one line")
    return asyncio.run(_main(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
