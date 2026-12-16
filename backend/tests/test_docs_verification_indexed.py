"""Every record under docs/verification is reachable from the docs index.

A measurement nobody can find is not evidence. The index lists a file by name,
so a new record that is not added to it fails here (audit DOC-07).
"""

import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
VERIFICATION = REPO / "docs" / "verification"


def test_every_verification_record_is_in_the_docs_index():
    index = (REPO / "docs" / "README.md").read_text(encoding="utf-8")
    records = sorted(path.name for path in VERIFICATION.glob("*.md"))
    assert len(records) >= 20, "the sweep found almost nothing; the path moved"
    missing = [name for name in records if f"verification/{name}" not in index]
    assert not missing, f"not listed in docs/README.md: {missing}"


def test_the_index_names_no_task_revision_or_image_tag():
    index = (REPO / "docs" / "README.md").read_text(encoding="utf-8")
    for stale in ("readypick-pilot-api:", "sha-cdf9b73d358a"):
        assert stale not in index
