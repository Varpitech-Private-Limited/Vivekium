"""Reflective prompt evolution with a Pareto front over cases (Humalligence P1).

    python -m app.evaluation.gepa --dry-run --target answer_scoring

The method of GEPA (Agrawal et al., arXiv 2507.19457), kept small:

  1. Score the seed prompt on every TRAIN case.
  2. Each step, pick a parent from the PARETO FRONT: the candidates that are
     best on at least one train case, so a prompt that is the only one to get
     some case right survives even with a worse average.
  3. Run the parent on a minibatch, collect the per-case feedback (what went
     wrong, in words), and ask a REFLECTION model to rewrite the prompt.
  4. Keep the child only if it beats the parent on that minibatch; then score
     it on every train case and add it to the pool.
  5. At the end, choose by the mean on the HELD-OUT split, never on train.

Model calls are injected (`evaluate`, `reflect`): offline only, the Astra tier's
`prompt_optimisation` task for the lead's later live run. The dry run uses fakes.

A CANDIDATE IS NEVER ACTIVATED HERE
-----------------------------------
The best candidate is SAVED as a new prompt version in the registry's format
(`# version: N` header) under `evaluation/prompt_candidates/<prompt>/`, with a
manifest. Nothing writes to `app/prompts/`. A candidate optimised on labels a
model made is marked `activation: never`: a prompt tuned to agree with a model
measures agreement with that model. One optimised on human labels that passes
the release gate is `eligible_for_review`; a person still copies it in by hand,
bumps the version and runs the suite.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import re
import sys
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from app.evaluation import golden

#: What can be optimised, and the registry prompt each one evolves.
TARGETS: dict[str, str] = {
    "answer_scoring": "assessment_answer_scoring",
    "rubric_writing": "interview_write_rubric",
    "yukti": "yukti_matching_system",
}
CANDIDATES_ROOT = Path(__file__).resolve().parent / "prompt_candidates"
PROMPTS_ROOT = Path(__file__).resolve().parents[1] / "prompts"
LABELS_HUMAN = "human"
LABELS_AI = "ai"
EM_DASH = chr(8212)
_PLACEHOLDER = re.compile(r"\$(?:\{(\w+)\}|(\w+))")

#: (prompt text, case) -> (score in [0, 1], feedback in words).
Evaluate = Callable[[str, golden.JudgedCase], Awaitable[tuple[float, str]]]
#: (prompt text, feedback lines) -> a rewritten prompt text.
Reflect = Callable[[str, list[str]], Awaitable[str]]


@dataclass
class Candidate:
    id: str
    text: str
    parent: str | None
    train: dict[str, float] = field(default_factory=dict)

    @property
    def train_mean(self) -> float:
        return sum(self.train.values()) / len(self.train) if self.train else 0.0


@dataclass
class Result:
    best: Candidate
    pool: list[Candidate]
    held_out: dict[str, float]
    proposals: int
    rejected: dict[str, int]


def _id(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def placeholders(text: str) -> set[str]:
    return {a or b for a, b in _PLACEHOLDER.findall(text) if (a or b)}


def split(cases: Sequence[golden.JudgedCase], held_out_share: float = 0.3, seed: int = 0) -> tuple[list[golden.JudgedCase], list[golden.JudgedCase]]:
    """A deterministic train and held-out split."""
    ordered = sorted(cases, key=lambda c: c.case_id)
    random.Random(seed).shuffle(ordered)
    cut = max(1, round(len(ordered) * held_out_share))
    return ordered[cut:], ordered[:cut]


def pareto_front(pool: Sequence[Candidate]) -> list[Candidate]:
    """Every candidate that is best (ties included) on at least one train case."""
    front: dict[str, Candidate] = {}
    cases = set().union(*(c.train for c in pool)) if pool else set()
    for case in cases:
        top = max(c.train.get(case, 0.0) for c in pool)
        for candidate in pool:
            if candidate.train.get(case, 0.0) == top:
                front[candidate.id] = candidate
    return [front[key] for key in sorted(front)] or list(pool)


async def _score(evaluate: Evaluate, text: str, cases: Sequence[golden.JudgedCase]) -> tuple[dict[str, float], list[str]]:
    scores: dict[str, float] = {}
    feedback: list[str] = []
    for case in cases:
        score, words = await evaluate(text, case)
        scores[case.case_id] = float(score)
        if score < 1.0 and words:
            feedback.append(f"{case.case_id}: {words}")
    return scores, feedback


def _admissible(seed: str, child: str) -> str | None:
    """Why a proposed prompt is refused, or None. A child that drops or adds a
    `$placeholder` would break `registry.render`; an em dash breaks rule 7."""
    if not child.strip():
        return "empty"
    if placeholders(child) != placeholders(seed):
        return "placeholders changed"
    if EM_DASH in child:
        return "em dash"
    return None


async def optimise(
    seed_text: str,
    train: Sequence[golden.JudgedCase],
    held_out: Sequence[golden.JudgedCase],
    evaluate: Evaluate,
    reflect: Reflect,
    *,
    iterations: int = 8,
    minibatch: int = 4,
    seed: int = 0,
) -> Result:
    if not train or not held_out:
        raise ValueError("optimisation needs both a train and a held-out split")
    rng = random.Random(seed)
    root = Candidate(_id(seed_text), seed_text, None)
    root.train, _ = await _score(evaluate, seed_text, train)
    pool = [root]
    rejected: dict[str, int] = {}
    proposals = 0
    for _ in range(iterations):
        front = pareto_front(pool)
        parent = rng.choice(front)
        batch = rng.sample(list(train), min(minibatch, len(train)))
        before, feedback = await _score(evaluate, parent.text, batch)
        if not feedback:
            continue  # nothing to learn from on this minibatch
        proposals += 1
        child_text = await reflect(parent.text, feedback)
        why = _admissible(seed_text, child_text)
        if why is None and any(c.text == child_text for c in pool):
            why = "duplicate"
        if why is not None:
            rejected[why] = rejected.get(why, 0) + 1
            continue
        after, _ = await _score(evaluate, child_text, batch)
        if sum(after.values()) <= sum(before.values()):
            rejected["no minibatch gain"] = rejected.get("no minibatch gain", 0) + 1
            continue
        child = Candidate(_id(child_text), child_text, parent.id)
        child.train, _ = await _score(evaluate, child_text, train)
        pool.append(child)
    held: dict[str, float] = {}
    for candidate in pool:
        scores, _ = await _score(evaluate, candidate.text, held_out)
        held[candidate.id] = sum(scores.values()) / len(scores)
    best = max(pool, key=lambda c: (held[c.id], -pool.index(c)))
    return Result(best, pool, held, proposals, rejected)


def registry_version(prompt_name: str) -> int:
    """The `# version: N` the registry file declares today (1 when absent)."""
    text = (PROMPTS_ROOT / f"{prompt_name}.txt").read_text(encoding="utf-8")
    match = re.search(r"^#\s*version:\s*(\d+)\s*$", text, re.MULTILINE)
    return int(match.group(1)) if match else 1


def save_candidate(
    target: str,
    result: Result,
    *,
    label_source: str,
    gate_releasable: bool,
    root: Path = CANDIDATES_ROOT,
    note: str = "",
) -> Path:
    """Write the best candidate as a NEW prompt version beside its manifest.
    Never under `app/prompts/`. Returns the prompt file's path."""
    if label_source not in (LABELS_HUMAN, LABELS_AI):
        raise ValueError(f"label_source must be {LABELS_HUMAN!r} or {LABELS_AI!r}")
    prompt = TARGETS[target]
    version = registry_version(prompt) + 1
    best = result.best
    folder = root / prompt
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"v{version}-{best.id}.txt"
    if label_source == LABELS_AI:
        activation = "never"
        why = "optimised on labels a model made; a prompt tuned to agree with a model is never activated"
    elif not gate_releasable:
        activation = "blocked_by_gate"
        why = "the release gate did not pass on this candidate"
    else:
        activation = "eligible_for_review"
        why = "human labels and a passing gate; a person copies it into app/prompts by hand"
    header = [
        f"# version: {version}",
        f"# GEPA candidate for {prompt} (target {target}), parent {best.parent or 'seed'}.",
        f"# Labels: {label_source}. Activation: {activation}. Not loaded by the registry.",
    ]
    path.write_text("\n".join(header) + "\n" + best.text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    manifest = {
        "target": target, "prompt": prompt, "version": version, "candidate": best.id,
        "parent": best.parent, "label_source": label_source, "gate_releasable": gate_releasable,
        "activation": activation, "why": why, "train_mean": round(best.train_mean, 4),
        "held_out_mean": round(result.held_out[best.id], 4), "pool": len(result.pool),
        "proposals": result.proposals, "rejected": result.rejected, "note": note,
    }
    path.with_suffix(".json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return path


# ── The dry run ──────────────────────────────────────────────────────────────


def fake_model() -> tuple[Evaluate, Reflect]:
    """A stand-in that rewards a prompt for each distinct rule it states, up to
    three, and a reflection that adds one rule per call. Proves the loop moves
    and the save path is right; it says nothing about any real prompt."""
    async def evaluate(text: str, case: golden.JudgedCase) -> tuple[float, str]:
        rules = len(set(re.findall(r"^Rule \d+:", text, re.MULTILINE)))
        need = 1 + int(hashlib.sha256(case.case_id.encode()).hexdigest()[:2], 16) % 3
        return (1.0, "") if rules >= need else (rules / need, f"needs {need - rules} more rule(s)")

    async def reflect(text: str, feedback: list[str]) -> str:
        rules = len(re.findall(r"^Rule \d+:", text, re.MULTILINE))
        return text.rstrip("\n") + f"\nRule {rules + 1}: address the feedback on {len(feedback)} case(s).\n"

    return evaluate, reflect


def dry_run(target: str, root: Path = CANDIDATES_ROOT) -> Path:
    from app.prompts import registry

    seed_text = registry.load(TARGETS[target]).text
    cases = golden.load_judged_set(golden.SET_REASONING, golden.SYNTHETIC_VERSION).cases[:30]
    train, held = split(cases)
    evaluate, reflect = fake_model()
    result = asyncio.run(optimise(seed_text, train, held, evaluate, reflect, iterations=6))
    # The fake's "labels" are a model's in effect: never activated.
    return save_candidate(target, result, label_source=LABELS_AI, gate_releasable=False, root=root,
                          note="dry run with the fake model")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--target", choices=sorted(TARGETS), default="answer_scoring")
    parser.add_argument("--dry-run", action="store_true", required=True,
                        help="the only mode here; the live run is wired by the lead")
    parser.add_argument("--out", type=Path, default=CANDIDATES_ROOT)
    args = parser.parse_args(argv)
    path = dry_run(args.target, args.out)
    print(f"saved {path} (never activated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

