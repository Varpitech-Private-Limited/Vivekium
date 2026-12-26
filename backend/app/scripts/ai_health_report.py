"""The daily AI health report (Humalligence O2).

    python -m app.scripts.ai_health_report [--hours 24] [--json] [--threshold refusal_rate=0.02]

Reads, never writes (`platform_read`): the per-call trace rows the router
writes (`agent_execution_traces`, `agent_type = 'model_call'`), the interview
answers' stored words (`assessment_answers`) and the engine's message labels
(`assessment_messages`). Prints one report, and one line per threshold breach:

    ai.health metric=<name> value=<value> threshold=<threshold>

which the alarm matches on the `ai.health` prefix. The nightly task
`pickready.report_ai_health` (`workers/tasks.py`) runs `nightly` so the line
reaches the worker's log; the command prints the same report by hand. An
unmeasurable metric is reported `unavailable`, never as zero, and never breaches.

Repeat disagreement reads `ai_evaluation_json.grading.spread` (H-04: the spread
of repeated grades, in bands, written by `miti.items._grading` when criterion
rubrics are on). Answers without it are not counted; none at all is unavailable.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import logging
import sys
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import text

logger = logging.getLogger("app.scripts.ai_health_report")

#: Defaults, written down as choices; tune from a week of real reports.
THRESHOLDS: dict[str, float] = {
    "not_assessed_rate": 0.05,
    "schema_failure_rate": 0.02,
    "validator_retry_rate": 0.10,
    "truncation_rate": 0.02,
    "refusal_rate": 0.01,
    "repeat_disagreement_rate": 0.15,
    "injection_flag_rate": 0.05,
    "cost_per_candidate_usd": 0.50,
}

TRACE_SQL = """
SELECT task_type, coalesce(outcome_class, 'unrecorded') AS outcome_class,
       count(*) AS calls, count(*) FILTER (WHERE coalesce(retries, 0) > 0) AS retried,
       coalesce(sum(cost_usd), 0) AS cost_usd
FROM agent_execution_traces
WHERE agent_type = 'model_call' AND created_at >= :since
  AND (CAST(:tenant AS uuid) IS NULL OR tenant_id = CAST(:tenant AS uuid))
GROUP BY task_type, coalesce(outcome_class, 'unrecorded')
"""

CANDIDATE_COST_SQL = """
SELECT count(DISTINCT link_id) AS candidates, coalesce(sum(cost_usd), 0) AS cost_usd
FROM agent_execution_traces
WHERE agent_type = 'model_call' AND created_at >= :since AND link_id IS NOT NULL
  AND (CAST(:tenant AS uuid) IS NULL OR tenant_id = CAST(:tenant AS uuid))
"""

#: Where `miti.items._grading` stores the spread of repeated grades.
SPREAD_SQL = "ai_evaluation_json->'grading'->'spread'"

ANSWER_SQL = f"""
SELECT ai_evaluation_json->>'grade_word' AS grade_word,
       answer_json->>'needs_review' AS needs_review,
       {SPREAD_SQL} AS spread
FROM assessment_answers
WHERE question_type = 'interview' AND ai_evaluation_json IS NOT NULL AND submitted_at >= :since
  AND (CAST(:tenant AS uuid) IS NULL OR tenant_id = CAST(:tenant AS uuid))
"""

INJECTION_SQL = """
SELECT count(*) FROM assessment_messages
WHERE answer_label = 'injection' AND created_at >= :since
  AND (CAST(:tenant AS uuid) IS NULL OR tenant_id = CAST(:tenant AS uuid))
