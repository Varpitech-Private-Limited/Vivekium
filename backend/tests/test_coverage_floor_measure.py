"""The branch floor counts covered branches, not partially covered lines (audit TEST-02)."""

import importlib.util
import pathlib
import sys

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "check-coverage-floors.py"
spec = importlib.util.spec_from_file_location("check_coverage_floors", SCRIPT)
floors = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = floors  # dataclasses resolve annotations through sys.modules
spec.loader.exec_module(floors)


def _file(statements, missing, branches, covered, partial):
    return {
        "summary": {
            "num_statements": statements,
            "missing_lines": missing,
            "num_branches": branches,
            "covered_branches": covered,
            "num_partial_branches": partial,
        }
    }


def test_a_file_whose_branches_are_mostly_untaken_fails_even_with_no_partial_lines():
    # Ten branches, one taken. The untested arms sit in blocks that were never
    # entered, so no line is "partial": the old ratio reported 100 percent.
    report = {"files": {"app/services/miti/a.py": _file(100, 0, 10, 1, 0)}}
    miti = next(m for m in floors.measure(report) if m.package.name == "miti")
    assert miti.branch_percent == 10.0
    assert not miti.ok


def test_a_fully_covered_package_passes():
    report = {"files": {"app/services/miti/a.py": _file(100, 0, 10, 10, 0)}}
    miti = next(m for m in floors.measure(report) if m.package.name == "miti")
    assert miti.ok


def test_a_report_only_package_prints_a_low_figure_but_fails_when_its_paths_drift():
    # TEST-03: money, auth and tenancy are measured without a guessed floor.
    low = {"files": {"app/services/credits.py": _file(100, 90, 10, 1, 0)}}
    billing = next(m for m in floors.measure(low) if m.package.name == "billing")
    assert billing.package.floor is None and billing.ok and billing.line_percent == 10.0
    drifted = next(m for m in floors.measure({"files": {}}) if m.package.name == "billing")
    assert not drifted.ok
