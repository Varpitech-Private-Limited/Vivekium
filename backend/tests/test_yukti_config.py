"""Yukti's fixed five-part structure: exact, summing to 100, and backend only.

Owner decision D2: the parts and their weights live only in backend
configuration; recruiters cannot see, edit or re-prioritise them. Register
S-21 fixed the five parts at 45/15/20/15/5 and took the application answers
out of the score. These tests pin the structure, sweep the retired six-part
path away, and walk the import graph of the recruiter-facing packages.
"""
from __future__ import annotations

import ast
import pathlib

import pytest

from app.services.yukti import config

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


def test_the_five_parts_are_exactly_the_owner_structure() -> None:
    assert config.COMPONENTS == (
        "must_have_evidenced",
        "nice_to_have_evidenced",
        "experience_level",
        "role_fit",
        "company_need_fit",
    )


def test_the_weights_are_the_owner_s21_weights() -> None:
    assert dict(config.COMPONENT_WEIGHTS) == {
        "must_have_evidenced": 45,
        "nice_to_have_evidenced": 15,
        "role_fit": 20,
        "experience_level": 15,
        "company_need_fit": 5,
    }
    assert config.WEIGHTS_VERSION == "S-21"


def test_the_six_part_path_is_gone() -> None:
    """S-21 sweep: no application-answer part, no value tables, no module."""
    for name in (
        "COMPONENT_VALIDATION",
        "MODEL_COMPONENTS",
        "VALIDATION_SUBWEIGHTS",
        "VALIDATION_VALUES",
        "VALIDATION_PARTS",
        "EXCLUDED_NOT_ANSWERED",
    ):
        assert not hasattr(config, name), name
    yukti = APP / "services" / "yukti"
    assert not (yukti / "validation_fit.py").exists()
    offenders = [
        path.name for path in yukti.rglob("*.py") if "validation_fit" in path.read_text(encoding="utf-8")
    ]
    assert not offenders, offenders


def test_the_tables_cannot_be_edited_at_runtime() -> None:
    with pytest.raises(TypeError):
        config.COMPONENT_WEIGHTS[config.COMPONENT_ROLE_FIT] = 99  # type: ignore[index]


def test_the_import_check_refuses_a_structure_that_does_not_add_up(monkeypatch) -> None:
    """The module-level check is the enforcement; prove it bites."""
    monkeypatch.setattr(
        config,
        "COMPONENT_WEIGHTS",
        {**config.COMPONENT_WEIGHTS, config.COMPONENT_ROLE_FIT: 21},
    )
    with pytest.raises(RuntimeError, match="sum to 100"):
        config._check()
    monkeypatch.setattr(
        config,
        "COMPONENT_WEIGHTS",
        {**dict(config.COMPONENT_WEIGHTS), "validation_fit": 0},
    )
    with pytest.raises(RuntimeError, match="exactly the five parts"):
        config._check()


def test_verdicts_are_three_words_worth_one_half_and_nothing() -> None:
    assert config.VERDICTS == ("strong", "some", "none")
    assert dict(config.VERDICT_VALUES) == {"strong": 1.0, "some": 0.5, "none": 0.0}


def test_limits_are_the_documented_ones() -> None:
    assert config.TASK_TYPE == "yukti_matching"
    assert config.PROMPT_NAME == "yukti_matching_system"
    assert config.MAX_TAG_WORDS == 5
    assert config.MIN_QUOTE_WORDS >= 3
    # AI-03: one resume per call, so no applicant can steer another's verdicts.
    assert config.BATCH_SIZE == 1
    assert config.STATUSES == ("pending", "scored", "not_assessed", "legacy")


def _imports(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def test_no_recruiter_facing_module_imports_the_structure() -> None:
    """D2: the parts and weights never cross an API boundary. A route or a
    schema that imported them is the first step towards serialising them."""
    roots = [APP / "api", APP / "schemas"]
    for root in roots:
        assert root.is_dir(), f"{root} is missing, so the sweep would pass vacuously"
    offenders = [
        str(path.relative_to(APP))
        for root in roots
        for path in root.rglob("*.py")
        if any(
            name == "app.services.yukti.config"
            or name.startswith("app.services.yukti.config.")
            for name in _imports(path)
        )
    ]
    assert not offenders, offenders
