"""V-HINT job settings: the suggested level, the five agreed results, the grade meanings.

Revision ID: 0174_agreed_results
Revises: 0172_outcome_records

Build document 2026-12-27, sections 2, 3 and 7. Additive only: the previous
release runs on this schema, and none of these columns is read by the lock
guard of 0140 (the agreed results themselves stay in `outcomes_json`, which it
already guards).

* `suggested_level`: the level the duties and the reporting line suggest. The
  client may keep another; a lower one makes the report say "Assessed at <level>
  level".
* `results_confirmed_at`: the company confirmed exactly five agreed results,
  each with a measure, definition, check, result type, target and importance.
  Publish stays refused until it is set. Cleared by any edit to the results.
* `grades_agreed_at`: the hiring team agreed the meaning of the five grades.
  The lock needs it.
* `inputs_json`: the hiring manager's importance of AI skills, the pasted KRAs
  or appraisal text (deleted at publish, like the uploaded file), behaviours the
  sheet named for the capabilities, and a disagreement between leaders with its
  settlement.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0174_agreed_results"
down_revision = "0172_outcome_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("job_vhint_settings", sa.Column("suggested_level", sa.String(16), nullable=True))
    op.add_column(
        "job_vhint_settings",
        sa.Column("results_confirmed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "job_vhint_settings",
        sa.Column("grades_agreed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "job_vhint_settings",
        sa.Column(
            "inputs_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("job_vhint_settings", "inputs_json")
    op.drop_column("job_vhint_settings", "grades_agreed_at")
    op.drop_column("job_vhint_settings", "results_confirmed_at")
    op.drop_column("job_vhint_settings", "suggested_level")
