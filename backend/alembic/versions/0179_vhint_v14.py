"""The V-HINT Analysis version 5.0, the Version 14 report.

Revision ID: 0179_vhint_v14
Revises: 0172_outcome_records

1. `vhint_analyses.report_version` accepts `5.0`, the new default. Analyses
   written as 3.0 and 4.0 are immutable and keep their version.
2. `overall_phrase` accepts the five grades of the Final Build Document
   section 7: Very High, High, Medium, Low and Not enough information.
3. A 5.0 analysis makes no recommendation (item 5 removed "Do not proceed"):
   `recommendation` accepts `Not given`, on analyses and on decisions.
4. A decision is Shortlist, Hold or Not shortlisted (section 10). Shortlist and
   Hold beside an analysis that made no recommendation need no reason; Not
   shortlisted always gives one. Earlier decisions keep their words.

The downgrade refuses while a 5.0 row or a new decision exists: both tables are
insert-only, so there is nothing to turn them back into.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0179_vhint_v14"
down_revision = "0172_outcome_records"
branch_labels = None
depends_on = None

PHRASES = ("Highly Matching", "Matching", "Partly Matching", "Not Matching", "Not assessed")
GRADES = ("Very High", "High", "Medium", "Low", "Not enough information")
VERSIONS = ("3.0", "4.0")
RECOMMENDATIONS = ("Proceed", "Proceed with focus areas", "Hold", "Do not proceed")
NOT_GIVEN = "Not given"
DECISIONS = ("Proceed to next round", "Hold", "Do not proceed", "Refer to the functional head")
NEW_DECISIONS = ("Shortlist", "Not shortlisted")
_ALIGNED = (
    "(recommendation IN ('Proceed', 'Proceed with focus areas') AND decision = 'Proceed to next round')",
    "(recommendation = 'Hold' AND decision = 'Hold')",
    "(recommendation = 'Do not proceed' AND decision = 'Do not proceed')",
)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def _swap(table: str, name: str, condition: str) -> None:
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def _reason(aligned: tuple[str, ...]) -> str:
    return f"(reason IS NOT NULL AND length(btrim(reason)) > 0) OR {' OR '.join(aligned)}"


def upgrade() -> None:
    _swap("vhint_analyses", "ck_vhint_analyses_report_version",
          _in("report_version", (*VERSIONS, "5.0")))
    _swap("vhint_analyses", "ck_vhint_analyses_phrase", _in("overall_phrase", (*PHRASES, *GRADES)))
    _swap("vhint_analyses", "ck_vhint_analyses_recommendation",
          _in("recommendation", (*RECOMMENDATIONS, NOT_GIVEN)))
    op.alter_column("vhint_analyses", "report_version", server_default="5.0")
    _swap("vhint_decisions", "ck_vhint_decisions_decision", _in("decision", (*DECISIONS, *NEW_DECISIONS)))
    _swap("vhint_decisions", "ck_vhint_decisions_recommendation",
          _in("recommendation", (*RECOMMENDATIONS, NOT_GIVEN)))
    _swap("vhint_decisions", "ck_vhint_decisions_reason_when_against", _reason(
        (*_ALIGNED, "(recommendation = 'Not given' AND decision IN ('Shortlist', 'Hold'))")
    ))


def downgrade() -> None:
    found = op.get_bind().scalar(
        sa.text(
            "SELECT (SELECT count(*) FROM vhint_analyses WHERE report_version = '5.0') "
            "+ (SELECT count(*) FROM vhint_decisions WHERE recommendation = 'Not given' "
            "   OR decision IN ('Shortlist', 'Not shortlisted'))"
        )
    )
    if found:
        raise RuntimeError(f"{found} V-HINT rows are version 5.0; downgrade refused")
    _swap("vhint_decisions", "ck_vhint_decisions_reason_when_against", _reason(_ALIGNED))
    _swap("vhint_decisions", "ck_vhint_decisions_recommendation", _in("recommendation", RECOMMENDATIONS))
    _swap("vhint_decisions", "ck_vhint_decisions_decision", _in("decision", DECISIONS))
    op.alter_column("vhint_analyses", "report_version", server_default="4.0")
    _swap("vhint_analyses", "ck_vhint_analyses_recommendation", _in("recommendation", RECOMMENDATIONS))
    _swap("vhint_analyses", "ck_vhint_analyses_phrase", _in("overall_phrase", PHRASES))
    _swap("vhint_analyses", "ck_vhint_analyses_report_version", _in("report_version", VERSIONS))
