"""Every test checks something.

A test function whose body holds no `assert`, no `raise`, no `pytest.raises`
or `pytest.warns`, and calls no checking helper passes whatever the code does.
That is the cheapest way for a suite to look stronger than it is, so it is
found statically here, once per run, in well under a second.

`MAY_ONLY_NOT_RAISE` declares the tests whose whole claim is "this does not
raise" (an exception fails them, which is a real check). Each entry is a
declaration, not a loophole: an entry that gains an assertion is STALE and
fails, so the list only shrinks.
"""
from __future__ import annotations

import ast
import pathlib

TESTS = pathlib.Path(__file__).resolve().parent

#: Calls that check, by name. A helper named for what it checks counts.
_CHECKING_CALLS = frozenset({"raises", "warns", "fail", "deprecated_call"})
_CHECKING_PREFIXES = ("assert", "_assert", "check", "_check", "expect", "_expect",
                      "require", "_require", "verify", "_verify")

#: Tests whose claim is that a call completes without raising.
MAY_ONLY_NOT_RAISE: frozenset[str] = frozenset(
    {
        "test_authenticity_multiplier_and_number_scan.py::test_paths_reach_through_the_shapes_the_scan_opens",
        "test_coding_tables.py::test_the_constraint_leaves_legacy_rows_and_other_formats_alone",
        "test_db_enum_parity.py::test_a_row_carrying_the_current_provider_can_actually_be_stored",
        "test_interview_telemetry.py::test_record_turn_never_raises",
        "test_interview_telemetry.py::test_emit_summary_never_raises",
        "test_mailbox_gmail.py::test_revoke_already_invalid_token_is_success",
        "test_mailbox_graph.py::test_stop_watch_tolerates_missing_subscription",
        "test_object_storage.py::test_delete_never_raises",
        "test_owner.py::test_ensure_allows_the_real_owner",
        "test_owner.py::test_ensure_allows_ordinary_staff_creation",
        "test_owner.py::test_orm_guard_allows_the_real_owner",
        "test_owner.py::test_orm_guard_ignores_non_super_admin_rows",
        "test_parameter_store_loader.py::test_no_path_reads_nothing",
        "test_privilege_escalation.py::test_the_rank_rule_still_admits_the_tier_beneath",
        "test_rbac_cardinality.py::test_a_disabled_super_admin_leaves_the_seat_free",
        "test_skills_contract_migration.py::test_the_migration_round_trips",
        "test_yukti_migration.py::test_the_upgrade_backfills_and_corrects_only_what_it_should",
    }
)


def _checks(node: ast.AST) -> bool:
    for child in ast.walk(node):
        if isinstance(child, (ast.Assert, ast.Raise)):
            return True
        if isinstance(child, ast.Call):
            func = child.func
            name = (
                func.attr if isinstance(func, ast.Attribute)
                else func.id if isinstance(func, ast.Name)
                else ""
            )
            if name in _CHECKING_CALLS or name.lower().startswith(_CHECKING_PREFIXES):
                return True
    return False


def unchecked_tests(source: str, filename: str) -> list[str]:
    """`file::test` for every test function in `source` that checks nothing.

    A module-level helper that checks counts when the test calls it by name.
    """
    tree = ast.parse(source, filename=filename)
    helpers = {
        n.name for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not n.name.startswith("test")
        and _checks(n)
    }
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not node.name.startswith("test_") or _checks(node):
            continue
        called = {
            c.func.id for c in ast.walk(node)
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
        }
        if not called & helpers:
            found.append(f"{filename}::{node.name}")
    return found


def _suite() -> list[str]:
    found: list[str] = []
    for path in sorted(TESTS.glob("test_*.py")):
        found += unchecked_tests(path.read_text(encoding="utf-8"), path.name)
    return found


def test_every_test_checks_something() -> None:
    unchecked = sorted(set(_suite()) - MAY_ONLY_NOT_RAISE)
    assert not unchecked, (
        "these tests assert nothing, raise nothing and call no checking helper, "
        "so they pass whatever the code does. Add the assertion the test exists "
        "for, or, if its whole claim is that the call does not raise, declare it "
        f"in MAY_ONLY_NOT_RAISE: {unchecked}"
    )


def test_the_declarations_are_not_stale() -> None:
    stale = sorted(MAY_ONLY_NOT_RAISE - set(_suite()))
    assert not stale, (
        f"these declared tests now check something or no longer exist; remove "
        f"them from MAY_ONLY_NOT_RAISE so the list only shrinks: {stale}"
    )


def test_the_detector_detects() -> None:
    """Positive and negative controls, so a broken detector cannot pass."""
    source = (
        "import pytest\n"
        "def _assert_ok(x):\n    assert x\n"
        "def test_nothing():\n    x = 1\n"
        "async def test_awaits_nothing_checked():\n    await f()\n"
        "def test_asserts():\n    assert 1\n"
        "def test_raises():\n    with pytest.raises(ValueError):\n        int('x')\n"
        "def test_helper():\n    _assert_ok(1)\n"
    )
    assert unchecked_tests(source, "m.py") == [
        "m.py::test_nothing",
        "m.py::test_awaits_nothing_checked",
    ]


def test_the_sweep_reads_the_suite() -> None:
    assert len(list(TESTS.glob("test_*.py"))) > 400
