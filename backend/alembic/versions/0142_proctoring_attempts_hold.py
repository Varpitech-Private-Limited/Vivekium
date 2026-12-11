"""Three attempts and the recruiter's decision (P-33, register pending change 11).

1. `assessment_pauses.reason` gains `recruiter_decision`: after the third
   malpractice attempt the exam waits with its clock held until the recruiter
   chooses continue or stop. The hold is an open row of that reason, like every
   other stopped clock (`services/proctoring/hold.py`).
2. `jobs.proctoring_warning_policy` is dropped: nothing is chosen per job in
   advance any more. The downgrade restores the column at its old default.

Revision ID: 0142_proctoring_attempts_hold
Revises: 0140_credits_billing_plans
"""

import sqlalchemy as sa
from alembic import op

revision = "0142_proctoring_attempts_hold"
down_revision = "0140_credits_billing_plans"
branch_labels = None
depends_on = None

_OLD = "reason IN ('device_loss', 'transcription', 'warning')"
_NEW = "reason IN ('device_loss', 'transcription', 'warning', 'recruiter_decision')"


def upgrade() -> None:
    op.drop_constraint("ck_assessment_pauses_reason", "assessment_pauses", type_="check")
    op.create_check_constraint("ck_assessment_pauses_reason", "assessment_pauses", _NEW)
    op.drop_constraint("ck_jobs_proctoring_warning_policy", "jobs", type_="check")
    op.drop_column("jobs", "proctoring_warning_policy")


def downgrade() -> None:
    op.add_column(
        "jobs",
        sa.Column(
            "proctoring_warning_policy",
            sa.String(20),
            nullable=False,
            server_default="continue_and_note",
        ),
    )
    op.create_check_constraint(
        "ck_jobs_proctoring_warning_policy",
        "jobs",
        "proctoring_warning_policy IN ('terminate', 'continue_and_note')",
    )
    # A held exam has no reason to exist under the old rules: close it.
    op.execute(
        "UPDATE assessment_pauses SET ended_at = now() "
        "WHERE reason = 'recruiter_decision' AND ended_at IS NULL"
    )
    op.execute("DELETE FROM assessment_pauses WHERE reason = 'recruiter_decision'")
    op.drop_constraint("ck_assessment_pauses_reason", "assessment_pauses", type_="check")
    op.create_check_constraint("ck_assessment_pauses_reason", "assessment_pauses", _OLD)
