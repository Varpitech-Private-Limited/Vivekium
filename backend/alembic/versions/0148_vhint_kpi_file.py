"""V-HINT: the hiring manager's KPI or KRA file for the outcome suggestion.

Revision ID: 0148_vhint_kpi_file
Revises: 0147_email_attempt_count

Spec: docs/spec/V_HINT_ANALYSIS.md section 6, acceptance criterion 5.
Additive only: the previous release runs on this schema.

`job_vhint_settings.kpi_file_key` names the attached file in the object
store while it waits to be condensed into the five outcomes. It is cleared,
and the object deleted, when the settings lock (the questionnaire is built
from the locked five), and the job-closure purge deletes any left behind.
Not part of the locked set: the lock guard does not read it.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0148_vhint_kpi_file"
down_revision = "0147_email_attempt_count"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("job_vhint_settings", sa.Column("kpi_file_key", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("job_vhint_settings", "kpi_file_key")
