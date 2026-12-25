"""A shadow weight model for Yukti's five parts, offline (Humalligence Y4).

WHAT IT ANSWERS
---------------
"If recruiters' decisions were the target, how would they weigh the five
grounded parts?" A logistic model from the five part values (each in [0, 1],
from the grounded verdicts: strong 1, some 0.5, none 0) to the recruiter's
decision (1 moved forward, 0 rejected), with every weight held at or above
zero: MONOTONE, so more grounded evidence never lowers the chance, and
INTERPRETABLE, because the output is five shares to set beside the owner's
weights (S-21, 45/15/15/20/5).

WHAT IT NEVER DOES
------------------
It never affects ranking. It imports nothing from the product (the part names
and the S-21 weights are transcribed below, not imported), nothing in the
product imports it (`tests/test_judge_isolation.py` and
`tests/test_shadow_weights.py` pin both), and its output is a report for the
owner, who alone changes S-21. Below `MIN_COUNT` decisions, or with one class
only, it reports "not enough data" and fits nothing.

The feature source: Yukti stores which parts were present
(`yukti_provenance_json.components_present`), not each part's value, so a
loader needs a writer that records the values; until then this runs on
fixtures.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: `services/yukti/config.COMPONENTS`, transcribed.
PARTS: tuple[str, ...] = (
    "must_have_evidenced", "nice_to_have_evidenced", "experience_level", "role_fit", "company_need_fit",
)
#: `services/yukti/config.COMPONENT_WEIGHTS` (register S-21), transcribed.
OWNER_WEIGHTS: dict[str, int] = {
    "must_have_evidenced": 45, "nice_to_have_evidenced": 15, "experience_level": 15,
    "role_fit": 20, "company_need_fit": 5,
}
MIN_COUNT = 50
NOT_ENOUGH = "not enough data"


@dataclass(frozen=True)
class Decision:
    parts: Mapping[str, float]
    moved_forward: bool


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))


def fit(
    decisions: Sequence[Decision], *, steps: int = 4000, rate: float = 0.5, l2: float = 0.01
) -> tuple[dict[str, float], float]:
    """Non-negative logistic regression by projected gradient descent.
    Deterministic: zero start, fixed steps. Returns (weights, intercept)."""
    weights = {part: 0.0 for part in PARTS}
    bias = 0.0
    n = len(decisions)
    for _ in range(steps):
        grad = {part: 0.0 for part in PARTS}
        grad_bias = 0.0
        for d in decisions:
            z = bias + sum(weights[p] * float(d.parts.get(p, 0.0)) for p in PARTS)
            error = _sigmoid(z) - (1.0 if d.moved_forward else 0.0)
            grad_bias += error
            for p in PARTS:
                grad[p] += error * float(d.parts.get(p, 0.0))
        bias -= rate * grad_bias / n
        for p in PARTS:
            # The projection: a weight below zero is set to zero (monotone).
            weights[p] = max(0.0, weights[p] - rate * (grad[p] / n + l2 * weights[p]))
    return weights, bias


def report(decisions: Sequence[Decision], min_count: int = MIN_COUNT) -> dict[str, Any]:
    forward = sum(1 for d in decisions if d.moved_forward)
    if len(decisions) < min_count or forward in (0, len(decisions)):
        return {
            "status": NOT_ENOUGH, "decisions": len(decisions), "min_count": min_count,
            "reason": "below the minimum count" if len(decisions) < min_count else "only one kind of decision",
        }
    weights, bias = fit(decisions)
    total = sum(weights.values())
    shares = {p: round(100 * w / total, 1) if total else 0.0 for p, w in weights.items()}
    return {
        "status": "fitted",
        "decisions": len(decisions),
        "moved_forward": forward,
        "weights": {p: round(w, 4) for p, w in weights.items()},
        "intercept": round(bias, 4),
        "shadow_shares": shares,
        "owner_shares": dict(OWNER_WEIGHTS),
        "note": "Shadow only: it never changes ranking. S-21 is the owner's to change.",
    }
