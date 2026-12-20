"""A failed preparation is a state, and no assessment waits for a recruiter.

Revision ID: 0155_assess_preparation_no_hold
Revises: 0154_leadership_three_fields

1. `assessment_conversations.questions_failed_at`: a question generation run
   that failed (incident 2026-12-20) is recorded, so the candidate sees "we
   could not prepare your assessment" with a retry instead of an endless
   "preparing". Additive; the running release never reads it.
2. Owner 2026-12-21 (walkthrough line 104): assessments are never paused. The
   recruiter's hold after the third attempt is gone, so every open
   `recruiter_decision` pause is CLOSED now and those candidates can finish.
   The rows stay (they are the record of when the exam was held) and so does
   the CHECK value that admits them; no new row of that reason is written.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0155_assess_preparation_no_hold"
down_revision = "0154_leadership_three_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "assessment_conversations",
        sa.Column("questions_failed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE assessment_pauses SET ended_at = now() "
        "WHERE reason = 'recruiter_decision' AND ended_at IS NULL"
    )


def downgrade() -> None:
    # A closed hold is not reopened: the candidate may have finished since.
    op.drop_column("assessment_conversations", "questions_failed_at")
