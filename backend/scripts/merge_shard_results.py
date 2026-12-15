"""Check that the shards together ran exactly the suite, and skipped what is declared.

    python scripts/merge_shard_results.py --expected 9178 shards/*/junit.xml

Fails when the shards' test total differs from the collected total, and when the
union of their skips differs from docs/operations/SKIPS.md. A test lost to a
shard boundary must turn the build red, never pass by omission.
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import xml.etree.ElementTree as ET

BACKEND = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from tests.test_skip_inventory import _ROW, SKIPS_DOC, _normalise, parse_declared  # noqa: E402


def totals(reports: list[pathlib.Path]) -> tuple[int, int]:
    tests = skipped = 0
    for report in reports:
        suite = ET.parse(report).getroot()
        suite = suite if suite.tag == "testsuite" else suite.find("testsuite")
        tests += int(suite.get("tests", 0))
        skipped += int(suite.get("skipped", 0))
    return tests, skipped


def observed_skips(dumps: list[pathlib.Path]) -> set[str]:
    found: set[str] = set()
    for dump in dumps:
        for line in dump.read_text(encoding="utf-8").splitlines():
            match = _ROW.match(line.strip())
            if match:
                found.add(_normalise(match.group("test")))
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected", type=int, required=True, help="tests collected over the whole suite")
    parser.add_argument("junit", nargs="+", type=pathlib.Path)
    args = parser.parse_args(argv)

    problems: list[str] = []
    tests, skipped = totals(args.junit)
    print(f"shards ran {tests} tests, {skipped} skipped; the suite collects {args.expected}")
    if tests != args.expected:
        problems.append(f"the shards ran {tests} tests, the whole suite collects {args.expected}")

    declared = set(parse_declared(SKIPS_DOC.read_text(encoding="utf-8")))
    seen = observed_skips([p.with_name("skips.md") for p in args.junit])
    for nodeid in sorted(seen - declared):
        problems.append(f"NEW SKIP, not declared in docs/operations/SKIPS.md: {nodeid}")
    for nodeid in sorted(declared - seen):
        problems.append(f"DECLARED SKIP THAT DID NOT HAPPEN: {nodeid}")

    for problem in problems:
        print(f"::error::{problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
