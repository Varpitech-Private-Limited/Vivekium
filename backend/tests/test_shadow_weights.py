"""The shadow weight model (Humalligence Y4): monotone, fitted on fixtures,
"not enough data" below the floor, and walled off from ranking."""
from __future__ import annotations

import ast
import pathlib
import random

from app.evaluation import shadow_weights as sw
from app.import_graph import reachable_modules

MODULE = pathlib.Path(sw.__file__)
APP = MODULE.parents[1]


def _decisions(n: int = 200):
    """Recruiters move a candidate forward when the must-have part is strong;
    company need is noise, and nice-to-have runs AGAINST the decision, which a
    monotone model must answer with a zero weight, never a negative one."""
    rng = random.Random(7)
    out = []
    for _ in range(n):
        parts = {p: rng.choice((0.0, 0.5, 1.0)) for p in sw.PARTS}
        forward = parts["must_have_evidenced"] >= 0.5 and parts["nice_to_have_evidenced"] < 1.0
        out.append(sw.Decision(parts, forward))
    return out


def test_the_fit_is_monotone_and_finds_the_part_that_decides() -> None:
    result = sw.report(_decisions())
    assert result["status"] == "fitted"
    weights = result["weights"]
    assert all(w >= 0 for w in weights.values())
    assert max(weights, key=weights.get) == "must_have_evidenced"
    assert weights["nice_to_have_evidenced"] == 0.0
    assert result["owner_shares"]["must_have_evidenced"] == 45


def test_below_the_floor_or_one_sided_is_not_enough_data() -> None:
    assert sw.report(_decisions(20))["status"] == sw.NOT_ENOUGH
    one_sided = [sw.Decision({p: 1.0 for p in sw.PARTS}, True)] * 80
    assert sw.report(one_sided)["reason"] == "only one kind of decision"


def test_it_imports_nothing_from_the_product() -> None:
    names = set()
    for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
        elif isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
    assert not [n for n in names if n.startswith("app.")], names


def test_nothing_in_the_product_imports_it_and_no_route_or_worker_reaches_it() -> None:
    offenders = []
    for path in (APP / "services").rglob("*.py"):
        if "shadow_weights" in path.read_text(encoding="utf-8"):
            offenders.append(str(path))
    assert not offenders, offenders
    assert "app.evaluation.shadow_weights" not in reachable_modules()
