"""GEPA-style prompt optimisation (Humalligence P1): the loop improves on the
fake, keeps placeholders, chooses on held-out, and never activates."""
from __future__ import annotations

import asyncio
import hashlib
import json

import pytest

from app.evaluation import gepa, golden

CASES = golden.load_judged_set(golden.SET_REASONING, golden.SYNTHETIC_VERSION).cases[:30]


def _prompts_digest() -> str:
    h = hashlib.sha256()
    for path in sorted(gepa.PROMPTS_ROOT.glob("*")):
        if path.is_file():
            h.update(path.name.encode() + path.read_bytes())
    return h.hexdigest()


def test_the_split_is_deterministic_and_disjoint() -> None:
    train, held = gepa.split(CASES)
    assert len(held) == 9 and len(train) == 21
    assert not {c.case_id for c in train} & {c.case_id for c in held}
    assert gepa.split(CASES) == (train, held)


def test_the_pareto_front_keeps_a_candidate_best_on_one_case() -> None:
    a = gepa.Candidate("a", "a", None, {"x": 1.0, "y": 0.0, "z": 0.0})
    b = gepa.Candidate("b", "b", None, {"x": 0.5, "y": 0.9, "z": 0.9})
    c = gepa.Candidate("c", "c", None, {"x": 0.4, "y": 0.8, "z": 0.8})
    assert [x.id for x in gepa.pareto_front([a, b, c])] == ["a", "b"]


def test_the_loop_improves_on_held_out_with_the_fake() -> None:
    train, held = gepa.split(CASES)
    evaluate, reflect = gepa.fake_model()
    result = asyncio.run(gepa.optimise("Grade the answer. $x", train, held, evaluate, reflect, iterations=6))
    seed = result.pool[0]
    assert result.held_out[result.best.id] > result.held_out[seed.id]
    assert gepa.placeholders(result.best.text) == {"x"}


def test_a_child_that_drops_a_placeholder_is_refused() -> None:
    train, held = gepa.split(CASES)
    evaluate, _ = gepa.fake_model()

    async def careless(text, feedback):
        return "Rule 1: a rewrite that lost its placeholder."

    result = asyncio.run(gepa.optimise("Grade. $x", train, held, evaluate, careless, iterations=3))
    assert len(result.pool) == 1 and result.rejected.get("placeholders changed")


def test_a_prompt_optimised_on_ai_labels_is_saved_and_never_activated(tmp_path) -> None:
    before = _prompts_digest()
    path = gepa.dry_run("answer_scoring", root=tmp_path)
    assert path.is_relative_to(tmp_path)
    manifest = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert manifest["activation"] == "never" and manifest["label_source"] == gepa.LABELS_AI
    text = path.read_text(encoding="utf-8")
    current = gepa.registry_version("assessment_answer_scoring")
    assert text.startswith(f"# version: {current + 1}\n")
    assert _prompts_digest() == before, "the optimiser wrote into app/prompts"


@pytest.mark.parametrize(
    ("labels", "gate", "expected"),
    [(gepa.LABELS_AI, True, "never"), (gepa.LABELS_HUMAN, False, "blocked_by_gate"),
     (gepa.LABELS_HUMAN, True, "eligible_for_review")],
)
def test_activation_needs_human_labels_and_a_passing_gate(tmp_path, labels, gate, expected) -> None:
    train, held = gepa.split(CASES)
    evaluate, reflect = gepa.fake_model()
    result = asyncio.run(gepa.optimise("Grade. $x", train, held, evaluate, reflect, iterations=2))
    path = gepa.save_candidate("rubric_writing", result, label_source=labels, gate_releasable=gate, root=tmp_path)
    assert json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["activation"] == expected
