"""Three attempts and the recruiter's decision (P-33, register pending change 11).

`assessment_pauses.reason` gains `recruiter_decision`: after the third
malpractice attempt the exam waits with its clock held until the recruiter
chooses continue or stop. The hold is an open row of that reason, like every
other stopped clock (`services/proctoring/hold.py`).

The per-job warning setting added by 0076 is no longer read: nothing is chosen
per job in advance. Its column stays, filled by its server default, because
dropping it destroys data and waits for the owner.

Revision ID: 0142_proctoring_attempts_hold
Revises: 0140_credits_billing_plans
"""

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


def downgrade() -> None:
    # A held exam has no reason to exist under the old rules: close it.
    op.execute(
        "UPDATE assessment_pauses SET ended_at = now() "
        "WHERE reason = 'recruiter_decision' AND ended_at IS NULL"
    )
    op.execute("DELETE FROM assessment_pauses WHERE reason = 'recruiter_decision'")
    op.drop_constraint("ck_assessment_pauses_reason", "assessment_pauses", type_="check")
    op.create_check_constraint("ck_assessment_pauses_reason", "assessment_pauses", _OLD)
