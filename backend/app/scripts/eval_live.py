"""Live grading runs under a USD cap (Humalligence E5), with written evidence.

    python -m app.scripts.eval_live --grader pkg.mod:factory --prices pkg.mod:PRICES \\
        [--tier terra] [--cap 10] [--set reasoning] [--limit 40] [--repeats 2]
    python -m app.scripts.eval_live --compare luna,terra,sol --grader ... --prices ...

`--compare` runs `evaluation/compare_tiers.py` (M7): the same cases on each
tier, one cap across all of them, a report beside the evidence.

The grader is INJECTED: `--grader` (or `EVAL_LIVE_GRADER`) names a factory
`factory(tier: str | None) -> grading.Grader`; the lead wires one that calls the
product router (lane L1's tier override). `--prices` (or `EVAL_LIVE_PRICES`)
names the price table: a `grading.Price`, a mapping with `input`,
`cached_input` and `output` (USD per million tokens), or a mapping from tier to
one of those. Without both, the run REFUSES with a message and makes no call.

The run stops itself before the next call would cross `--cap` (default
`EVAL_LIVE_USD_CAP`, 10). It writes the run file (grades and rates, no model
text) and `docs/verification/EVAL_<date>.md`, the evidence of what ran. It never
prints or stores a word the model wrote.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import importlib
import json
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.evaluation import compare_tiers, golden, grading, metrics
from app.evaluation import release_gate as gate
from app.scripts import eval_gate

REPO = Path(__file__).resolve().parents[3]
EVIDENCE_DIR = REPO / "docs" / "verification"


class LiveRefused(RuntimeError):
    """Live mode cannot run; the message says what to set."""


def resolve(dotted: str, what: str) -> Any:
    if not dotted or ":" not in dotted:
        raise LiveRefused(
            f"live mode needs {what} as module:attribute "
            f"(got {dotted!r}); the lead wires it, nothing is called until then"
        )
    module, _, attr = dotted.partition(":")
    try:
        return getattr(importlib.import_module(module), attr)
    except (ImportError, AttributeError) as exc:
        raise LiveRefused(f"{what} {dotted!r} cannot be loaded: {type(exc).__name__}: {exc}") from exc


def price_for(table: Any, tier: str | None) -> grading.Price:
    if isinstance(table, grading.Price):
        return table
    if isinstance(table, Mapping):
        if {"input", "cached_input", "output"} <= set(table):
            return grading.Price(float(table["input"]), float(table["cached_input"]), float(table["output"]))
        if tier and tier in table:
            return price_for(table[tier], None)
    raise LiveRefused(f"the price table has no price for tier {tier!r}; the cap cannot be enforced without one")


def build_grader(factory: Callable[..., Any], tier: str | None) -> grading.Grader:
    try:
        grader: grading.Grader = factory(tier)
    except Exception as exc:  # noqa: BLE001 -- re-raised as a refusal naming the cause
        raise LiveRefused(f"the grader factory refused: {type(exc).__name__}: {exc}") from exc
    return grader


def evidence(path: Path, body: dict[str, Any], gate_lines: list[str]) -> None:
    rates = body["rates"]
    lines = [
        f"# Evaluation run {body['date']}",
        "",
        "**Status:** measurement. Written by `app/scripts/eval_live.py`; no model text is recorded.",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Grader | `{body['grader']}` |",
        f"| Tier | {body['tier'] or 'default'} |",
        f"| Set | {body['set']} {body['version']} ({body['cases']} cases, {body['repeats']} repeats) |",
        f"| Calls | {body['calls']} |",
        f"| Cost (USD, from token counts x passed prices) | {body['cost_usd']:.4f} of a {body['cap_usd']:.2f} cap |",
        f"| Stopped at the cap | {'yes' if body['stopped_at_cap'] else 'no'} |",
        f"| Schema valid | {rates['schema_rate']} |",
        f"| Grounded quotes | {rates['grounding_rate']} |",
        f"| Run-to-run agreement | {body['self_agreement']} |",
        f"| Outcomes | {', '.join(f'{k} {v}' for k, v in sorted(rates['outcomes'].items()))} |",
        "",
        "## Gate",
        "",
        *[f"    {line}" for line in gate_lines],
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")


def run_live(args: argparse.Namespace) -> int:
    settings = get_settings()
    factory = resolve(args.grader or settings.eval_live_grader, "a grader factory (--grader or EVAL_LIVE_GRADER)")
    price = price_for(resolve(args.prices or settings.eval_live_prices, "a price table (--prices or EVAL_LIVE_PRICES)"), args.tier)
    cap = settings.eval_live_usd_cap if args.cap is None else args.cap
    grader = build_grader(factory, args.tier)

    cases = golden.load_judged_set(args.name, args.version).cases[: args.limit]
    budget = grading.Budget(cap)
    result = grading.run_sync(grading.run(grader, cases, repeats=args.repeats, price=price, budget=budget))
    r = grading.rates(result, cases)
    grades = result.grades()
    try:
        agreement: float | str = round(metrics.run_to_run_agreement(grades), 4)
    except metrics.InsufficientData as exc:
        agreement = f"unavailable: {exc.reason}"
    today = dt.date.today().isoformat()
    body: dict[str, Any] = {
        "date": today, "grader": args.grader or settings.eval_live_grader, "tier": args.tier,
        "set": args.name, "version": args.version, "cases": len(result.replies), "repeats": args.repeats,
        "calls": result.calls, "cost_usd": result.cost_usd or 0.0, "cap_usd": cap,
        "stopped_at_cap": result.stopped_at_cap, "self_agreement": agreement,
        "rates": {"schema_rate": r.schema_rate, "grounding_rate": r.grounding_rate, "outcomes": r.outcomes},
        "grades": grades,
    }
    run_path = args.run_out or EVIDENCE_DIR / f"EVAL_{today}_{args.name}_{args.tier or 'default'}.run.json"
    run_path.parent.mkdir(parents=True, exist_ok=True)
    run_path.write_text(json.dumps(body, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    decision = gate.decide(eval_gate.checks_for(args.name, args.version, grades, body["rates"], None))
    evidence(args.evidence or EVIDENCE_DIR / f"EVAL_{today}.md", body, decision.lines())
    print(f"{result.calls} calls, USD {body['cost_usd']:.4f} of {cap:.2f}"
          + (" (stopped at the cap)" if result.stopped_at_cap else ""))
    for line in decision.lines():
        print(line)
    return 0 if decision.releasable else 1


def run_compare(args: argparse.Namespace) -> int:
    settings = get_settings()
    tiers = [tier.strip() for tier in args.compare.split(",") if tier.strip()]
    factory = resolve(args.grader or settings.eval_live_grader, "a grader factory (--grader or EVAL_LIVE_GRADER)")
    table = resolve(args.prices or settings.eval_live_prices, "a price table (--prices or EVAL_LIVE_PRICES)")
    prices = {tier: price_for(table, tier) for tier in tiers}
    graders = {tier: build_grader(factory, tier) for tier in tiers}
    cap = settings.eval_live_usd_cap if args.cap is None else args.cap
    cases = golden.load_judged_set(args.name, args.version).cases[: args.limit]
    first = {label.case_id: label.label for label in golden.load_labels(args.name, args.version) if label.round == "first"}
    report = asyncio.run(compare_tiers.compare(
        graders, prices, cases, repeats=args.repeats, labels=first, tiers=tiers, budget=grading.Budget(cap),
    ))
    target = args.evidence or EVIDENCE_DIR / f"EVAL_{dt.date.today().isoformat()}_tiers.md"
    compare_tiers.write_report(report, target)
    print(f"wrote {target}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--grader", default="")
    parser.add_argument("--prices", default="")
    parser.add_argument("--tier", default=None)
    parser.add_argument("--cap", type=float, default=None)
    parser.add_argument("--set", dest="name", choices=golden.JUDGED_SET_NAMES, default=golden.SET_REASONING)
    parser.add_argument("--version", default=golden.SYNTHETIC_VERSION)
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--run-out", type=Path, default=None)
    parser.add_argument("--evidence", type=Path, default=None)
    parser.add_argument("--compare", default="", help="comma-separated tiers, e.g. luna,terra,sol")
    args = parser.parse_args(argv)
    try:
        return run_compare(args) if args.compare else run_live(args)
    except LiveRefused as exc:
        print(f"live evaluation refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
