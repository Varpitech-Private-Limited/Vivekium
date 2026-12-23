"""The V-HINT Analysis version 4.0: four parameters, joining, stay, proctoring.

Revision ID: 0168_vhint_report_4
Revises: 0166_evaluation_cycles

1. `vhint_analyses.report_version` accepts `4.0`, the new default. Analyses
   written as 3.0 are immutable and keep their version.
2. `overall_phrase` accepts `Not assessed`: an assessment that gathered no
   evidence is stated so and never given a grade. Its recommendation is `Hold`.
3. `project_ids_json` says which project each label in the report stands for,
   so a name is read when the report is read and is never stored in it.

`settings_version` 0 means the job had no locked V-HINT settings; the column
has no lower bound to change. The downgrade refuses while a 4.0 row exists:
the rows are insert-only, so there is nothing to turn them back into.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0168_vhint_report_4"
down_revision = "0166_evaluation_cycles"
branch_labels = None
depends_on = None

PHRASES = ("Highly Matching", "Matching", "Partly Matching", "Not Matching")
NOT_ASSESSED = "Not assessed"
VERSIONS = ("3.0", "4.0")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def _swap(name: str, condition: str) -> None:
    op.drop_constraint(name, "vhint_analyses", type_="check")
    op.create_check_constraint(name, "vhint_analyses", condition)


def upgrade() -> None:
    _swap("ck_vhint_analyses_report_version", _in("report_version", VERSIONS))
    _swap("ck_vhint_analyses_phrase", _in("overall_phrase", (*PHRASES, NOT_ASSESSED)))
    op.alter_column("vhint_analyses", "report_version", server_default="4.0")
    op.add_column("vhint_analyses", sa.Column("project_ids_json", postgresql.JSONB()))


def downgrade() -> None:
    found = op.get_bind().scalar(
        sa.text(
            "SELECT count(*) FROM vhint_analyses "
            "WHERE report_version = '4.0' OR overall_phrase = 'Not assessed'"
        )
    )
    if found:
        raise RuntimeError(f"{found} V-HINT Analysis rows are version 4.0; downgrade refused")
    op.drop_column("vhint_analyses", "project_ids_json")
    _swap("ck_vhint_analyses_report_version", _in("report_version", VERSIONS[:1]))
    _swap("ck_vhint_analyses_phrase", _in("overall_phrase", PHRASES))
    op.alter_column("vhint_analyses", "report_version", server_default="3.0")
