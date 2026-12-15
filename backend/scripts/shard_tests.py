"""Split the backend test files into balanced shards, one set per CI job.

    python scripts/shard_tests.py --shard 2 --of 4      # files for shard 2

Whole files stay together, so the order inside a file never changes. Files are
placed longest first on the lightest shard. Weight is the recorded duration in
`tests/shard_durations.json` (seconds per file; `scripts/shard_tests.py
--record junit.xml...` rewrites it from the shards' JUnit reports), and a file
with no record weighs its size in bytes scaled to the median seconds per byte.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
import xml.etree.ElementTree as ET

BACKEND = pathlib.Path(__file__).resolve().parents[1]
TESTS = BACKEND / "tests"
DURATIONS = TESTS / "shard_durations.json"
# Runs as its own CI job (the golden journey), so no shard repeats it.
EXCLUDED = {"tests/test_golden_journey.py"}


def test_files() -> list[str]:
    found = (p.relative_to(BACKEND).as_posix() for p in TESTS.glob("test_*.py"))
    return sorted(f for f in found if f not in EXCLUDED)


def weights(files: list[str], recorded: dict[str, float]) -> dict[str, float]:
    sizes = {f: (BACKEND / f).stat().st_size for f in files}
    pairs = [recorded[f] / sizes[f] for f in files if recorded.get(f) and sizes[f]]
    per_byte = statistics.median(pairs) if pairs else 1.0
    return {f: recorded.get(f) or sizes[f] * per_byte for f in files}


def shards(files: list[str], count: int, recorded: dict[str, float]) -> list[list[str]]:
    weight = weights(files, recorded)
    bins: list[list[str]] = [[] for _ in range(count)]
    load = [0.0] * count
    for f in sorted(files, key=lambda f: (-weight[f], f)):
        i = load.index(min(load))
        bins[i].append(f)
        load[i] += weight[f]
    return [sorted(b) for b in bins]


def record(reports: list[str]) -> dict[str, float]:
    seconds: dict[str, float] = {}
    for report in reports:
        for case in ET.parse(report).iter("testcase"):
            module = case.get("classname", "").split(".")
            path = f"tests/{module[1]}.py" if len(module) > 1 and module[0] == "tests" else ""
            if path:
                seconds[path] = seconds.get(path, 0.0) + float(case.get("time", 0))
    return {k: round(v, 1) for k, v in sorted(seconds.items())}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shard", type=int)
    parser.add_argument("--of", type=int, default=4)
    parser.add_argument("--record", nargs="+", metavar="JUNIT_XML")
    args = parser.parse_args(argv)
    if args.record:
        DURATIONS.write_text(json.dumps(record(args.record), indent=1) + "\n", encoding="utf-8")
        return 0
    if not args.shard or not 1 <= args.shard <= args.of:
        parser.error("--shard must be between 1 and --of")
    recorded = json.loads(DURATIONS.read_text(encoding="utf-8")) if DURATIONS.exists() else {}
    print("\n".join(shards(test_files(), args.of, recorded)[args.shard - 1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
