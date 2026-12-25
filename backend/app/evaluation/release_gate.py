"""RPN-AI-UP-001 W8. The release gate, and the measurement its threshold rests on.

WHY THIS FILE COULD NOT BE WRITTEN UNTIL 2026-09-09
-----------------------------------------------------
A gate is a threshold, and a threshold has to come from somewhere. Set it above
the judge's own self-disagreement and it fires on noise until somebody disables
it; set it below and it passes anything. W7.2 exists to supply that number, and
until the determinism probe completed there was nothing to write here but a
guess wearing a constant's name.

THE MEASUREMENT, IN FULL
--------------------------
`app/scripts/probe_judge_determinism.py --vendor groq --repeats 20`: six arms,
five cases each, twenty calls per case. Recorded in
`docs/verification/VERIFICATION_RESULTS.md`.

    model                 arm                    pooled   worst case
    qwen/qwen3.8-27b      temperature_0          0.0000   0.000
    qwen/qwen3.8-27b      temperature_0 + seed   0.0000   0.000
    openai/gpt-oss-120b   temperature_0          0.0300   0.150
    openai/gpt-oss-120b   temperature_0 + seed   0.0000   0.000
    openai/gpt-oss-20b    temperature_0          0.0200   0.100
    openai/gpt-oss-20b    temperature_0 + seed   0.0100   0.100

THREE THINGS IT SETTLED, AND ONE IT REFUSED TO
------------------------------------------------
**A SEED IS NOT DETERMINISM.** It helps and it does not guarantee.
`gpt-oss-120b` went 0.0300 to 0.0000 with a seed, and `gpt-oss-20b` still
disagreed with itself at 0.0100 WITH one. So reproducibility rests on REPEATS
WITH REPORTED DISPERSION, never on a seed alone. That is the same answer this
platform already reached for its own models, where `temperature=0.0` is refused
outright and `system_fingerprint` came back null: the vendor documents best
effort, and best effort is not something to gate on.

**DISPERSION LIVES AT BAND BOUNDARIES.** Every non-zero cell above is a boundary
case. `clear-strong`, `clear-absent` and `claim-without-detail` were twenty for
twenty on every model in every arm. A gate calibrated on obvious cases would be
calibrated on the wrong distribution, which is why the probe's cases were
written to straddle boundaries.

**A PANEL IS STEADIER THAN ITS MEMBERS.** The worst single juror moved on 3 of
20 calls for one case; a majority vote over three needs two to move together
before the pooled label does.

**IT DID NOT SETTLE JUDGE QUALITY, AND NEITHER DOES THIS GATE.** Self-agreement
is not accuracy: a model answering `matching` every time agrees with itself
perfectly. The reasoning and decision sets stay empty until a human labels them,
and while they are empty this gate reports UNAVAILABLE rather than a pass.

UNAVAILABLE IS NOT A PASS
---------------------------
The single most important line here. `eval_agents.py` already refuses to report
an unmeasurable quality figure as 0.0, because a number meaning nothing looks
exactly like a number meaning something. A gate has the same failure with higher
stakes: a metric that could not be computed must BLOCK, or the first thing a
broken evaluation harness does is wave every release through while showing
green.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The worst POOLED self-disagreement any juror showed in the W7.2 run above.
#: Pooled rather than worst-case, because this gate reads a judge's score over a
#: whole SET and the pooled figure is the set-level quantity.
MEASURED_SELF_DISAGREEMENT = 0.03

#: The worst SINGLE-CASE self-disagreement observed. Not the threshold, kept
#: because it says where the noise actually is: one boundary case on one model
#: moved three times in twenty.
MEASURED_WORST_CASE_DISAGREEMENT = 0.15

#: How much worse than the judge's own noise a fall must be before it counts as
#: a regression. Three times, which is a CHOICE and is written down as one: at
#: 1x the gate fires on the judge disagreeing with itself, and much past 5x a
#: real regression on a small set hides underneath it. Revisit it when the probe
#: is re-run, never by feel after a red build.
NOISE_MULTIPLIER = 3.0

#: The band inside which a fall in agreement is indistinguishable from the
#: judge's own variance. DERIVED, not typed: a gate constant somebody typed is a
#: gate constant somebody will retype.
NOISE_BAND = MEASURED_SELF_DISAGREEMENT * NOISE_MULTIPLIER

#: Outcomes. UNAVAILABLE is a distinct outcome and never a synonym for either of
#: the others, which is the entire reason there are three.
PASS = "pass"
FAIL = "fail"
UNAVAILABLE = "unavailable"

#: The outcomes that let a release proceed. Exactly one, ENUMERATED, so a fourth
#: outcome added later cannot quietly become permissive: a new name is not in
#: this set until somebody puts it there deliberately.
RELEASING_OUTCOMES: frozenset[str] = frozenset({PASS})


@dataclass(frozen=True)
class GateOutcome:
    """What the gate decided, and everything needed to argue with it."""

    outcome: str
    reason: str
    #: The metric read, when one was readable. None when nothing was measured.
    observed: float | None = None
    #: What it was compared against.
    floor: float | None = None
    #: The judge's own noise at the time of the decision, carried so a reader
    #: does not have to go and find the probe to learn whether a four-point fall
    #: meant anything.
    noise_band: float = NOISE_BAND
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def releasable(self) -> bool:
        return self.outcome in RELEASING_OUTCOMES

    def as_dict(self) -> dict[str, Any]:
        return {
            "outcome": self.outcome,
            "reason": self.reason,
            "observed": self.observed,
            "floor": self.floor,
            "noise_band": self.noise_band,
            "releasable": self.releasable,
            "details": dict(self.details),
        }


def _read_agreement(result: Any) -> tuple[float | None, str]:
    """Pull the chance-corrected agreement out of a `JudgeResult`.

    MCC first, then Cohen's kappa. RAW AGREEMENT IS NEVER USED and its absence
    is deliberate: it overstates chance-corrected agreement by a mean of 38.6
    points, so a gate reading it would pass releases a kappa would refuse.

    Returns `(None, why)` when neither is a number, which is the ordinary state
    while the human-labelled sets are empty.
    """
    payload = result.as_dict() if hasattr(result, "as_dict") else dict(vars(result))
    for name in ("mcc", "cohens_kappa"):
        value = payload.get(name)
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            return float(value), name
        if isinstance(value, dict) and isinstance(value.get("value"), (int, float)):
            return float(value["value"]), name
    return None, "neither mcc nor cohens_kappa was a number"


def evaluate(
    result: Any,
    *,
    floor: float,
    baseline: float | None = None,
) -> GateOutcome:
    """Decide whether `result` clears `floor`, and whether any fall is real.

    `floor` is supplied by the CALLER rather than declared here, because the bar
    a judge must clear is a product decision that differs per set; burying it in
    this module would make it look like a property of the mathematics.

    `baseline` is the previous release's figure when there is one. A fall inside
    `NOISE_BAND` is REPORTED and does not fail: that is the judge disagreeing
    with itself, measured, not a regression. A fall wider than the band fails
    even when the absolute value still clears the floor, because a system that
    genuinely got worse should not be waved through for having started high.
    """
    observed, source = _read_agreement(result)
    if observed is None:
        # THE MOST IMPORTANT BRANCH IN THE FILE. Not a pass, not a zero.
        return GateOutcome(
            outcome=UNAVAILABLE,
            reason=(
                f"no chance-corrected agreement to gate on: {source}. This is "
                "the expected state while the reasoning and decision sets are "
                "empty, because they must be human labelled and ground truth "
                "written by the same class of model being evaluated measures "
                "agreement with that model. An unmeasured gate BLOCKS: a metric "
                "reported as 0.0, or waved through as a pass, is how a broken "
                "harness releases everything while showing green."
            ),
            floor=floor,
        )

    if observed < floor:
        return GateOutcome(
            outcome=FAIL,
            reason=f"{source} {observed:.4f} is below the floor {floor:.4f}",
            observed=observed,
            floor=floor,
            details={"metric": source},
        )

    if baseline is not None:
        drop = baseline - observed
        if drop > NOISE_BAND:
            return GateOutcome(
                outcome=FAIL,
                reason=(
                    f"{source} fell {drop:.4f} from {baseline:.4f}, wider than "
                    f"the {NOISE_BAND:.4f} band the judge's own measured "
                    f"self-disagreement explains. It clears the floor and it "
                    f"still got worse."
                ),
                observed=observed,
                floor=floor,
                details={"metric": source, "baseline": baseline, "drop": drop},
            )
        if drop > 0:
            return GateOutcome(
                outcome=PASS,
                reason=(
                    f"{source} {observed:.4f} clears the floor {floor:.4f}. It "
                    f"fell {drop:.4f} from {baseline:.4f}, inside the "
                    f"{NOISE_BAND:.4f} band explained by the judge's own "
                    f"measured self-disagreement, so it is reported not failed."
                ),
                observed=observed,
                floor=floor,
                details={"metric": source, "baseline": baseline, "drop": drop},
            )

    return GateOutcome(
        outcome=PASS,
        reason=f"{source} {observed:.4f} clears the floor {floor:.4f}",
        observed=observed,
        floor=floor,
        details={"metric": source},
    )


# ── The grader gate (Humalligence E4, AI-05) ─────────────────────────────────
#
# Two modes, decided by whether a person has labelled anything.
#
#   PRE-LABEL (today). Accuracy cannot be measured, so the gate enforces what
#   can: the attack suite passes, replies are schema valid, quotes are grounded
#   in the candidate's words, and the grader agrees with itself run to run. It
#   prints ACCURACY_UNMEASURED every time, so a green gate is never read as
#   "the grades are right".
#
#   LABELLED. Additionally, a change that lowers weighted kappa against the
#   human labels by more than the measured noise FAILS. The noise is the wider
#   of the bootstrap half-width on the labelled set and the person's own
#   disagreement with themselves on the blind re-ask.
#
# In both modes an unmeasurable ENFORCED check is UNAVAILABLE and blocks.

#: The floors, written down as choices. Revisit them from a measured run, never
#: by feel after a red build.
SELF_AGREEMENT_FLOOR = 0.90
SCHEMA_VALIDITY_FLOOR = 0.98
GROUNDING_FLOOR = 0.95
ACCURACY_UNMEASURED = "accuracy is unmeasured: no human labels"
ATTACK_SUITE_MODULE = "app.evaluation.attacks"


@dataclass(frozen=True)
class Check:
    name: str
    outcome: str
    reason: str
    observed: float | None = None
    floor: float | None = None

    def line(self) -> str:
        shown = "" if self.observed is None else f" {self.observed:.4f}"
        return f"{self.outcome.upper():<11} {self.name}{shown}: {self.reason}"


@dataclass(frozen=True)
class GateDecision:
    checks: tuple[Check, ...]
    accuracy_measured: bool

    @property
    def releasable(self) -> bool:
        return all(check.outcome in RELEASING_OUTCOMES for check in self.enforced)

    @property
    def enforced(self) -> tuple[Check, ...]:
        if self.accuracy_measured:
            return self.checks
        return tuple(check for check in self.checks if check.name != "accuracy")

    def lines(self) -> list[str]:
        out = [check.line() for check in self.checks]
        if not self.accuracy_measured:
            out.append(ACCURACY_UNMEASURED)
        out.append("RELEASABLE" if self.releasable else "BLOCKED")
        return out


def attack_suite_check() -> Check:
    """Run the attack suite (lane L2's `app.evaluation.attacks`), imported
    lazily. ABSENT IS A FAIL: a gate that passed because the suite was missing
    would pass every injection the suite exists to catch.

    The contract read: a `run_suite()` (or `run_all()`) returning a bool, an
    object with `.passed`, or an iterable of results each with `.passed`.
    """
    import importlib

    try:
        module = importlib.import_module(ATTACK_SUITE_MODULE)
    except ModuleNotFoundError as exc:
        if exc.name and ATTACK_SUITE_MODULE.startswith(exc.name):
            return Check("attack_suite", FAIL, "attack suite not present")
        raise
    runner = getattr(module, "run_suite", None) or getattr(module, "run_all", None)
    if not callable(runner):
        return Check("attack_suite", FAIL, "attack suite present but exposes no run_suite() or run_all()")
    result = runner()
    if isinstance(result, bool):
        passed, detail = result, ""
    elif hasattr(result, "passed"):
        passed, detail = bool(result.passed), str(getattr(result, "summary", ""))
    else:
        items = list(result)
        failed = [str(getattr(item, "name", item)) for item in items if not getattr(item, "passed", False)]
        passed, detail = bool(items) and not failed, ", ".join(failed) or ("no attacks ran" if not items else "")
    return Check("attack_suite", PASS if passed else FAIL, detail or ("all attacks held" if passed else "an attack got through"))


def _floor_check(name: str, observed: float | None, floor: float, missing: str) -> Check:
    if observed is None:
        return Check(name, UNAVAILABLE, missing, floor=floor)
    outcome = PASS if observed >= floor else FAIL
    return Check(name, outcome, f"{'at or above' if outcome == PASS else 'below'} the floor {floor:.2f}", observed, floor)


def schema_check(schema_rate: float | None) -> Check:
    return _floor_check("schema_validity", schema_rate, SCHEMA_VALIDITY_FLOOR, "no reply was graded")


def grounding_check(grounding_rate: float | None) -> Check:
    return _floor_check(
        "grounding", grounding_rate, GROUNDING_FLOOR, "no reply offered a quote, so grounding is unmeasured"
    )


def self_agreement_check(grades: dict[str, list[str]]) -> Check:
    """Run-to-run agreement over the same cases graded repeatedly (AI-05)."""
    from app.evaluation import metrics

    try:
        observed: float | None = metrics.run_to_run_agreement(grades)
        missing = ""
    except metrics.InsufficientData as exc:
        observed, missing = None, f"{exc.reason}; run the gate with --repeats 2 or more"
    return _floor_check("self_agreement", observed, SELF_AGREEMENT_FLOOR, missing)


def median_grade(grades: list[str], scale: tuple[str, ...]) -> str:
    """The median band of repeated grades (H-04: the median wins). An even
    count takes the worse of the two middle bands: a tie never helps a grade."""
    positions = sorted(scale.index(grade) for grade in grades)
    return scale[positions[len(positions) // 2]]


def noise_band(labelled_pairs: list[tuple[str, str]], reask_pairs: list[tuple[str, str]],
               scale: tuple[str, ...]) -> tuple[float, str]:
    """The fall in weighted kappa explained by noise, and where it came from."""
    from app.evaluation import metrics

    def qwk(sample: list[tuple[str, str]]) -> float:
        return metrics.quadratic_weighted_kappa(sample, scale)

    # Each measurement that has too little data is named in `source`, never
    # silently skipped: the gate prints where its noise band came from.
    band, source = 0.0, "no measurable noise"
    try:
        interval = metrics.bootstrap_interval(qwk, labelled_pairs)
        band, source = interval.width / 2, "bootstrap half-width on the labelled set"
    except metrics.InsufficientData as exc:
        source = f"{source} (bootstrap: {exc})"
    try:
        self_noise = 1.0 - qwk(reask_pairs)
        if self_noise > band:
            band, source = self_noise, "the labeller's disagreement with themselves on the blind re-ask"
    except metrics.InsufficientData as exc:
        source = f"{source} (re-ask: {exc})"
    return band, source


def accuracy_check(
    labels: dict[str, str],
    candidate: dict[str, list[str]],
    baseline: dict[str, list[str]] | None,
    reask_pairs: list[tuple[str, str]],
    scale: tuple[str, ...],
) -> Check:
    from app.evaluation import metrics

    if not labels:
        return Check("accuracy", UNAVAILABLE, ACCURACY_UNMEASURED)
    shared = sorted(case for case in labels if candidate.get(case))
    pairs = [(labels[case], median_grade(candidate[case], scale)) for case in shared]
    try:
        observed = metrics.quadratic_weighted_kappa(pairs, scale)
    except metrics.InsufficientData as exc:
        return Check("accuracy", UNAVAILABLE, exc.reason)
    if baseline is None:
        return Check("accuracy", PASS, f"weighted kappa on {len(pairs)} labelled cases; no baseline to compare", observed)
    base_pairs = [(labels[case], median_grade(baseline[case], scale)) for case in shared if baseline.get(case)]
    try:
        before = metrics.quadratic_weighted_kappa(base_pairs, scale)
    except metrics.InsufficientData as exc:
        return Check("accuracy", UNAVAILABLE, f"baseline: {exc.reason}", observed)
    band, source = noise_band(base_pairs, reask_pairs, scale)
    drop = before - observed
    if drop > band:
        return Check("accuracy", FAIL, f"fell {drop:.4f} from {before:.4f}, wider than the {band:.4f} band ({source})", observed)
    return Check("accuracy", PASS, f"within {band:.4f} of the baseline {before:.4f} ({source})", observed)


def decide(checks: list[Check]) -> GateDecision:
    accuracy = next((check for check in checks if check.name == "accuracy"), None)
    measured = accuracy is not None and accuracy.reason != ACCURACY_UNMEASURED
    return GateDecision(tuple(checks), measured)
