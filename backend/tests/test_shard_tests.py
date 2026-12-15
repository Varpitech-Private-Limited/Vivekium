"""The CI shards must together hold every test file exactly once."""
from __future__ import annotations

import importlib.util
import pathlib

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "shard_tests.py"
spec = importlib.util.spec_from_file_location("shard_tests", SCRIPT)
shard_tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shard_tests)


def test_every_test_file_lands_in_exactly_one_shard():
    files = shard_tests.test_files()
    shards = shard_tests.shards(files, 4, {})
    placed = [f for shard in shards for f in shard]
    assert sorted(placed) == files and len(set(placed)) == len(files)
    assert len(files) > 400, "the file list is suspiciously short"


def test_the_golden_journey_is_not_in_any_shard():
    assert "tests/test_golden_journey.py" not in shard_tests.test_files()


def test_recorded_durations_balance_the_shards_and_are_deterministic():
    files = shard_tests.test_files()
    recorded = {f: float(1 + i % 7) for i, f in enumerate(files)}
    first = shard_tests.shards(files, 4, recorded)
    assert first == shard_tests.shards(files, 4, recorded)
    loads = [sum(recorded[f] for f in shard) for shard in first]
    assert max(loads) - min(loads) <= 7


def test_a_file_with_no_record_still_gets_a_weight():
    files = shard_tests.test_files()
    weight = shard_tests.weights(files, {files[0]: 5.0})
    assert all(weight[f] > 0 for f in files)
