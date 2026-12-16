#!/usr/bin/env python3
"""A new migration may not break the release still serving.

    check_migrations.py BASE_REF

Between the migration and the switch of `live`, and after any rollback, the
previous code runs on the new schema. So a NEW migration file (added since
BASE_REF) that drops or renames a column or table, or changes a type, must say
which earlier release already stopped using it:

    # contract-after: release-20261215-0123456789ab

Existing files are never checked, and nothing is changed here.
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

VERSIONS = "backend/alembic/versions"
RISKY = re.compile(
    r"op\.(drop_column|drop_table|rename_table|alter_column\([^)]*(type_|new_column_name))"
    r"|ALTER\s+TABLE\s+\S+\s+(DROP\s+COLUMN|RENAME|ALTER\s+COLUMN\s+\S+\s+(SET\s+DATA\s+)?TYPE)"
    r"|DROP\s+TABLE",
    re.I | re.S,
)
MARKER = re.compile(r"^#\s*contract-after:\s*release-\d{8}-[0-9a-f]{12}\s*$", re.M)


def offences(files: dict[str, str]) -> list[str]:
    return [
        f"{name}: drops, renames or retypes without a `# contract-after: release-...` line"
        for name, text in sorted(files.items())
        if RISKY.search(_upgrade_part(text)) and not MARKER.search(text)
    ]


def _upgrade_part(text: str) -> str:
    """Only what `upgrade` runs can break the release still serving traffic; a
    `downgrade` that drops the columns its own upgrade added is the undo, not a contract."""
    return re.split(r"^def downgrade\(", text, maxsplit=1, flags=re.M)[0]


def added(base: str) -> dict[str, str]:
    names = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=A", base, "HEAD", "--", VERSIONS],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    return {n: pathlib.Path(n).read_text(encoding="utf-8") for n in names if n.endswith(".py")}


def main(argv: list[str]) -> int:
    found = offences(added(argv[1] if len(argv) > 1 else "origin/main"))
    for line in found:
        print(f"::error::{line}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
