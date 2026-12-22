"""The durable project record: exact source, contribution evidence, read-back.

* `source_revision`: the commit SHA of a repository, or the SHA-256 of an
  uploaded file, so a record always says exactly what was read.
* `contribution_json`: what the public commit history can show about who did
  the work, kept apart from the candidate's own ownership claim.
* `record_verified_at`: when the saved record was read back and matched what
  was written. No temporary original is deleted while this is NULL.

Revision ID: 0167_project_record
Revises: 0165_assessment_paper
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0167_project_record"
down_revision = "0165_assessment_paper"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("candidate_projects", sa.Column("source_revision", sa.String(80)))
    op.add_column("candidate_projects", sa.Column("contribution_json", postgresql.JSONB()))
    op.add_column(
        "candidate_projects", sa.Column("record_verified_at", sa.DateTime(timezone=True))
    )


def downgrade() -> None:
    op.drop_column("candidate_projects", "record_verified_at")
    op.drop_column("candidate_projects", "contribution_json")
    op.drop_column("candidate_projects", "source_revision")
