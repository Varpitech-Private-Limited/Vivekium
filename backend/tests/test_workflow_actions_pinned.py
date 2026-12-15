"""Every action a workflow uses is pinned to a full commit SHA (rebuild task 2.12).

A tag can be moved to other code after review; a 40-character commit cannot.
Local actions (`./...`) are part of this repository and need no pin.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOWS = sorted(
    [*(ROOT / ".github" / "workflows").glob("*.y*ml"), *(ROOT / ".github" / "actions").glob("*/action.y*ml")]
)

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^\s'\"#]+)", re.MULTILINE)
PINNED = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[^@]+)?@[0-9a-f]{40}$")


def test_there_are_workflows_to_check() -> None:
    assert len(WORKFLOWS) >= 6, [p.name for p in WORKFLOWS]
    assert any(p.parent.parent.name == "actions" for p in WORKFLOWS), "local actions are not covered"


def test_every_uses_is_local_or_pinned_by_commit() -> None:
    found = 0
    offenders = []
    for path in WORKFLOWS:
        for ref in USES.findall(path.read_text(encoding="utf-8")):
            found += 1
            if not (ref.startswith("./") or PINNED.match(ref)):
                offenders.append(f"{path.parent.name}/{path.name}: {ref}")
    assert found, "no `uses:` found; this test would pass vacuously"
    assert not offenders, "actions not pinned to a 40-character commit SHA:\n" + "\n".join(offenders)


def test_the_detector_detects() -> None:
    sample = "      - uses: actions/checkout@v4\n      - uses: a/b@" + "a" * 40 + " # v1\n"
    refs = USES.findall(sample)
    assert refs == ["actions/checkout@v4", "a/b@" + "a" * 40]
    assert not PINNED.match(refs[0]) and PINNED.match(refs[1])
