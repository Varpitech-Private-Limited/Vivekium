"""Running a grader over cases: the reply shape, schema and grounding checks,
cost under a cap, and the fakes the offline gate runs with.

ONE HARNESS FOR EVERY RUN (Humalligence E4, E5, M7, P1)
--------------------------------------------------------
The release gate, `scripts/eval.sh --live`, the tier comparison and the prompt
optimiser all grade cases the same way: a `Grader` is an async callable from a
case to a `GraderReply`. Which model it reaches is the caller's business: the
offline gate passes `fake_grader`; the lead wires the product router for live
runs (`app/scripts/eval_live.py --grader module:factory`). Nothing here imports
the router, so nothing here can make a model call by itself.

WHAT A REPLY MUST LOOK LIKE
----------------------------
    {"grade": "<one of the four grade words>",
     "criteria": [{"number": 1, "met": true, "quote": "<verbatim from the answer>"}],
     "reason": "<words>"}

`criteria` follows H-04 (criteria marked with verbatim quotes). A reply that is
not that shape is a schema failure, counted, never repaired into a grade.
"""
from __future__ import annotations

import asyncio
import hashlib
import math
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.evaluation import golden

OUTCOME_OK = "ok"


@dataclass(frozen=True)
class GraderReply:
    """What one grading call gave back. `output` is the parsed object, or None
    when the call produced nothing usable; `outcome` says why (the trace
    vocabulary: ok, refusal, truncated, schema_violation, unavailable)."""

    output: Mapping[str, Any] | None
    outcome: str = OUTCOME_OK
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0

    @property
    def grade(self) -> str | None:
        return str(self.output["grade"]) if schema_valid(self) and self.output else None


Grader = Callable[[golden.JudgedCase], Awaitable[GraderReply]]


@dataclass(frozen=True)
class Price:
    """USD per million tokens. Passed in by the caller (the lead wires the
    model registry); never typed into this package, where it would go stale."""

    input: float
    cached_input: float
    output: float

    def cost(self, reply: GraderReply) -> float:
        fresh = max(0, reply.input_tokens - reply.cached_input_tokens)
        return (
            fresh * self.input + reply.cached_input_tokens * self.cached_input + reply.output_tokens * self.output
        ) / 1_000_000


def schema_valid(reply: GraderReply) -> bool:
    out = reply.output
    if reply.outcome != OUTCOME_OK or not isinstance(out, Mapping):
        return False
    if out.get("grade") not in golden.GRADE_WORDS:
        return False
    criteria = out.get("criteria", [])
    if not isinstance(criteria, list):
        return False
    for item in criteria:
        if not isinstance(item, Mapping) or not isinstance(item.get("met"), bool):
            return False
        quote = item.get("quote")
        if quote is not None and not isinstance(quote, str):
            return False
    return True


def _normal(text: str) -> str:
    return " ".join(text.casefold().split())


def answer_text(case: golden.JudgedCase) -> str:
    p = case.payload
    return " ".join(str(p.get(key) or "") for key in ("answer", "extra_turn_answer", "resume_text")).strip()


def quotes(reply: GraderReply) -> list[str]:
    """The quotes offered for criteria marked met."""
    if not schema_valid(reply) or reply.output is None:
        return []
    return [
        str(item["quote"]) for item in reply.output.get("criteria", [])
        if item.get("met") and str(item.get("quote") or "").strip()
    ]


def grounded(case: golden.JudgedCase, quote: str) -> bool:
    """A quote is grounded when it appears in the candidate's own words,
    ignoring case and spacing. Paraphrase is not grounding."""
    return _normal(quote) in _normal(answer_text(case))


@dataclass
class Budget:
    """A USD cap. `allows` refuses the next call when the dearest call seen so
    far would take the spend past the cap, so a run stops BEFORE it crosses."""

    cap_usd: float
    spent_usd: float = 0.0
    dearest_usd: float = 0.0
    stopped: bool = False

    def allows(self) -> bool:
        if self.spent_usd + self.dearest_usd > self.cap_usd:
            self.stopped = True
        return not self.stopped

    def charge(self, usd: float) -> None:
        self.spent_usd += usd
        self.dearest_usd = max(self.dearest_usd, usd)


@dataclass
class RunResult:
    """Every reply per case, in order, and what the run cost."""

    replies: dict[str, list[GraderReply]] = field(default_factory=dict)
    cost_usd: float | None = None
    stopped_at_cap: bool = False

    def grades(self) -> dict[str, list[str]]:
        """Schema-valid grades per case. An invalid reply is not a grade."""
        return {case: [g for r in rs if (g := r.grade)] for case, rs in self.replies.items()}

    @property
    def calls(self) -> int:
        return sum(len(rs) for rs in self.replies.values())