"""


def _rate(part: float, whole: float) -> float | str:
    return round(part / whole, 4) if whole else "unavailable"


def build_report(
    traces: Sequence[Mapping[str, Any]],
    candidates: Mapping[str, Any],
    answers: Sequence[Mapping[str, Any]],
    injection_messages: int,
) -> dict[str, Any]:
    calls = sum(int(r["calls"]) for r in traces)
    by_outcome: dict[str, int] = {}
    per_task: dict[str, dict[str, float]] = {}
    for row in traces:
        by_outcome[row["outcome_class"]] = by_outcome.get(row["outcome_class"], 0) + int(row["calls"])
        task = per_task.setdefault(row["task_type"], {"calls": 0, "cost_usd": 0.0})
        task["calls"] += int(row["calls"])
        task["cost_usd"] += float(row["cost_usd"])
    retried = sum(int(r["retried"]) for r in traces)

    words: dict[str, int] = {}
    reviewed = 0
    spreads = [r["spread"] for r in answers if isinstance(r.get("spread"), (int, float))]
    for row in answers:
        word = row.get("grade_word") or "Not assessed"
        words[word] = words.get(word, 0) + 1
        reviewed += bool(row.get("needs_review"))
    n_answers = len(answers)
    n_candidates = int(candidates.get("candidates") or 0)
    return {
        "model_calls": calls,
        "outcomes": dict(sorted(by_outcome.items())),
        "not_assessed_rate": _rate(words.get("Not assessed", 0), n_answers),
        "schema_failure_rate": _rate(by_outcome.get("schema_violation", 0), calls),
        "validator_retry_rate": _rate(retried, calls),
        "truncation_rate": _rate(by_outcome.get("truncated", 0), calls),
        "refusal_rate": _rate(by_outcome.get("refusal", 0), calls),
        "unavailable_rate": _rate(by_outcome.get("unavailable", 0), calls),
        "budget_deferred": by_outcome.get("budget_deferred", 0),
        "grade_words": dict(sorted(words.items())),
        "repeat_disagreement_rate": _rate(sum(1 for s in spreads if s > 0), len(spreads)),
        "injection_flag_rate": _rate(reviewed, n_answers),
        "injection_messages": injection_messages,
        "cost_per_candidate_usd": (
            round(float(candidates.get("cost_usd") or 0) / n_candidates, 6) if n_candidates else "unavailable"
        ),
        "cost_per_task": {
            task: {"calls": int(v["calls"]), "cost_usd": round(v["cost_usd"], 6),
                   "per_call_usd": round(v["cost_usd"] / v["calls"], 6) if v["calls"] else None}
            for task, v in sorted(per_task.items())
        },
    }


def breaches(report: Mapping[str, Any], thresholds: Mapping[str, float]) -> list[str]:
    """One `ai.health` line per metric over its threshold. Unavailable is not
    a breach and not a pass: it is printed in the report as unavailable."""
    lines = []
    for metric, threshold in sorted(thresholds.items()):
        value = report.get(metric)
        if isinstance(value, (int, float)) and value > threshold:
            lines.append(f"ai.health metric={metric} value={value} threshold={threshold}")
    return lines


async def gather(session: Any, since: dt.datetime, tenant: uuid.UUID | None = None) -> dict[str, Any]:
    params = {"since": since, "tenant": None if tenant is None else str(tenant)}
    traces = [dict(r._mapping) for r in (await session.execute(text(TRACE_SQL), params)).all()]
    candidates = dict((await session.execute(text(CANDIDATE_COST_SQL), params)).one()._mapping)
    answers = [dict(r._mapping) for r in (await session.execute(text(ANSWER_SQL), params)).all()]
    injections = int((await session.execute(text(INJECTION_SQL), params)).scalar_one())
    return build_report(traces, candidates, answers, injections)


def _thresholds(overrides: Sequence[str]) -> dict[str, float]:
    out = dict(THRESHOLDS)
    for item in overrides:
        name, _, value = item.partition("=")
        if name not in out:
            raise SystemExit(f"unknown threshold {name!r}; known: {', '.join(sorted(out))}")
        out[name] = float(value)
    return out


async def collect(hours: int, sessions: Any = None) -> dict[str, Any]:
    from app.scripts.platform_read import platform_read

    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    async with platform_read("ai_health_report", "daily aggregate AI health, counts only", sessions) as session:
        report = await gather(session, since)
    report["window_hours"] = hours
    return report


async def nightly(sessions: Any = None) -> dict[str, Any]:
    """The nightly task's body: the last day's report, each breach logged."""
    report = await collect(24, sessions)
    lines = breaches(report, THRESHOLDS)
    for line in lines:
        logger.warning(line)
    return {"status": "reported", "model_calls": report["model_calls"], "breaches": len(lines)}


async def _main(args: argparse.Namespace) -> int:
    report = await collect(args.hours)
    print(json.dumps(report, indent=1, sort_keys=True) if args.json else _render(report))
    for line in breaches(report, _thresholds(args.threshold)):
        logger.warning(line)
        print(line)
    return 0


def _render(report: Mapping[str, Any]) -> str:
    return "\n".join(f"{key}: {json.dumps(value, sort_keys=True)}" for key, value in report.items())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--threshold", action="append", default=[], help="name=value")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    return asyncio.run(_main(args))


if __name__ == "__main__":
    sys.exit(main())
