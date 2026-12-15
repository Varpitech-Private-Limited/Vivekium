#!/usr/bin/env python3
"""Four delivery numbers from GitHub data, as a markdown table.

    gh run list --workflow release.yml --limit 100 --json conclusion,createdAt,updatedAt | weekly_metrics.py [DAYS]

Counts finished runs created in the last DAYS (default 7). "Merge to live" is the
run's own duration, which includes any approval wait; "time to recover" is the
time from each failed run to the next successful one.
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime, timedelta, timezone


def _t(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def summarise(runs: list[dict], days: int = 7, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    runs = sorted(
        (r for r in runs if r["conclusion"] in ("success", "failure") and _t(r["createdAt"]) >= now - timedelta(days=days)),
        key=lambda r: r["createdAt"],
    )
    ok = [r for r in runs if r["conclusion"] == "success"]
    minutes = [(_t(r["updatedAt"]) - _t(r["createdAt"])).total_seconds() / 60 for r in ok]
    recover = []
    for i, run in enumerate(runs):
        if run["conclusion"] == "failure":
            later = next((r for r in runs[i + 1 :] if r["conclusion"] == "success"), None)
            if later:
                recover.append((_t(later["updatedAt"]) - _t(run["updatedAt"])).total_seconds() / 60)
    median = lambda xs: f"{statistics.median(xs):.0f} min" if xs else "none yet"  # noqa: E731
    share = f"{100 * (len(runs) - len(ok)) / len(runs):.0f}%" if runs else "none yet"
    return "\n".join([
        f"### Delivery, last {days} days",
        "| Measure | Value |", "|---|---|",
        f"| Deployments | {len(ok)} |",
        f"| Merge to live (median) | {median(minutes)} |",
        f"| Failed release share | {share} |",
        f"| Time to recover (median) | {median(recover)} |",
    ])


if __name__ == "__main__":
    print(summarise(json.load(sys.stdin), int(sys.argv[1]) if len(sys.argv) > 1 else 7))