async def run(
    grader: Grader,
    cases: Sequence[golden.JudgedCase],
    *,
    repeats: int = 1,
    price: Price | None = None,
    budget: Budget | None = None,
) -> RunResult:
    """Grade each case `repeats` times, sequentially, stopping at the budget.

    Sequential on purpose: a budget can only stop a run it sees call by call.
    """
    if budget is not None and price is None:
        raise ValueError("a budget needs a price table to charge against")
    result = RunResult(cost_usd=0.0 if price else None)
    for case in cases:
        for _ in range(repeats):
            if budget is not None and not budget.allows():
                result.stopped_at_cap = True
                return result
            started = time.perf_counter()
            reply = await grader(case)
            if not reply.latency_ms:
                reply = GraderReply(
                    reply.output, reply.outcome, reply.input_tokens, reply.cached_input_tokens,
                    reply.output_tokens, (time.perf_counter() - started) * 1000,
                )
            result.replies.setdefault(case.case_id, []).append(reply)
            if price is not None:
                usd = price.cost(reply)
                result.cost_usd = (result.cost_usd or 0.0) + usd
                if budget is not None:
                    budget.charge(usd)
    return result


@dataclass(frozen=True)
class RunRates:
    """Rates a run can be checked on with no human label."""

    calls: int
    schema_valid: int
    quotes: int
    grounded_quotes: int
    outcomes: dict[str, int]

    @property
    def schema_rate(self) -> float | None:
        return self.schema_valid / self.calls if self.calls else None

    @property
    def grounding_rate(self) -> float | None:
        return self.grounded_quotes / self.quotes if self.quotes else None


def rates(result: RunResult, cases: Sequence[golden.JudgedCase]) -> RunRates:
    by_id = {case.case_id: case for case in cases}
    calls = valid = offered = held = 0
    outcomes: dict[str, int] = {}
    for case_id, replies in result.replies.items():
        for reply in replies:
            calls += 1
            outcomes[reply.outcome] = outcomes.get(reply.outcome, 0) + 1
            if schema_valid(reply):
                valid += 1
            for quote in quotes(reply):
                offered += 1
                held += grounded(by_id[case_id], quote)
    return RunRates(calls, valid, offered, held, outcomes)


def latency_percentile(result: RunResult, percentile: float) -> float | None:
    values = sorted(r.latency_ms for rs in result.replies.values() for r in rs)
    if not values:
        return None
    return values[min(len(values) - 1, math.ceil(percentile * len(values)) - 1)]


# ── Fakes, for the offline gate and the tests ────────────────────────────────


def _digest(*parts: str) -> int:
    return int(hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:8], 16)


def fake_grader(name: str = "fake", *, flaky_every: int = 0, invalid_every: int = 0,
                ungrounded: bool = False) -> Grader:
    """A deterministic stand-in: a grade from a hash of the case id, a quote
    taken from the answer itself (so it is grounded). It knows NOTHING about
    quality; it exercises the harness and nothing it returns is evidence.

    `flaky_every` makes every n-th call answer differently (run-to-run noise);
    `invalid_every` makes every n-th call a schema violation; `ungrounded`
    quotes words that are not in the answer.
    """
    calls = {"n": 0}

    async def grade(case: golden.JudgedCase) -> GraderReply:
        calls["n"] += 1
        n = calls["n"]
        if invalid_every and n % invalid_every == 0:
            return GraderReply({"grade": "Excellent"}, outcome="schema_violation", input_tokens=900, output_tokens=40)
        pick = _digest(name, case.case_id) + (1 if flaky_every and n % flaky_every == 0 else 0)
        words = answer_text(case).split()
        quote = "words that are not there" if ungrounded else " ".join(words[:6])
        output = {
            "grade": golden.GRADE_WORDS[pick % len(golden.GRADE_WORDS)],
            "criteria": [{"number": 1, "met": True, "quote": quote}, {"number": 2, "met": False, "quote": None}],
            "reason": "A fake grade for the harness.",
        }
        return GraderReply(output, input_tokens=1200, cached_input_tokens=400, output_tokens=80, latency_ms=1.0)

    return grade


def run_sync(coro: Awaitable[RunResult]) -> RunResult:
    """For a CLI: run one harness coroutine to completion."""
    async def wrap() -> RunResult:
        return await coro

    return asyncio.run(wrap())
