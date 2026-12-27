"""The interview's coverage ledger and the employer's extra time.

Revision ID: 0176_coverage_ledger
Revises: 0172_outcome_records

Two nullable columns on `assessment_conversations`, additive:

* `coverage_json`: the coverage ledger (`assessment_conversation.coverage`):
  every sub-parameter of the job with its mark (Enough, Partly, Not asked),
  what is still missing, the follow-ups used, the resume study (Shown,
  Claimed, Missing) and any system problem. The plan in `composition_json` is
  rebuilt when the questions are written again; the ledger is the record the
  three gates and the report read.
* `extra_time_minutes`: extra time the employer allowed before the start, for
  a candidate who needs it. Only the minutes are kept; the report says
  "Extra time given" and nothing more.

The table already carries tenant RLS; new columns inherit it.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0176_coverage_ledger"
down_revision = "0172_outcome_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assessment_conversations", sa.Column("coverage_json", postgresql.JSONB(), nullable=True))
    op.add_column("assessment_conversations", sa.Column("extra_time_minutes", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_assessment_conversations_extra_time",
        "assessment_conversations",
        "extra_time_minutes IS NULL OR (extra_time_minutes >= 0 AND extra_time_minutes <= 180)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_assessment_conversations_extra_time", "assessment_conversations", type_="check")
    op.drop_column("assessment_conversations", "extra_time_minutes")
    op.drop_column("assessment_conversations", "coverage_json")
