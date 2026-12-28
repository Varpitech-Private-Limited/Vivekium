"""The consent records the version of the pages the candidate could read.

`assessment_terms_version` and `assessment_privacy_policy_version` are stamped
on every consent. They must name the effective date the public Terms and
Privacy pages show, so a change to either page moves its version with it.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from app.core.config import Settings

DOCUMENTS = Path(__file__).resolve().parents[2] / "frontend" / "lib" / "legal" / "documents.ts"
EFFECTIVE = re.compile(r'effective: "Effective date: (\d{1,2} [A-Z][a-z]+ \d{4})"')


def _effective_dates() -> list[str]:
    found = EFFECTIVE.findall(DOCUMENTS.read_text(encoding="utf-8"))
    return [datetime.strptime(day, "%d %B %Y").date().isoformat() for day in found]


def test_the_pattern_reads_both_pages() -> None:
    # Terms first, then Privacy, as documents.ts declares them.
    assert len(_effective_dates()) == 2


def test_the_versions_name_the_pages_effective_dates() -> None:
    terms, privacy = _effective_dates()
    fields = Settings.model_fields
    # A second text on the same effective date carries a suffix (2026-12-28.2).
    assert str(fields["assessment_terms_version"].default).split(".")[0] == terms
    assert fields["assessment_privacy_policy_version"].default == privacy
    # The consent sentence version is dated no earlier than the pages it names.
    assert str(fields["assessment_consent_version"].default).split(".")[0] >= max(terms, privacy)
