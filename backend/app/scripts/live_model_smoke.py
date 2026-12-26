"""Live smoke check of the model layer: strict schemas and reasoning effort.

Run by a person with development keys, never by CI:

    python -m app.scripts.live_model_smoke --confirm [--cap-usd 1.0] [--out PATH]

What it proves, and only that: the vendor ACCEPTS every strict `json_schema`
in `config/output_schemas.py` and every reasoning effort the registry sends,
and the answer parses as JSON. It says nothing about answer quality.

Synthetic prompts only: no candidate, resume or tenant data is sent. Keys are
read through settings and never printed. The run stops itself before the next
call could cross the USD cap (worst case of that call, from the registry
prices). The evidence file holds outcomes, token counts and cost, no text.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import pathlib
import sys
import time
from dataclasses import dataclass, field

SYNTHETIC_SYSTEM = (
    "You produce synthetic test data for a schema check. No real person is "
    "involved. Return one JSON object that matches the required schema, with "
    "short placeholder strings, empty arrays where allowed, and nothing else."
)
SYNTHETIC_USER = "Synthetic smoke check: return a minimal valid object."
SCHEMA_TASK = "extraction"
#: One representative task per (tier, effort) pair the registry sends.
EFFORT_PROBES: tuple[str, ...] = (
    "extraction",  # luna, low
    "context_prefix",  # luna, minimal
    "remark_writing",  # terra, low
    "report_synthesis",  # terra, medium
    "rubric_writing",  # sol, medium
    "answer_adjudication",  # sol, high
)


@dataclass
class Outcome:
    name: str
    task: str
    model: str
    effort: str
    ok: bool
    detail: str
    seconds: float


@dataclass
class Run:
    cap_usd: float
    spent_usd: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    calls: int = 0
    outcomes: list[Outcome] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def _flags_on() -> None:
    """Turn on exactly the behaviours under test, before settings load."""
    os.environ["LLM_STRICT_JSON_SCHEMA"] = "true"
    os.environ["LLM_REASONING_EFFORT"] = "true"
    os.environ["AI_CALL_TRACES"] = "false"


def _detail(exc: BaseException) -> str:
    # The router's own message names codes and the task, never prompt text.
    return f"{type(exc).__name__}: {str(exc)[:220]}"


async def _one(run: Run, name: str, task: str, *, schema: str | None) -> None:
    from app.config import llm_providers as lp
    from app.services import cost_telemetry, llm_router

    model = lp.model_for(task)
    effort = lp.effort_for(task, model)
    if llm_router.key_for_model(model) is None:
        run.skipped.append(f"{name} ({task} on {model}): no key configured")
        return
    worst = llm_router._worst_case_cost_usd(  # noqa: SLF001 -- the router's own estimate
        model,
        [{"role": "system", "content": SYNTHETIC_SYSTEM}, {"role": "user", "content": SYNTHETIC_USER}],
        lp.max_tokens_for(task),
    )
    if run.spent_usd + worst > run.cap_usd:
        run.skipped.append(f"{name}: stopped at the USD {run.cap_usd:.2f} cap")
        return
    started = time.monotonic()
    with cost_telemetry.collect() as tally:
        try:
            text = await llm_router.invoke_llm(
                task,
                [{"role": "system", "content": SYNTHETIC_SYSTEM}, {"role": "user", "content": SYNTHETIC_USER}],
                response_format_json=schema is not None,
                schema=schema,
            )
            if schema is not None:
                json.loads(text)
            ok, detail = True, "accepted"
        except Exception as exc:  # noqa: BLE001 -- every failure is the measurement
            ok, detail = False, _detail(exc)
    run.calls += tally.calls
    run.spent_usd += tally.estimated_cost_usd
    run.prompt_tokens += tally.prompt_tokens
    run.completion_tokens += tally.completion_tokens
    run.cached_tokens += tally.cached_prompt_tokens
    run.outcomes.append(
        Outcome(name, task, model, effort, ok, detail, round(time.monotonic() - started, 2))
    )


async def _main(cap_usd: float) -> Run:
    from app.config import output_schemas

    run = Run(cap_usd=cap_usd)
    for name in sorted(output_schemas.SCHEMAS):
        await _one(run, f"schema {name}", SCHEMA_TASK, schema=name)
    for task in EFFORT_PROBES:
        await _one(run, f"effort {task}", task, schema=None)
    return run


def render(run: Run) -> str:
    today = dt.date.today().isoformat()
    lines = [
        f"# Live model smoke check, {today}",
        "",
        "Run by `python -m app.scripts.live_model_smoke --confirm` with development keys.",
        "Synthetic prompts only; no candidate or tenant data. Settings under test:",
        "`LLM_STRICT_JSON_SCHEMA=true`, `LLM_REASONING_EFFORT=true`.",
        "",
        f"- Calls: {run.calls}; tokens in {run.prompt_tokens} (cached {run.cached_tokens}), out {run.completion_tokens}",
        f"- Estimated cost: USD {run.spent_usd:.4f} against a cap of USD {run.cap_usd:.2f}",
        f"- Passed: {sum(o.ok for o in run.outcomes)} of {len(run.outcomes)}",
        "",
        "| Check | Task | Model | Effort | Result | Seconds |",
        "|---|---|---|---|---|---|",
    ]
    for o in run.outcomes:
        result = "accepted" if o.ok else o.detail.replace("|", "/")
        lines.append(f"| {o.name} | {o.task} | {o.model} | {o.effort} | {result} | {o.seconds} |")
    if run.skipped:
        lines += ["", "Not run:", ""] + [f"- {s}" for s in run.skipped]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--confirm", action="store_true", help="really call the vendor")
    parser.add_argument("--cap-usd", type=float, default=1.0)
    parser.add_argument("--out", type=pathlib.Path, default=None)
    args = parser.parse_args(argv)
    if not args.confirm:
        print("Refusing: this makes paid vendor calls. Pass --confirm.", file=sys.stderr)
        return 2
    _flags_on()
    run = asyncio.run(_main(args.cap_usd))
    report = render(run)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
    print(report)
    return 0 if all(o.ok for o in run.outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
