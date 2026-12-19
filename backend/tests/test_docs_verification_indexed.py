"""Every verification record, current or dated, is reachable from an index.

A measurement nobody can find is not evidence. The index lists a file by name,
so a new record that is not added to it fails here (audit DOC-07).
"""

import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
DOCS = REPO / "docs"
#: Each folder of records, and the index that must name every one of them.
INDEXES = {
    DOCS / "verification": DOCS / "README.md",
    DOCS / "history" / "verification": DOCS / "history" / "README.md",
}


def test_every_verification_record_is_in_its_index():
    seen = 0
    for folder, index in INDEXES.items():
        text = index.read_text(encoding="utf-8")
        records = sorted(path.name for path in folder.glob("*.md"))
        seen += len(records)
        missing = [name for name in records if f"verification/{name}" not in text]
        assert not missing, f"not listed in {index.relative_to(REPO)}: {missing}"
    assert seen >= 20, "the sweep found almost nothing; a path moved"


def test_the_index_names_no_task_revision_or_image_tag():
    index = (REPO / "docs" / "README.md").read_text(encoding="utf-8")
    for stale in ("readypick-pilot-api:", "sha-cdf9b73d358a"):
        assert stale not in index
