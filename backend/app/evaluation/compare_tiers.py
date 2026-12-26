"""Luna, Terra and Sol on the same cases: quality, cost and latency (Humalligence M7).

The grader for each tier and the price table are PASSED IN: the lead wires the
router (one grader per tier override) and the model registry's prices. This
module makes no call of its own and holds no price.

QUALITY IS INDICATIVE UNTIL A PERSON HAS LABELLED CASES. With human labels the
report gives weighted kappa and agreement against them. Without, it gives the
three label-free rates (run-to-run agreement, schema validity, grounding) and
says, in the report, that they are indicative only: a tier that answers
"Matching" every time agrees with itself perfectly.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from app.evaluation import golden, grading, metrics
from app.evaluation import release_gate as gate

TIERS: tuple[str, ...] = ("luna", "terra", "sol")
INDICATIVE = "indicative only until human labels exist"


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


async def compare(
    graders: Mapping[str, grading.Grader],
    prices: Mapping[str, grading.Price],
    cases: Sequence[golden.JudgedCase],
    *,
    repeats: int = 2,
    labels: Mapping[str, str] | None = None,
    tiers: Sequence[str] = TIERS,
    budget: grading.Budget | None = None,
) -> dict[str, Any]:
    """One budget, when given, spans every tier: the comparison stops at the cap."""
    missing = [tier for tier in tiers if tier not in graders or tier not in prices]
    if missing:
        raise ValueError(f"no grader or no price for tier(s): {', '.join(missing)}")
    labels = dict(labels or {})
    report: dict[str, Any] = {
        "cases": len(cases), "repeats": repeats,
        "quality_basis": "human labels" if labels else INDICATIVE,
        "tiers": {},
    }
    for tier in tiers:
        result = await grading.run(graders[tier], cases, repeats=repeats, price=prices[tier], budget=budget)
        r = grading.rates(result, cases)
        grades = result.grades()
        quality: dict[str, Any] = {
            "schema_rate": _round(r.schema_rate),
            "grounding_rate": _round(r.grounding_rate),
        }
        try:
            quality["self_agreement"] = _round(metrics.run_to_run_agreement(grades))
        except metrics.InsufficientData as exc:
            quality["self_agreement"] = f"unavailable: {exc.reason}"
        if labels:
            items = [
                metrics.LabelledGrade(case, labels[case], gate.median_grade(grades[case], golden.GRADE_WORDS), {})
                for case in sorted(labels) if grades.get(case)
            ]
            for name, per in metrics.human_label_report(items, golden.GRADE_WORDS).items():
                quality[name] = per[metrics.ALL_STRATUM].as_dict()
        else:
            quality["note"] = INDICATIVE
        calls = result.calls
        cost = result.cost_usd or 0.0
        report["tiers"][tier] = {
            "stopped_at_cap": result.stopped_at_cap,
            "quality": quality,
            "cost": {
                "total_usd": round(cost, 6),
                "per_call_usd": round(cost / calls, 6) if calls else None,
                "per_case_usd": round(cost / len(cases), 6) if cases else None,
                "input_tokens": sum(x.input_tokens for rs in result.replies.values() for x in rs),
                "cached_input_tokens": sum(x.cached_input_tokens for rs in result.replies.values() for x in rs),
                "output_tokens": sum(x.output_tokens for rs in result.replies.values() for x in rs),
            },
            "latency_ms": {
                "p50": _round(grading.latency_percentile(result, 0.50)),
                "p95": _round(grading.latency_percentile(result, 0.95)),
            },
            "outcomes": r.outcomes,
        }
    return report


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Tier comparison",
        "",
        f"{report['cases']} cases, {report['repeats']} repeats. Quality basis: {report['quality_basis']}.",
        "",
        "| Tier | Self agreement | Schema valid | Grounded | Cost USD | Per case USD | p50 ms | p95 ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for tier, row in report["tiers"].items():
        q, c, lat = row["quality"], row["cost"], row["latency_ms"]
        lines.append(
            f"| {tier} | {q['self_agreement']} | {q['schema_rate']} | {q['grounding_rate']} | "
            f"{c['total_usd']} | {c['per_case_usd']} | {lat['p50']} | {lat['p95']} |"
        )
    if report["quality_basis"] == INDICATIVE:
        lines += ["", f"Quality figures are {INDICATIVE}."]
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], path: Path) -> None:
    """`path` (markdown) and its `.json` twin."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(report), encoding="utf-8", newline="\n")
    path.with_suffix(".json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
