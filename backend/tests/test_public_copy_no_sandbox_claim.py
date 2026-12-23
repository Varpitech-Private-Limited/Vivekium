"""The public site makes no claim that candidate code is executed.

The landing package of 2026-09 had written "Coding run in a sandbox" into the
hero, the features, how it works and the pricing card, for a capability that
was never provisioned. A sentence on the marketing site is a promise to a
buyer. Code is checked for syntax and reviewed by AI, never run (W-89), and
the sandbox is deleted (`tests/test_code_execution_removed.py`).
"""
from __future__ import annotations

import pathlib
import re

from tests.removal_sweep import sweep

BACKEND = pathlib.Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"

PUBLIC_ROOTS = [
    FRONTEND / "app" / "(public)",
    FRONTEND / "app" / "page.tsx",
    FRONTEND / "app" / "layout.tsx",
    FRONTEND / "app" / "opengraph-image.tsx",
    FRONTEND / "components" / "landing",
    FRONTEND / "lib" / "site.ts",
]

PATTERNS = (
    re.compile(r"\bsandbox(ed)?\b", re.I),
    re.compile(r"\bcoding (questions )?(are )?(run|runs|executed|tested)\b", re.I),
    re.compile(r"\bhidden tests?\b", re.I),
    re.compile(r"\bcode (is |gets )?(run|executed|compiled)\b", re.I),
)


def test_the_public_site_claims_no_code_execution() -> None:
    hits = [hit for pattern in PATTERNS for hit in sweep(pattern, roots=PUBLIC_ROOTS)]
    assert not hits, "public copy claims candidate code is executed:\n" + "\n".join(hits)


def test_the_sweep_reads_the_public_pages() -> None:
    """A root list that resolved to nothing would pass everything."""
    for root in PUBLIC_ROOTS:
        assert root.exists(), f"missing public root: {root}"
    known = sweep(re.compile(r"V-HINT Analysis"), roots=PUBLIC_ROOTS)
    assert known, "the sweep read no public page"
