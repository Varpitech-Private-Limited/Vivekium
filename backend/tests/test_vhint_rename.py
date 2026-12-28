"""The report has one name, V-HINT Analysis (register V-16), and the code says so.

What may still carry the retired name is what is STORED: two audit action codes,
the log token and metric the withheld-statement alarm counts, applied
migrations and the trigger function they created. `test_user_facing_copy_names`
and the frontend's `user-facing-copy.test.ts` guard what a reader sees.
"""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, REPO, sweep

RETIRED = re.compile(r"prism(?!a\b)|v-hint\s+reports?\b", re.I)
STORED = re.compile(
    r"prism_report\.(?:pdf_downloaded|citations_viewed)"
    r"|prism\.statement_withheld_for_review|prism_statement_withheld"
    r"|PrismStatementWithheld|prism_report_is_immutable"
    # The owner's website sentence of 2026-12-21, published as written.
    r"|the V-HINT report experience"
    # The owner's wording of the one download button (V-HINT PDF Requirements,
    # checklist D13). Only this exact label; the report itself is V-HINT Analysis.
    r"|Download V-HINT Report \(PDF\)"
    # The owner's sentence when a job's 30 days are over (build document
    # 2026-12-27, section 9), published as written.
    r"|new V-HINT reports will use credits"
)
ROOTS = (BACKEND / "app", BACKEND / "harness", REPO / "frontend", REPO / "infra")


def _unexpected(text: str) -> bool:
    return bool(RETIRED.search(STORED.sub("", text)))


def test_the_pattern_separates_stored_names_from_live_ones() -> None:
    for bad in ("PRISM Report", "a V-HINT Report", "prism_view.report_out", "ComposedPrism"):
        assert _unexpected(bad), bad
    for good in (
        'REPORT_PDF_DOWNLOADED = "prism_report.pdf_downloaded"',
        "prisma.",
        "V-HINT Analysis",
    ):
        assert not _unexpected(good), good


def test_no_live_code_uses_the_retired_report_name() -> None:
    offenders = []
    for hit in sweep(RETIRED, roots=ROOTS):
        path, line, _ = hit.split(":", 2)
        source = (REPO / path).read_text(encoding="utf-8").splitlines()[int(line) - 1]
        # The frontend copy check names the retired word in order to forbid it.
        if path.endswith("user-facing-copy.test.ts"):
            continue
        if _unexpected(source):
            offenders.append(f"{path}:{line}")
    assert offenders == []
    # Floor: the sweep really reads these trees.
    assert len(sweep(re.compile(r"V-HINT Analysis"), roots=ROOTS)) > 50
